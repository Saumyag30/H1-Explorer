import numpy as np
import pytest

from h1explorer.core.io.sdriq import SdriqReader, timestamp_to_seconds
from tests.synth import write_sdriq_raw

R = SdriqReader()


def make(tmp_path, bits=16, n=4800, **kw):
    rng = np.random.default_rng(0)
    full = 30000 if bits == 16 else 8_000_000
    iq = rng.integers(-full, full, n) + 1j * rng.integers(-full, full, n)
    p = tmp_path / "a.sdriq"
    write_sdriq_raw(p, iq, bits=bits, **kw)
    return p, iq


@pytest.mark.parametrize("bits", [16, 24])
def test_header_fields(tmp_path, bits):
    p, _ = make(tmp_path, bits=bits, fs=2_400_000, fc=1_420_000_000, ts_ms=1_793_107_244_285)
    h = R.read_header(p)
    assert (h.sample_rate, h.center_freq, h.bits, h.n_samples) == (2_400_000, 1_420_000_000, bits, 4800)
    assert h.crc_ok is True and h.time_source == "header"
    assert h.duration_s == pytest.approx(4800 / 2_400_000)
    assert h.start_time == "2026-10-27T13:20:44.285Z"


def test_bad_crc(tmp_path):
    p, _ = make(tmp_path, bad_crc=True)
    assert R.read_header(p).crc_ok is False


def test_timestamp_ms_vs_seconds():
    assert timestamp_to_seconds(1_793_107_244_285) == 1_793_107_244.285
    assert timestamp_to_seconds(1_793_107_244) == 1_793_107_244.0


def test_short_and_bad_sample_size(tmp_path):
    p = tmp_path / "s.sdriq"
    p.write_bytes(b"\0" * 10)
    with pytest.raises(ValueError, match="shorter"):
        R.read_header(p)
    from tests.synth import pack_header
    p.write_bytes(pack_header(2_400_000, 1_420_000_000, 1, 12))
    with pytest.raises(ValueError, match="unsupported sample size"):
        R.read_header(p)


@pytest.mark.parametrize("bits,scale", [(16, 32768.0), (24, 8388608.0)])
def test_chunks_values_and_dropped_tail(tmp_path, bits, scale):
    p, iq = make(tmp_path, bits=bits, n=1000)
    h = R.read_header(p)
    chunks = list(R.iter_chunks(p, h, 300))
    assert len(chunks) == 3 and all(c.dtype == np.complex64 and len(c) == 300 for c in chunks)
    got = np.concatenate(chunks)
    np.testing.assert_allclose(got.real, iq[:900].real / scale, rtol=1e-6)
    np.testing.assert_allclose(got.imag, iq[:900].imag / scale, rtol=1e-6)


def test_truncated_bytes(tmp_path):
    p, _ = make(tmp_path, extra_bytes=3)
    h = R.read_header(p)
    assert R.truncated_bytes(p, h) == 3 and h.n_samples == 4800


def test_clip_fraction(tmp_path):
    iq = np.zeros(2_400_000 * 2, dtype=complex)
    iq[:1000] = 32767 + 0j                       # 1000 of 9.6e6 components at full scale
    p = tmp_path / "c.sdriq"
    write_sdriq_raw(p, iq)
    h = R.read_header(p)
    assert R.clip_fraction(p, h) == pytest.approx(1000 / (2 * len(iq)))


def test_file_can_be_deleted_after_reading(tmp_path):
    # Windows keeps a mapped file locked; this must not raise there either.
    p, _ = make(tmp_path)
    h = R.read_header(p)
    for _ in R.iter_chunks(p, h, 1000):
        pass
    R.clip_fraction(p, h)
    p.unlink()
    assert not p.exists()


def test_early_close_of_generator_releases(tmp_path):
    p, _ = make(tmp_path)
    h = R.read_header(p)
    g = R.iter_chunks(p, h, 1000)
    next(g)
    g.close()
    p.unlink()
