"""Acceptance values from spec 04 section 5 (REVIEW_AND_CONSTANTS.md), mid time = start + 33 s."""

import numpy as np
import pytest
from astropy import units as u
from astropy.coordinates import SkyCoord, SpectralCoord

from h1explorer.core import sky
from h1explorer.core.coords import (iers_last_mjd, iers_stale, mid_time, pointing_to_sky, site_location, to_time)
from h1explorer.core.io import default_profile
from h1explorer.core.lsr import lsr_correction
from h1explorer.core.models import FileEntry, IQHeader
from h1explorer.core.pointing import PointingSettings, compute_pointing

PROFILE = default_profile()
LOC = site_location(PROFILE.site.lat_deg, PROFILE.site.lon_deg, PROFILE.site.height_m)

ROWS = [  # alt, az, UTC start, l, b, LSRK correction
    (74, 10, "2026-10-27T13:20:44", 87.5, -0.8, 3.30),
    (60, 33, "2026-10-27T13:29:57", 104.6, -5.4, 5.34),
    (30, 44, "2026-10-27T13:44:48", 137.7, -8.0, 9.64),
    (55, 129, "2026-10-27T14:06:56", 86.2, -50.6, -15.14),
]


@pytest.mark.parametrize("alt,az,t,l,b,v", ROWS)
def test_acceptance_table(alt, az, t, l, b, v):
    tm = to_time(t) + 33 * u.s
    c = pointing_to_sky(alt, az, tm, LOC)
    g = c.galactic
    assert abs(g.l.deg - l) < 0.1 and abs(g.b.deg - b) < 0.1
    assert abs(lsr_correction(c, tm, LOC).total_kms - v) < 0.05


def test_lsrk_agrees_with_astropy_spectralcoord():
    tm = to_time(ROWS[0][2]) + 33 * u.s
    c = pointing_to_sky(74, 10, tm, LOC)
    f0 = 1420.405751768e6 * u.Hz
    sc = SpectralCoord(f0, observer=LOC.get_itrs(tm), target=c, doppler_rest=f0, doppler_convention="radio")
    shift = sc.with_observer_stationary_relative_to("lsrk").to(u.km / u.s).value - sc.to(u.km / u.s).value
    assert abs(shift - lsr_correction(c, tm, LOC).total_kms) < 0.01


def test_lsr_parts_and_lsrd():
    tm = to_time(ROWS[0][2]) + 33 * u.s
    c = pointing_to_sky(74, 10, tm, LOC)
    k = lsr_correction(c, tm, LOC, "lsrk")
    assert k.total_kms == pytest.approx(k.barycentric_kms + k.solar_kms)
    d = lsr_correction(c, tm, LOC, "lsrd")
    assert d.barycentric_kms == k.barycentric_kms and d.solar_kms != k.solar_kms
    with pytest.raises(ValueError):
        lsr_correction(c, tm, LOC, "nope")


def test_mid_time_and_offline_iers():
    assert mid_time("2026-10-27T13:20:44.285Z", 66.0).isot == "2026-10-27T13:21:17.285"
    assert not iers_stale(to_time("2026-10-27T13:20:44"))
    assert iers_stale(to_time("2099-01-01T00:00:00")) and iers_last_mjd() > 61000


def test_beam_footprint_is_a_circle():
    c = SkyCoord(l=100 * u.deg, b=-5 * u.deg, frame="galactic").icrs
    fp = sky.beam_footprint(c, 20.0)
    ring = SkyCoord(ra=fp["ra_deg"] * u.deg, dec=fp["dec_deg"] * u.deg)
    assert len(ring) == 72
    assert np.allclose(c.separation(ring).deg, 10.0, atol=1e-6)
    assert fp["radius_deg"] == 10.0


def test_drift_track_moves_at_sidereal_rate():
    t0 = to_time("2026-10-27T13:00:00")
    tr = sky.drift_track(60, 33, t0, t0 + 3600 * u.s, LOC, n=5)
    a = SkyCoord(ra=tr["ra_deg"][0] * u.deg, dec=tr["dec_deg"][0] * u.deg)
    b = SkyCoord(ra=tr["ra_deg"][-1] * u.deg, dec=tr["dec_deg"][-1] * u.deg)
    # 1 h = 15.04 deg of Earth rotation; the separation is 15.04 deg x cos(dec) for a fixed alt/az (approx, dec changes)
    assert 8.0 < a.separation(b).deg < 15.1


def test_tangent_range():
    assert sky.tangent_range(47, 8.5)["usable"] and sky.tangent_range(300, 8.5)["usable"]
    assert not sky.tangent_range(104.6, 8.5)["usable"] and not sky.tangent_range(90, 8.5)["usable"]
    assert sky.tangent_range(30, 8.5)["r_tangent_kpc"] == pytest.approx(4.25)


def test_galactic_plane_altaz_and_bodies():
    t = to_time("2026-10-27T13:30:00")
    gp = sky.galactic_plane_altaz(t, LOC)
    assert len(gp["alt_deg"]) == 360 and max(gp["alt_deg"]) > 60
    b = sky.bodies(t, LOC)
    assert set(b) == {"sun", "moon"} and b["sun"]["alt_deg"] < 0          # 19:00 IST: Sun set


def entry(alt, az, t, role="sky", dur=66.0):
    hdr = IQHeader(sample_rate=2.4e6, center_freq=1.42e9, start_time=t + "Z", duration_s=dur, n_samples=int(dur * 2.4e6),
                   bits=16, crc_ok=True)
    return FileEntry(id="x", path="x.sdriq", reader="sdriq", header=hdr, role=role, alt_deg=alt, az_deg=az)


def test_compute_pointing_result_and_flags():
    r = compute_pointing(entry(60, 33, "2026-10-27T13:29:24.000"), PROFILE)       # mid = +33 s
    assert abs(r.summary["l_deg"] - 104.6) < 0.1 and abs(r.lsr["total_kms"] - 5.34) < 0.05
    codes = {f.code for f in r.flags}
    assert codes == {"OUTSIDE_TANGENT_RANGE"}                                     # b = -5.4: on the plane
    assert r.lsr["barycentric_kms"] + r.lsr["solar_kms"] == pytest.approx(r.lsr["total_kms"])
    assert r.provenance["function"].endswith("compute_pointing")
    cold = compute_pointing(entry(55, 129, "2026-10-27T14:06:23.946", role="cold"), PROFILE)
    assert "COLD_FIELD_LOW_LAT" not in {f.code for f in cold.flags}              # b = -50.6
    off = compute_pointing(entry(55, 129, "2026-10-27T14:06:23.946", role="sky"), PROFILE)
    assert "OFF_PLANE" in {f.code for f in off.flags}                               # b = -50.6
    low = compute_pointing(entry(15, 33, "2026-10-27T13:29:24.000"), PROFILE, PointingSettings(track_during_file=True))
    assert "LOW_ALTITUDE" in {f.code for f in low.flags} and len(low.track["l_deg"]) == 20


def test_sun_in_beam_flag():
    # pointing at the Sun's own position at noon-ish local time
    t = to_time("2026-10-27T06:30:00")
    sun = sky.bodies(t, LOC)["sun"]
    iso = (t - 33 * u.s).isot
    r = compute_pointing(entry(sun["alt_deg"], sun["az_deg"], iso), PROFILE)
    assert "SUN_IN_BEAM" in {f.code for f in r.flags}
    assert r.bodies["sun"]["separation_deg"] < 1.0 and r.bodies["sun"]["gaussian_rel_gain_db"] > -0.1
    f = next(f for f in r.flags if f.code == "SUN_IN_BEAM")
    assert f.data["inside_half_power"] is True


def test_unknown_altaz_raises():
    e = entry(60, 33, "2026-10-27T13:29:24.000")
    e.alt_deg = None
    with pytest.raises(ValueError):
        compute_pointing(e, PROFILE)
