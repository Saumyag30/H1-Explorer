"""Beam footprint, drift track, Sun and Moon, Galactic plane, tangent range (spec 04)."""

from __future__ import annotations

import numpy as np
from astropy import units as u
from astropy.coordinates import AltAz, EarthLocation, ICRS, SkyCoord, get_body
from astropy.time import Time

from h1explorer.core.coords import pointing_to_sky


def beam_footprint(coord: SkyCoord, hpbw_deg: float, n: int = 72) -> dict:
    """Circle of angular radius hpbw/2 (the half-power contour) around `coord`, as n points on the
    sphere (constant angular separation, so it is a true circle on the sky), in ICRS and Galactic."""
    pa = np.linspace(0.0, 360.0, n, endpoint=False) * u.deg
    ring = coord.directional_offset_by(pa, (hpbw_deg / 2.0) * u.deg)
    g = ring.galactic
    return dict(radius_deg=hpbw_deg / 2.0,
                ra_deg=ring.ra.deg.tolist(), dec_deg=ring.dec.deg.tolist(),
                l_deg=g.l.deg.tolist(), b_deg=g.b.deg.tolist())


def drift_track(alt_deg: float, az_deg: float, t_start: Time, t_end: Time, location: EarthLocation,
                n: int = 20, offset_alt_deg: float = 0.0, offset_az_deg: float = 0.0) -> dict:
    """Where a fixed horn points at n times from t_start to t_end (l, b in degrees)."""
    times = t_start + (t_end - t_start) * np.linspace(0.0, 1.0, n)
    frame = AltAz(obstime=times, location=location, pressure=0 * u.hPa)
    c = SkyCoord(alt=(alt_deg + offset_alt_deg) * u.deg, az=(az_deg + offset_az_deg) * u.deg,
                 frame=frame).transform_to(ICRS())
    g = c.galactic
    return dict(l_deg=g.l.deg.tolist(), b_deg=g.b.deg.tolist(),
                ra_deg=c.ra.deg.tolist(), dec_deg=c.dec.deg.tolist())


def bodies(time: Time, location: EarthLocation) -> dict:
    """Sun and Moon as seen from the site (astropy built-in ephemeris, offline): alt/az and ICRS."""
    out = {}
    frame = AltAz(obstime=time, location=location, pressure=0 * u.hPa)
    for name in ("sun", "moon"):
        aa = get_body(name, time, location).transform_to(frame)
        icrs = aa.transform_to(ICRS())
        out[name] = dict(alt_deg=float(aa.alt.deg), az_deg=float(aa.az.deg),
                         ra_deg=float(icrs.ra.deg), dec_deg=float(icrs.dec.deg))
    return out


def body_separation_deg(alt_deg: float, az_deg: float, body: dict) -> float:
    """Angular separation between the pointing and a body, both in the topocentric alt/az frame."""
    a = SkyCoord(alt=alt_deg * u.deg, az=az_deg * u.deg, frame="altaz")
    b = SkyCoord(alt=body["alt_deg"] * u.deg, az=body["az_deg"] * u.deg, frame="altaz")
    return float(a.separation(b).deg)


def galactic_plane_altaz(time: Time, location: EarthLocation, n: int = 360) -> dict:
    """The Galactic plane (b = 0, l = 0..360) as alt/az at `time`, for the horizon view."""
    l = np.linspace(0.0, 360.0, n, endpoint=False)
    c = SkyCoord(l=l * u.deg, b=np.zeros(n) * u.deg, frame="galactic")
    aa = c.transform_to(AltAz(obstime=time, location=location, pressure=0 * u.hPa))
    return dict(l_deg=l.tolist(), alt_deg=aa.alt.deg.tolist(), az_deg=aa.az.deg.tolist())


def horizon_galactic(time: Time, location: EarthLocation, n: int = 180) -> dict:
    """The local horizon (alt = 0, az = 0..360) as Galactic l, b at `time`, so the sky views can dim what is below it."""
    az = np.linspace(0.0, 360.0, n, endpoint=False)
    aa = SkyCoord(alt=np.zeros(n) * u.deg, az=az * u.deg,
                  frame=AltAz(obstime=time, location=location, pressure=0 * u.hPa))
    g = aa.transform_to(ICRS()).galactic
    return dict(az_deg=az.tolist(), l_deg=g.l.deg.tolist(), b_deg=g.b.deg.tolist())


def tangent_range(l_deg: float, r0_kpc: float) -> dict:
    """Whether the tangent-point method applies (0 < l < 90 or 270 < l < 360) and R_t = R0 |sin l|."""
    l = l_deg % 360.0
    usable = (0.0 < l < 90.0) or (270.0 < l < 360.0)
    return dict(usable=usable, r_tangent_kpc=float(r0_kpc * abs(np.sin(np.radians(l)))))
