import astropy.units as u
from astropy.coordinates import SkyCoord

from h1explorer.core import constants as c


def test_exact_constants():
    assert c.C_KMS == 299792.458
    assert c.F0_HZ == 1420.405751768e6


def test_galactic_constant_sets():
    assert c.GALACTIC_CONSTANTS["clemens85"] == (8.5, 220.0)
    assert c.GALACTIC_CONSTANTS["clemens85_10"] == (10.0, 250.0)
    assert c.GALACTIC_CONSTANTS["reid19"] == (8.15, 236.0)
    assert c.GALACTIC_CONSTANTS["eilers19"] == (8.122, 229.0)


def test_lsrk_apex_matches_documented_position():
    # REVIEW_AND_CONSTANTS.md: 18h03m50.25s +30d00m16.8s, l = 56.16, b = +22.76
    a = c.APEX_ICRS
    ref = SkyCoord("18h03m50.25s", "+30d00m16.8s", frame="icrs")
    assert a.separation(ref).arcsec < 0.2
    g = a.galactic
    assert abs(g.l.deg - 56.16) < 0.01 and abs(g.b.deg - 22.76) < 0.01
    assert c.V_SUN_LSRK == 20.0
