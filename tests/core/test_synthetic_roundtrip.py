"""The ported synthetic writer must give hot/cold power in the ratio (T_rx + T_hot)/(T_rx + T_cold)."""

import numpy as np

from h1explorer.core.io import SdriqReader
from tests.synth import FC, FS, write_synthetic_sky

T_RX = 60.0


def band_power(path):
    r = SdriqReader()
    h = r.read_header(path)
    acc, n = 0.0, 0
    for iq in r.iter_chunks(path, h, 2 ** 16):
        iq = iq - iq.mean()
        acc += np.sum(np.abs(iq.astype(np.complex128)) ** 2)
        n += len(iq)
    return acc / n


def test_hot_cold_power_ratio(tmp_path):
    hot, cold = tmp_path / "hot.sdriq", tmp_path / "cold.sdriq"
    write_synthetic_sky(hot, 1_793_107_244_285, lambda f: 270.0 + 0 * f, dur=1.0, t_rx=T_RX, seed=1)
    write_synthetic_sky(cold, 1_793_107_244_285, lambda f: 15.0 + 0 * f, dur=1.0, t_rx=T_RX, seed=2)
    ratio = band_power(hot) / band_power(cold)
    assert abs(ratio - (T_RX + 270) / (T_RX + 15)) / ((T_RX + 270) / (T_RX + 15)) < 0.02
    h = SdriqReader().read_header(hot)
    assert (h.sample_rate, h.center_freq, h.bits) == (FS, FC, 16) and h.crc_ok
