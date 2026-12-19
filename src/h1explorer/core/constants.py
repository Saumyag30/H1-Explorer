"""Physical constants, galactic constant sets and the LSR definition.

Values are ported unchanged from hi_rotation_curve/hi_rotation.py (spec 00, 04, 06).
"""

from __future__ import annotations

import astropy.units as u
from astropy.coordinates import FK4, ICRS, SkyCoord
from astropy.time import Time

C_KMS = 299792.458            # speed of light, km/s (exact)
F0_HZ = 1420.405751768e6      # H I hyperfine rest frequency, Hz

# (R0 in kpc, V0 in km/s), spec 06 section 1.
GALACTIC_CONSTANTS: dict[str, tuple[float, float]] = {
    "clemens85": (8.5, 220.0),     # Clemens (1985) Table 3, IAU 1985 values
    "clemens85_10": (10.0, 250.0),  # Clemens (1985) Table 3, first column
    "reid19": (8.15, 236.0),       # Reid et al. (2019), fit A5
    "eilers19": (8.122, 229.0),    # Eilers et al. (2019)
}

GALACTIC_CONSTANT_SOURCES: dict[str, str] = {
    "clemens85": "Clemens (1985) Table 3, IAU 1985 values",
    "clemens85_10": "Clemens (1985) Table 3, first column",
    "reid19": "Reid et al. (2019), fit A5",
    "eilers19": "Eilers et al. (2019)",
}

# Kinematic LSR (LSRK): 20 km/s toward RA 18h, Dec +30 deg (B1900).
# J2000: 18h03m50.25s +30d00m16.8s, i.e. (l, b) = (56.16, +22.76) deg.
V_SUN_LSRK = 20.0  # km/s
_APEX_B1900 = SkyCoord(ra=18 * u.hourangle, dec=30 * u.deg, frame=FK4(equinox=Time("B1900")))
APEX_ICRS = _APEX_B1900.transform_to(ICRS())

# Schoenrich, Binney & Dehnen (2010) solar motion (dynamical LSR, "LSRD"):
# U toward the Galactic centre, V toward l = 90 deg, W toward the north Galactic pole, km/s.
UVW_SCHOENRICH = (11.1, 12.24, 7.25)
