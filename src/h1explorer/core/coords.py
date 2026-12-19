"""Alt/az to ICRS and Galactic coordinates (spec 04). Ported from hi_rotation.pointing_to_sky.

astropy is configured to work offline at import: it must never try to download IERS tables
(spec 04 section 4). The tables bundled with `astropy-iers-data` are used instead.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import numpy as np
from astropy import units as u
from astropy.coordinates import AltAz, EarthLocation, ICRS, SkyCoord
from astropy.time import Time
from astropy.utils import iers

iers.conf.auto_download = False
iers.conf.auto_max_age = None


def site_location(lat_deg: float, lon_deg: float, height_m: float) -> EarthLocation:
    return EarthLocation(lat=lat_deg * u.deg, lon=lon_deg * u.deg, height=height_m * u.m)


def to_time(iso: str) -> Time:
    """ISO 8601 UTC string (with or without trailing Z) -> astropy Time (UTC)."""
    return Time(iso.rstrip("Z"), format="isot", scale="utc")


def mid_time(start_iso: str, duration_s: float) -> Time:
    """Mid-recording time, used for coordinates and the LSR correction (spec 04 section 1)."""
    return to_time(start_iso) + (duration_s / 2.0) * u.s


def pointing_to_sky(alt_deg: float, az_deg: float, time: Time, location: EarthLocation,
                    offset_alt_deg: float = 0.0, offset_az_deg: float = 0.0) -> SkyCoord:
    """alt/az (azimuth from geographic north through east) -> plain ICRS SkyCoord.

    No refraction (pressure = 0): below 0.05 deg above 20 deg altitude, irrelevant for a 20 deg beam.
    The pointing offsets are added to the nominal angles (true = nominal + offset); the sign
    convention of a measured horn offset is not yet fixed and the default is zero.
    The result carries no obstime/location so that the LSR correction can be given the site explicitly.
    """
    frame = AltAz(obstime=time, location=location, pressure=0 * u.hPa)
    c = SkyCoord(alt=(alt_deg + offset_alt_deg) * u.deg, az=(az_deg + offset_az_deg) * u.deg,
                 frame=frame).transform_to(ICRS())
    return SkyCoord(ra=c.ra, dec=c.dec, frame="icrs")


def sky_summary(coord: SkyCoord, time: Time, location: EarthLocation, alt_deg: float) -> dict:
    """The numbers shown in the calculation card: RA, Dec, l, b, apparent sidereal time, hour angle
    and plane-parallel airmass 1/sin(alt) (for the nominal altitude)."""
    g = coord.galactic
    lst = time.sidereal_time("apparent", longitude=location.lon)
    ha = (lst - coord.ra).wrap_at(180 * u.deg)       # approximate: ICRS RA, not apparent RA
    return dict(
        ra_deg=float(coord.ra.deg), dec_deg=float(coord.dec.deg),
        ra_hms=coord.ra.to_string(unit=u.hourangle, sep=":", precision=2, pad=True),
        dec_dms=coord.dec.to_string(unit=u.deg, sep=":", precision=1, alwayssign=True, pad=True),
        l_deg=float(g.l.deg), b_deg=float(g.b.deg),
        lst_hours=float(lst.hour), hour_angle_deg=float(ha.deg),
        airmass=float(1.0 / np.sin(np.radians(alt_deg))) if alt_deg > 0 else float("inf"),
    )


def iers_last_mjd() -> float:
    """Last MJD covered by the bundled Earth-orientation table."""
    return float(iers.IERS_Auto.open()["MJD"][-1].to_value(u.d))


def iers_stale(time: Time) -> bool:
    """True when the observation is later than the bundled table (effect: far below 0.01 deg in l, b
    and below 0.01 km/s in the LSR correction for this beam size; spec 04 section 4)."""
    return bool(time.mjd > iers_last_mjd())
