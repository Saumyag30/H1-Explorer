"""Per-file pointing result for the UI (spec 04 sections 1-3)."""

from __future__ import annotations

from typing import Any, Literal

import numpy as np
from astropy import units as u
from pydantic import BaseModel, Field

from h1explorer.core import sky
from h1explorer.core.coords import (iers_stale, mid_time, pointing_to_sky, site_location, sky_summary,
                                    to_time)
from h1explorer.core.flags import make_flag
from h1explorer.core.io.profile import InstrumentProfile
from h1explorer.core.lsr import lsr_correction
from h1explorer.core.models import FileEntry, Flag
from h1explorer.core.provenance import make_provenance

LOW_ALT_DEG = 20.0          # LOW_ALTITUDE
OFF_PLANE_B_DEG = 10.0      # OFF_PLANE for sky files
COLD_MIN_B_DEG = 30.0       # COLD_FIELD_LOW_LAT


class PointingSettings(BaseModel):
    lsr_frame: Literal["lsrk", "lsrd"] = Field(
        "lsrk", title="LSR definition", description="LSR definition. lsrk: 20 km/s toward B1900 (18h, +30), used by Clemens, LAB, HI4PI. "
                            "lsrd: Schoenrich et al. (2010).")
    pointing_offset_alt_deg: float | None = Field(
        None, title="Altitude offset (°)", description="Horn mechanical offset in altitude, added to the nominal angle. None = profile value.")
    pointing_offset_az_deg: float | None = Field(
        None, title="Azimuth offset (°)", description="Horn mechanical offset in azimuth, added to the nominal angle. None = profile value.")
    track_during_file: bool = Field(False, title="Track drift during file", description="Also compute l, b along the recording (drift).")


class PointingResult(BaseModel):
    file_id: str
    role: str
    alt_deg: float
    az_deg: float
    time_mid: str
    summary: dict[str, Any]
    lsr: dict[str, Any]
    tangent: dict[str, Any]
    footprint: dict[str, Any]
    bodies: dict[str, Any]
    track: dict[str, Any] | None = None
    flags: list[Flag] = Field(default_factory=list)
    provenance: dict[str, Any] = Field(default_factory=dict)


def compute_pointing(entry: FileEntry, profile: InstrumentProfile,
                     settings: PointingSettings | None = None, r0_kpc: float = 8.5) -> PointingResult:
    """r0_kpc: R0 of the chosen constants set, used only for the tangent-point check."""
    s = settings or PointingSettings()
    if entry.alt_deg is None or entry.az_deg is None:
        raise ValueError(f"{entry.path}: alt/az unknown; set them by hand first")
    off_alt = profile.antenna.pointing_offset_alt_deg if s.pointing_offset_alt_deg is None else s.pointing_offset_alt_deg
    off_az = profile.antenna.pointing_offset_az_deg if s.pointing_offset_az_deg is None else s.pointing_offset_az_deg
    loc = site_location(profile.site.lat_deg, profile.site.lon_deg, profile.site.height_m)
    t_mid = mid_time(entry.header.start_time, entry.header.duration_s)
    coord = pointing_to_sky(entry.alt_deg, entry.az_deg, t_mid, loc, off_alt, off_az)
    summ = sky_summary(coord, t_mid, loc, entry.alt_deg + off_alt)
    lsr = lsr_correction(coord, t_mid, loc, s.lsr_frame)
    tan = sky.tangent_range(summ["l_deg"], r0_kpc)
    fp = sky.beam_footprint(coord, profile.antenna.hpbw_deg)
    bod = sky.bodies(t_mid, loc)
    track = None
    if s.track_during_file:
        t0 = to_time(entry.header.start_time)
        track = sky.drift_track(entry.alt_deg, entry.az_deg, t0, t0 + entry.header.duration_s * u.s, loc,
                                offset_alt_deg=off_alt, offset_az_deg=off_az)

    flags: list[Flag] = []
    fid = entry.id
    if entry.alt_deg < LOW_ALT_DEG:
        flags.append(make_flag("LOW_ALTITUDE", f"altitude {entry.alt_deg:.1f} deg", target=fid))
    for name, code in (("sun", "SUN_IN_BEAM"), ("moon", "MOON_IN_BEAM")):
        sep = sky.body_separation_deg(entry.alt_deg + off_alt, entry.az_deg + off_az, bod[name])
        bod[name]["separation_deg"] = sep
        hp = profile.antenna.hpbw_deg
        # Gaussian-beam estimate of the relative gain toward the body: exp(-4 ln2 (theta/HPBW)^2).
        # The real horn pattern differs (sidelobes), so this is an indication only.
        rel_db = float(10 * np.log10(np.exp(-4 * np.log(2) * (sep / hp) ** 2)))
        bod[name]["gaussian_rel_gain_db"] = rel_db
        # spec 04: flagged when the separation is less than the HPBW (twice the half-power radius), above the horizon
        if sep < hp and bod[name]["alt_deg"] > 0:
            where = "inside" if sep < hp / 2 else "outside"
            flags.append(make_flag(
                code, f"{name} is {sep:.1f} deg from the pointing, {where} the half-power radius of {hp / 2:g} deg "
                      f"(Gaussian-beam estimate {rel_db:.1f} dB)",
                target=fid, data={"separation_deg": sep, "gaussian_rel_gain_db": rel_db, "inside_half_power": sep < hp / 2}))
    b = summ["b_deg"]
    if entry.role == "sky" and abs(b) > OFF_PLANE_B_DEG:
        flags.append(make_flag("OFF_PLANE", f"b = {b:.1f} deg", target=fid))
    if entry.role == "cold" and abs(b) < COLD_MIN_B_DEG:
        flags.append(make_flag("COLD_FIELD_LOW_LAT", f"b = {b:.1f} deg", target=fid))
    if entry.role == "sky" and not tan["usable"]:
        flags.append(make_flag("OUTSIDE_TANGENT_RANGE", f"l = {summ['l_deg']:.1f} deg", target=fid))
    if iers_stale(t_mid):
        flags.append(make_flag("IERS_STALE", "observation is later than the bundled Earth-orientation table", target=fid))

    prov = make_provenance(
        compute_pointing, settings=s.model_dump(),
        inputs={"file_id": fid, "alt_deg": entry.alt_deg, "az_deg": entry.az_deg, "time_mid": t_mid.isot + "Z"},
        formula=r"(\mathrm{alt},\mathrm{az},t,\mathrm{site})\to\mathrm{ICRS}\to(l,b);\quad "
                r"v_\mathrm{LSR}=v_\mathrm{topo}+v_\mathrm{bary}+\mathbf{v}_\odot\cdot\hat n",
        references=["astropy", "Clemens1985"]).model_dump(mode="json")
    return PointingResult(
        file_id=fid, role=entry.role, alt_deg=entry.alt_deg, az_deg=entry.az_deg, time_mid=t_mid.isot + "Z",
        summary=summ,
        lsr=dict(barycentric_kms=lsr.barycentric_kms, solar_kms=lsr.solar_kms, total_kms=lsr.total_kms, frame=lsr.frame),
        tangent=tan, footprint=fp, bodies=bod, track=track, flags=flags, provenance=prov)
