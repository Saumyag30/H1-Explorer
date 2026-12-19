import numpy as np

from h1explorer.core.diagnostics import dc_velocity_table, instrument_diagnostic, velocity_of_offset_khz
from tests.synth import FC, FS

FREQS = FC + np.fft.fftshift(np.fft.fftfreq(2048, 1 / FS))
OFF = (FREQS - FC) / 1e3
EDGE = np.abs(FREQS - FC) <= 0.39 * FS


RNG = np.random.default_rng(3)


def spectra(step=0.0, ripple_amp=0.0, ripple_period=17.0, spur=None):
    hot = 1000.0 * (1 + 0.1 * np.cos(2 * np.pi * 1.1 * OFF / 1200)) + 0 * OFF
    cold = 0.25 * hot * (1 + 0.002 * RNG.standard_normal(len(hot)))      # channel noise, as in real averaged spectra
    cold = cold * np.where(OFF > 0, 1 + step, 1.0)
    cold = cold * (1 + ripple_amp * np.sin(2 * np.pi * OFF / ripple_period) * (OFF > 50))
    if spur:
        k = np.argmin(np.abs(OFF - spur))
        cold[k:k + 3] *= 1.3
    return hot, cold


def test_clean_instrument_has_no_flags():
    hot, cold = spectra()
    d = instrument_diagnostic(FREQS, FC, hot, cold, EDGE)
    assert d.flags == [] and abs(d.step) < 1e-3 and d.suggested_spurs_khz == []
    assert d.ripple.amplitude < 0.005


def test_step_ripple_and_spur_are_found():
    hot, cold = spectra(step=0.10, ripple_amp=0.025, ripple_period=17.0, spur=810.0)
    d = instrument_diagnostic(FREQS, FC, hot, cold, EDGE)
    assert abs(d.step - 0.10) < 0.01
    assert abs(d.ripple.period_khz - 17.0) < 1.5 and abs(d.ripple.amplitude - 0.025) < 0.006
    assert {f.code for f in d.flags} == {"COLD_STEP_AT_DC", "RIPPLE_DETECTED", "SPUR_IN_BAND"}
    # A strong ripple also produces a few 1-2 channel suggestions at its peaks (a running median cannot follow
    # it), so only check that the injected spur is covered. Suggestions are never applied automatically.
    assert any(lo <= 811 <= hi for lo, hi in d.suggested_spurs_khz)
    assert d.ratio[~EDGE].size and np.isnan(d.ratio[~EDGE]).all()


def test_dc_velocity_table_and_flag():
    # centre 1420.000 MHz: v_topo(DC) = +85.6 km/s (REVIEW_AND_CONSTANTS.md)
    assert abs(velocity_of_offset_khz(0, 1420e6, 0.0) - 85.6) < 0.1
    files = [dict(id="a", name="a", l_deg=47.0, vcorr_kms=-2.0), dict(id="b", name="b", l_deg=104.6, vcorr_kms=5.3)]
    rows, flags = dc_velocity_table(1420e6, files, spurs_khz=[(760.0, 860.0)],
                                    emission_ranges={"a": (-150.0, 200.0), "b": (-150.0, 35.0)})
    assert [r["dc_in_emission"] for r in rows] == [True, False]
    assert [f.code for f in flags] == ["DC_IN_EMISSION"] and flags[0].target == "a"
    lo, hi = rows[0]["spurs"][0]["v_lsr_kms"]
    assert lo < hi and abs(velocity_of_offset_khz(760, 1420e6, -2.0) - hi) < 1e-9
