"""Topocentric -> LSR velocity correction (spec 04). Ported from hi_rotation.lsr_correction.

v_LSR = v_topo + v_bary_corr + (v_sun . n_hat)
  v_bary_corr : astropy barycentric correction (Earth rotation + orbit)
  v_sun       : Sun's velocity relative to the LSR
      'lsrk' -> 20 km/s toward the B1900 (18h, +30) apex (radio standard, Clemens, LAB, HI4PI)
      'lsrd' -> Schoenrich et al. (2010) (U, V, W) = (11.1, 12.24, 7.25) km/s
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from astropy import units as u
from astropy.coordinates import EarthLocation, SkyCoord
from astropy.time import Time

from h1explorer.core.constants import APEX_ICRS, UVW_SCHOENRICH, V_SUN_LSRK


@dataclass(frozen=True)
class LsrResult:
    barycentric_kms: float     # Earth rotation + orbit
    solar_kms: float           # Sun's motion relative to the LSR, projected on the line of sight
    total_kms: float           # add to a topocentric radial velocity to get v_LSR
    frame: str


def lsr_correction(coord: SkyCoord, time: Time, location: EarthLocation, frame: str = "lsrk") -> LsrResult:
    vb = float(coord.radial_velocity_correction(kind="barycentric", obstime=time,
                                                location=location).to_value(u.km / u.s))
    if frame == "lsrk":
        n = coord.cartesian.xyz.value
        vs = V_SUN_LSRK * float(np.dot(n, APEX_ICRS.cartesian.xyz.value))
    elif frame == "lsrd":
        g = coord.galactic
        l, b = g.l.rad, g.b.rad
        U, V, W = UVW_SCHOENRICH
        vs = float(U * np.cos(b) * np.cos(l) + V * np.cos(b) * np.sin(l) + W * np.sin(b))
    else:
        raise ValueError(f"unknown LSR frame {frame!r} (use 'lsrk' or 'lsrd')")
    return LsrResult(vb, vs, vb + vs, frame)
