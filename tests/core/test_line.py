import numpy as np
import pytest

from h1explorer.core.components import ComponentSettings, decompose, flag_component, gsum
from h1explorer.core.line import (LineSettings, band_cut_flag, choose_baseline_windows, default_emission_vrange,
                                  line_summary, smooth, subtract_baseline, v_of_dc, velocity_axis)

DV = 0.25
V = np.arange(-300, 100, DV)            # a descending-free axis is fine: functions never assume order
RNG = np.random.default_rng(3)


def spectrum(comps, noise=0.05):
    T = gsum(V, *[x for c in comps for x in c]) + 0.002 * V + 1.0
    return T + RNG.normal(0, noise, V.size)


def test_velocity_axis():
    f = np.array([1420.405751768e6, 1420.0e6])
    v = velocity_axis(f, 5.0)
    assert v[0] == pytest.approx(5.0) and v[1] == pytest.approx(299792.458 * 0.405751768 / 1420.405751768 + 5.0)
    assert v_of_dc(1420.0e6, 0.0) == pytest.approx(v[1] - 5.0)


def test_default_emission():
    assert default_emission_vrange(50)[0] == (-150, 200) and default_emission_vrange(110) == ((-150, 35), True)
    assert default_emission_vrange(87) == ((-150, 35), True)        # Observation3 notebook range, l = 83-138
    assert default_emission_vrange(200)[1] is False


def test_auto_windows_same_side():
    s = LineSettings()
    ok = np.ones(V.size, bool)
    c = choose_baseline_windows(V, ok, -250.0, s, (-150, 35), 45.0)     
    dc_edge = 299792.458 * 45e3 / 1420.405751768e6 + 5.0
    assert c.windows[0][0] > -250 + dc_edge - 1e-9 and c.windows[0][1] < -150
    assert len(c.windows) == 2 and c.windows[1][0] > 35 and c.windows[1][1] == pytest.approx(V.max())
    # same side = emission above the DC, so channels below the DC must be excluded
    assert not (c.mask & (V < -250)).any()
    c2 = choose_baseline_windows(V, ok, -250.0, LineSettings(baseline_same_side_of_dc=False), (-150, 35), 45.0)
    assert [x.code for x in c2.flags] == ["BASELINE_OPPOSITE_SIDE_OF_DC"] and (c2.mask & (V < -250)).any()
    c3 = choose_baseline_windows(V, ok, -100.0, s, (-150, 35), 45.0)      # DC inside the emission range: both sides, no flag
    assert c3.flags == [] and len(c3.windows) == 2


def test_manual_and_short_baseline():
    ok = np.ones(V.size, bool)
    c = choose_baseline_windows(V, ok, 0.0, LineSettings(baseline_mode="manual", manual_windows_kms=[(50, 60)]), (-150, 35), 45.0)
    assert [x.code for x in c.flags] == ["BASELINE_TOO_SHORT"] and c.width_kms == pytest.approx(9.5)
    with pytest.raises(ValueError):
        choose_baseline_windows(V, ok, 0.0, LineSettings(baseline_mode="manual", manual_windows_kms=[(1000, 2000)]), (-150, 35), 45.0)


def test_band_cut():
    ok = (V > -81) & (V < 100)
    f = band_cut_flag(V, ok, (-150, 35))
    assert f.code == "BAND_CUTS_LINE" and f.data["missing_below_kms"] == pytest.approx(69.0, abs=DV) and f.data["missing_above_kms"] == 0
    assert band_cut_flag(V, np.ones(V.size, bool), (-150, 35)) is None


def test_baseline_removes_slope_and_gives_rms():
    T = spectrum([(10, -50, 8)], noise=0.05)
    ok = np.ones(V.size, bool)
    c = choose_baseline_windows(V, ok, -250.0, LineSettings(), (-150, 35), 45.0)
    TL, base, rms = subtract_baseline(V, T, c.mask, 1)
    assert rms == pytest.approx(0.05, rel=0.2)
    assert abs(np.mean(TL[(V > 40) & (V < 90)])) < 0.02 and TL[np.argmin(abs(V + 50))] == pytest.approx(10, abs=0.3)


def test_smoothing_does_not_move_gap():
    T = np.ones(200)
    T[90:110] = 1000.0                     # garbage inside the masked gap
    ok = np.ones(200, bool); ok[90:110] = False
    sm = smooth(T, ok, 4)
    assert np.isnan(sm[90:110]).all()
    np.testing.assert_allclose(sm[ok], 1.0)         # nothing leaked out of the gap
    assert smooth(T, ok, 1)[0] == 1.0


def test_line_summary():
    T = gsum(V, 10.0, -50.0, 8.0)
    s = line_summary(V, T, np.ones(V.size, bool), (-150, 35))
    assert s["peak_k"] == pytest.approx(10, abs=0.01) and s["v_peak_kms"] == pytest.approx(-50, abs=DV)
    assert s["integral_k_kms"] == pytest.approx(10 * 8 * np.sqrt(2 * np.pi), rel=1e-3)
    assert s["n_h_cm2"] == pytest.approx(1.823e18 * s["integral_k_kms"])


def test_components_recovered_within_2kms():
    truth = [(12.0, 0.0, 7.0), (6.0, -50.0, 10.0), (3.0, -95.0, 9.0)]
    T = spectrum(truth, noise=0.1) - 0.002 * V - 1.0                # baseline already removed
    ok = np.ones(V.size, bool)
    s = ComponentSettings()
    comps = decompose(V, T, ok, 0.1, s)
    assert len(comps) == 3
    for c, t in zip(comps, sorted(truth, key=lambda t: t[1])):
        assert abs(c["v"] - t[1]) < 2.0
    for c in comps:
        _, fl = flag_component(c, V, ok, s)
        assert fl == [] and c["coverage"] > 0.99


def test_component_flags():
    s = ComponentSettings()
    ok = (V > -60)                                                    # band starts inside the line
    c, fl = flag_component(dict(amp=5, v=-70.0, v_err=1, sig=10.0), V, ok, s)
    assert [x.code for x in fl] == ["LOW_COVERAGE"] and c["coverage"] < 0.9
    c, fl = flag_component(dict(amp=5, v=0.0, v_err=1, sig=39.5), V, np.ones(V.size, bool), s)
    assert "SIGMA_AT_BOUND" in [x.code for x in fl]
    assert decompose(V, np.zeros(V.size), np.ones(V.size, bool), 0.1, s) == []
