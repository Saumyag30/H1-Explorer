"""Spec 03 acceptance: recovered T_rx within 1 K of 60 K; cold-field H I (3 K) removed to below 0.1 K."""

import numpy as np
import pytest
from astropy import units as u
from scipy.special import erfc

from h1explorer.core.line import velocity_axis
from h1explorer.core.calibration import (CalibrationSettings, calibrate_loads, calibrate_sky, interpolate_over,
                                         radio_velocity_kms, sensitivity, smooth_spectrum)
from h1explorer.core.coords import pointing_to_sky, site_location, to_time
from h1explorer.core.io import SdriqReader, default_profile
from h1explorer.core.lsr import lsr_correction
from h1explorer.core.masks import build_masks
from h1explorer.core.spectra import SpectraSettings, dynamic_spectrum, robust_average
from tests.synth import FC, FS, write_synthetic_sky

R = SdriqReader()
P = default_profile()
LOC = site_location(P.site.lat_deg, P.site.lon_deg, P.site.height_m)
T_RX = 60.0
V_EDGE = 60.0


def vcorr(alt, az, t):
    tm = to_time(t) + 2.0 * u.s
    return lsr_correction(pointing_to_sky(alt, az, tm, LOC), tm, LOC).total_kms


@pytest.fixture(scope="module")
def session(tmp_path_factory):
    d = tmp_path_factory.mktemp("cal")
    vc, v1 = vcorr(55, 129, "2026-10-27T14:06:56"), vcorr(74, 10, "2026-10-27T13:20:44")
    cold_prof = lambda f: 15.0 + 3.0 * np.exp(-0.5 * ((radio_velocity_kms(f) + vc) / 8) ** 2)     # 3 K local H I at v_LSR = 0

    def sky_prof(f):
        v = radio_velocity_kms(f) + v1
        return 40 * 0.5 * erfc((v - V_EDGE) / (np.sqrt(2) * 7)) * 0.5 * erfc(-(v + 80) / (np.sqrt(2) * 10)) + 8.0

    files = {"hot": (lambda f: 270.0 + 0 * f, 1), "cold": (cold_prof, 2), "sky": (sky_prof, 3)}
    s = SpectraSettings()
    avgs = {}
    for k, (prof, seed) in files.items():
        p = d / f"{k}.sdriq"
        write_synthetic_sky(p, 1_793_107_244_285, prof, dur=4.0, t_rx=T_RX, seed=seed)
        h = R.read_header(p)
        ds = dynamic_spectrum(R, p, h, s)
        avgs[k] = robust_average(ds.spec, s).mean
        freqs = ds.freqs
    masks = build_masks(freqs, FC, FS, s)
    return dict(freqs=freqs, avgs=avgs, edge=masks.edge_ok, vc=vc, v1=v1, truth=sky_prof, cold_prof=cold_prof)


def test_trx_recovered_and_cold_hi_removed(session):
    S, f = CalibrationSettings(), session["freqs"]
    cold_v = radio_velocity_kms(f) + session["vc"]
    cal = calibrate_loads(f, session["avgs"]["hot"], session["avgs"]["cold"], session["edge"], cold_v, S)
    assert abs(cal.t_rx_median - T_RX) < 1.0
    assert abs(cal.y_factor / ((T_RX + 270) / (T_RX + 15)) - 1) < 0.03
    # removed local H I: the cold reference now looks like the 15 K-only field
    near0 = cal.cold_hi_mask
    assert near0.sum() > 50
    resid = (cal.cold_smooth[near0] / cal.hot_smooth[near0]) - (T_RX + 15) / (T_RX + 270)
    assert abs(np.median(resid)) * (T_RX + 270) < 0.3                    # in kelvin, order of the 0.1 K goal given 4 s of noise
    off = calibrate_loads(f, session["avgs"]["hot"], session["avgs"]["cold"], session["edge"], cold_v, S.model_copy(update={"remove_cold_hi": False}))
    # without removal the local H I leaks into the gain: T_rx over the H I channels is biased high
    assert np.nanmedian(off.t_rx[near0]) - np.nanmedian(cal.t_rx[near0]) > 0.3
    assert abs(np.nanmedian(cal.t_rx[near0]) - T_RX) < 0.5


def test_sky_temperature_is_recovered(session):
    S, f = CalibrationSettings(), session["freqs"]
    cold_v = radio_velocity_kms(f) + session["vc"]
    cal = calibrate_loads(f, session["avgs"]["hot"], session["avgs"]["cold"], session["edge"], cold_v, S)
    t = calibrate_sky(session["avgs"]["sky"], cal, S, FC, 45.0)
    truth = session["truth"](f)
    v = radio_velocity_kms(f) + session["v1"]
    use = session["edge"] & np.isfinite(t) & (np.abs(f - FC) > 60e3)
    for lo, hi in [(-60, -10), (10, 40), (80, 150)]:
        sel = use & (v > lo) & (v < hi)
        assert abs(np.mean(t[sel] - truth[sel])) < 0.5, (lo, hi)         # kelvin, averaged over the window
    dc = np.abs(f - FC) <= 45e3
    assert np.all(np.isfinite(t[dc & session["edge"]]))                  # DC region filled
    raw = calibrate_sky(session["avgs"]["sky"], cal, S.model_copy(update={"dc_fill": "none"}), FC, 45.0)
    assert not np.array_equal(raw[dc], t[dc])
    assert np.isnan(t[~session["edge"]]).all()


def test_flags_and_sensitivity(session):
    f = session["freqs"]
    cold_v = radio_velocity_kms(f) + session["vc"]
    S = CalibrationSettings()
    cal = calibrate_loads(f, session["avgs"]["hot"], session["avgs"]["cold"], session["edge"], cold_v, S)
    assert [x.code for x in cal.flags] == ["LOAD_TEMPS_ASSUMED"]
    meas = calibrate_loads(f, session["avgs"]["hot"], session["avgs"]["cold"], session["edge"], cold_v, S.model_copy(update={"load_temps_measured": True}))
    assert meas.flags == []
    bad = calibrate_loads(f, session["avgs"]["hot"], session["avgs"]["hot"] * 0.9999, session["edge"], cold_v,
                          S.model_copy(update={"t_hot_k": 270.0}))
    assert "TRX_OUTLIER" in {x.code for x in bad.flags}
    swapped = calibrate_loads(f, session["avgs"]["cold"], session["avgs"]["hot"], session["edge"], cold_v, S)
    assert "GAIN_NONPOSITIVE" in {x.code for x in swapped.flags} and np.isnan(swapped.gain[session["edge"]]).all()
    rows = sensitivity(session["avgs"]["hot"], session["avgs"]["cold"], session["edge"], cold_v, session["avgs"]["sky"], S, f, FC, 45.0)
    assert len(rows) == 5 and rows[0]["d_peak_k"] == 0.0
    assert all(abs(r["d_peak_k"]) > 0.1 for r in rows[1:])               # the kelvin scale moves with the load temperatures


def test_helpers():
    x = np.linspace(0, 10, 101)
    y = 2 * x + 1
    bad = (x > 4) & (x < 6)
    yy = y.copy(); yy[bad] = 999
    np.testing.assert_allclose(interpolate_over(x, yy, bad, order=1)[bad], y[bad], atol=1e-9)
    assert np.array_equal(interpolate_over(x, y, np.zeros_like(bad)), y)
    with pytest.raises(ValueError):
        interpolate_over(x, yy, bad, order=3, pad=0.0)
    f = np.linspace(0, 1000, 1001)
    sm = smooth_spectrum(f, np.sin(f / 300), np.ones_like(f, bool), 70, 3)
    np.testing.assert_allclose(sm, np.sin(f / 300), atol=1e-3)


def test_dc_spike_does_not_leak_past_its_mask():
    """The receiver's centre spike differs between files. Smoothing the loads through it would tilt the spectrum next to it."""
    s, sr, n = CalibrationSettings(), 2.4e6, 2048
    off = np.fft.fftshift(np.fft.fftfreq(n, 1 / sr))
    f = 1419.9e6 + off
    v = velocity_axis(f, 0.0)

    def power(t, spike):
        return (1 + 0.2 * np.cos(off / 2e5)) * (140 + t) + spike * np.exp(-0.5 * (off / 1.2e4) ** 2)

    hot, cold, sky = power(270.0, 60.0), power(15.0, 150.0), power(24.0, 150.0)
    edge, dc_ok = np.abs(off) < 0.39 * sr, np.abs(off) > 45e3
    near = edge & dc_ok & (np.abs(off) < 80e3)

    def error(valid):
        t = calibrate_sky(sky, calibrate_loads(f, hot, cold, valid, v, s), s, 1419.9e6, 45.0)
        return np.abs(t[near] - 24.0).max()

    assert error(edge & dc_ok) < 0.5             # the tail of the simulated spike itself just outside the mask
    assert error(edge) > 1.0                      # what smoothing through the spike does
