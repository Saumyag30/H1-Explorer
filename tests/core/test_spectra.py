import threading

import numpy as np
import pytest
from scipy import signal as sig

from h1explorer.core.cache import Cache
from h1explorer.core.io import SdriqReader, default_profile
from h1explorer.core.masks import build_masks, interpolate_dc
from h1explorer.core.spectra import (Cancelled, SpectraSettings, cached_dynamic_spectrum, dynamic_spectrum,
                                     make_window, robust_average)
from tests.synth import FC, FS, write_sdriq_raw, write_synthetic_sky

R = SdriqReader()


def hdr(p):
    return R.read_header(p)


def noise_file(tmp_path, n=2 * FS, fs=FS, sigma=3000.0, tone_hz=None, tone_amp=0.0, seed=0, name="n.sdriq"):
    rng = np.random.default_rng(seed)
    iq = sigma * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    if tone_hz is not None:
        iq = iq + tone_amp * np.exp(2j * np.pi * tone_hz * np.arange(n) / fs)
    iq = np.round(iq)
    p = tmp_path / name
    write_sdriq_raw(p, iq, fs=fs)
    return p, iq


def test_window_is_periodic_hann():
    w = make_window("hann", 8)
    np.testing.assert_allclose(w, sig.get_window("hann", 8, fftbins=True), rtol=1e-6)
    assert make_window("rect", 4).tolist() == [1, 1, 1, 1]


def test_white_noise_gives_flat_spectrum_equal_to_variance(tmp_path):
    p, iq = noise_file(tmp_path)
    ds = dynamic_spectrum(R, p, hdr(p), SpectraSettings())
    var = np.var(iq / 32768.0)
    assert ds.spec.shape == (2, 2048) and ds.freqs.shape == (2048,)
    assert abs(ds.spec[:, 100:-100].mean() / var - 1) < 0.01          # normalisation 1/sum(w^2)
    assert np.all(np.diff(ds.freqs) > 0) and ds.freqs[1024] == FC     # ascending, DC channel at the centre
    chunk = FS - FS % 2048                                              # chunks are a whole number of FFTs
    np.testing.assert_allclose(ds.times, [0.5 * chunk / FS, 1.5 * chunk / FS])


def test_tone_lands_on_the_right_side_of_the_centre(tmp_path):
    p, _ = noise_file(tmp_path, tone_hz=100e3, tone_amp=8000.0)
    ds = dynamic_spectrum(R, p, hdr(p), SpectraSettings())
    k = int(np.argmax(ds.spec.mean(axis=0)))
    assert abs((ds.freqs[k] - FC) - 100e3) <= FS / 2048                 # +100 kHz, not -100 kHz


def test_matches_the_notebook_welch(tmp_path):
    """v3 notebook: scipy.signal.welch(iq, nperseg=nfft, window='hann', return_onesided=False) on 1 s chunks.
    Differences are limited to the DC region (per-segment vs per-chunk mean removal)."""
    p, iq = noise_file(tmp_path, tone_hz=-300e3, tone_amp=4000.0)
    ds = dynamic_spectrum(R, p, hdr(p), SpectraSettings())
    scaled = (iq / 32768.0).astype(np.complex64)
    chunk = FS - FS % 2048
    for i in range(2):
        _, pw = sig.welch(scaled[i * chunk:(i + 1) * chunk], fs=FS, nperseg=2048, return_onesided=False, window="hann")
        ref = np.fft.fftshift(pw) * FS                                   # welch 'density' -> same scale as ours
        off = np.abs(ds.freqs - FC)
        m = off > 20e3
        np.testing.assert_allclose(ds.spec[i][m], ref[m], rtol=2e-3)


def test_settings_overlap_window_and_time_range(tmp_path):
    p, _ = noise_file(tmp_path, n=4 * FS)
    full = dynamic_spectrum(R, p, hdr(p), SpectraSettings())
    part = dynamic_spectrum(R, p, hdr(p), SpectraSettings(time_range_s=(1.0, 3.0)))
    assert full.spec.shape[0] == 4 and part.spec.shape[0] == 2          # chunks whose centre is in 1..3 s
    np.testing.assert_allclose(part.spec, full.spec[1:3])
    ov = dynamic_spectrum(R, p, hdr(p), SpectraSettings(overlap=0.0, window="blackman"))
    assert ov.spec.shape == full.spec.shape and not np.allclose(ov.spec, full.spec)
    q, _ = noise_file(tmp_path, n=40000, fs=20000, name="slow.sdriq")
    with pytest.raises(ValueError, match="shorter than one FFT"):
        dynamic_spectrum(R, q, hdr(q), SpectraSettings(nfft=2048, chunk_s=0.1))      # 0.1 s = 2000 samples < 2048


def test_progress_and_cancellation(tmp_path):
    p, _ = noise_file(tmp_path, n=4 * FS)
    calls = []
    dynamic_spectrum(R, p, hdr(p), SpectraSettings(), progress=lambda f, m: calls.append(f))
    assert calls == [0.25, 0.5, 0.75, 1.0]
    ev = threading.Event()
    seen = []

    def prog(f, m):
        seen.append(f)
        if len(seen) == 2:
            ev.set()

    with pytest.raises(Cancelled):
        dynamic_spectrum(R, p, hdr(p), SpectraSettings(), progress=prog, cancel=ev)
    assert len(seen) == 2                                                # stopped within one chunk


def test_cache_hit_only_when_fft_settings_unchanged(tmp_path):
    p, _ = noise_file(tmp_path)
    cache = Cache(tmp_path / "ws")
    s = SpectraSettings()
    a, hit = cached_dynamic_spectrum(cache, R, p, hdr(p), s)
    assert not hit
    b, hit = cached_dynamic_spectrum(cache, R, p, hdr(p), s.model_copy(update={"dc_mask_khz": 100.0, "rfi_nsigma": 5.0}))
    assert hit                                                           # mask and RFI settings do not touch the FFT
    np.testing.assert_array_equal(a.spec, b.spec)
    _, hit = cached_dynamic_spectrum(cache, R, p, hdr(p), s.model_copy(update={"nfft": 1024}))
    assert not hit
    assert cache.size_bytes("spectra") > 0 and cache.clear("spectra") == 4        # 2 entries x (npz + json)
    _, hit = cached_dynamic_spectrum(cache, R, p, hdr(p), s)
    assert not hit


def test_cache_misses_when_file_changes(tmp_path):
    p, _ = noise_file(tmp_path)
    cache = Cache(tmp_path / "ws")
    cached_dynamic_spectrum(cache, R, p, hdr(p), SpectraSettings())
    noise_file(tmp_path, n=2 * FS + 4096, seed=5)                         # rewrites the same file name: new size
    _, hit = cached_dynamic_spectrum(cache, R, p, hdr(p), SpectraSettings())
    assert not hit


def synth_pair(tmp_path, rfi_in_hot):
    hot, cold = tmp_path / "hot.sdriq", tmp_path / "cold.sdriq"
    write_synthetic_sky(hot, 1_793_107_244_285, lambda f: 270.0 + 0 * f, dur=4.0, t_rx=60.0, rfi=rfi_in_hot, seed=1)
    write_synthetic_sky(cold, 1_793_107_244_285, lambda f: 15.0 + 0 * f, dur=4.0, t_rx=60.0, seed=2)
    return hot, cold


def test_rfi_burst_is_rejected_and_average_unbiased(tmp_path):
    hot, cold = synth_pair(tmp_path, True)
    s = SpectraSettings()
    ds_h = dynamic_spectrum(R, hot, hdr(hot), s)
    ds_c = dynamic_spectrum(R, cold, hdr(cold), s)
    m = build_masks(ds_h.freqs, FC, FS, s).usable
    ah, ac = robust_average(ds_h.spec, s, ds_h.times), robust_average(ds_c.spec, s)
    assert ah.rows_kept.tolist() == [True, False, True]                   # 3 chunks; the burst sits in the second
    assert {f.code for f in ah.flags} >= {"RFI_ROWS_DROPPED"}
    ratio = ah.mean[m].sum() / ac.mean[m].sum()
    assert abs(ratio / (330.0 / 75.0) - 1) < 0.02
    off = robust_average(ds_h.spec, s.model_copy(update={"rfi_row_reject": False, "rfi_cell_clip": False}))
    assert off.mean[m].sum() / ac.mean[m].sum() > 1.5 * (330.0 / 75.0)    # without rejection the burst dominates
    assert ah.clipped_per_row[1] == 1.0 and ah.clipped_per_channel.shape == (2048,)


def test_rfi_high_flag(tmp_path):
    rng = np.random.default_rng(0)
    spec = rng.chisquare(2, size=(10, 64)).astype(np.float32)
    spec[:, :20] *= np.where(rng.random((10, 20)) < 0.5, 1e4, 1.0)          # many outlier cells in a third of the channels
    avg = robust_average(spec, SpectraSettings(rfi_nsigma=4.0))
    assert avg.flagged_fraction > 0.10 and "RFI_HIGH" in {f.code for f in avg.flags}


def test_masks_follow_settings_to_one_channel():
    freqs = FC + np.fft.fftshift(np.fft.fftfreq(2048, 1 / FS))
    s = SpectraSettings(edge_fraction=0.11, dc_mask_khz=45.0, spurs_khz=[(760.0, 860.0)])
    m = build_masks(freqs, FC, FS, s)
    ch = FS / 2048
    off = freqs - FC
    assert abs((~m.edge_ok & (off > 0)).sum() - round(0.11 * 2048)) <= 1
    assert abs((~m.dc_ok).sum() * ch - 2 * 45e3) <= 2 * ch
    assert abs((~m.spur_ok).sum() * ch - 100e3) <= 2 * ch
    assert m.usable.sum() < m.edge_ok.sum()
    mi = build_masks(freqs, FC, FS, s.model_copy(update={"dc_mode": "interpolate"}))
    assert mi.dc_ok.all()


def test_interpolate_dc_fills_a_spike():
    freqs = FC + np.fft.fftshift(np.fft.fftfreq(2048, 1 / FS))
    p = 1.0 + 1e-9 * (freqs - FC) ** 2 / 1e3
    spiky = p.copy()
    spiky[1024] += 100.0
    fixed = interpolate_dc(freqs, spiky, FC, 6e3)
    assert abs(fixed[1024] / p[1024] - 1) < 1e-3 and spiky[1024] > 50
    np.testing.assert_array_equal(fixed[np.abs(freqs - FC) > 6e3], spiky[np.abs(freqs - FC) > 6e3])


def test_settings_from_profile_and_schema():
    s = SpectraSettings.from_profile(default_profile())
    assert (s.edge_fraction, s.dc_mask_khz, s.spurs_khz) == (0.11, 45.0, [])
    props = SpectraSettings.model_json_schema()["properties"]
    assert all("description" in p for p in props.values())
