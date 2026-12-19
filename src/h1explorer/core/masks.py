"""Band-edge, DC and spur masks (spec 02 section 2.3).

Boolean arrays: True means usable. Port of masks() from the Observation3 v2 notebook and
clean_dc_and_edges() from hi_rotation.py.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from h1explorer.core.spectra import SpectraSettings


@dataclass
class Masks:
    edge_ok: np.ndarray
    dc_ok: np.ndarray
    spur_ok: np.ndarray

    @property
    def usable(self) -> np.ndarray:
        return self.edge_ok & self.dc_ok & self.spur_ok


def build_masks(freqs: np.ndarray, center_freq: float, sample_rate: float, s: SpectraSettings) -> Masks:
    """edge_ok: inside the flat part of the band, |offset| <= (0.5 - edge_fraction) x sample rate.
    dc_ok: outside the DC half-width (always True in 'interpolate' mode, where the region is filled instead).
    spur_ok: outside every (low, high) offset range in spurs_khz."""
    off = freqs - center_freq
    edge_ok = np.abs(off) <= (0.5 - s.edge_fraction) * sample_rate
    dc_ok = np.ones_like(edge_ok) if s.dc_mode == "interpolate" else np.abs(off) > s.dc_mask_khz * 1e3
    spur_ok = np.ones_like(edge_ok)
    for lo, hi in s.spurs_khz:
        spur_ok &= ~((off >= lo * 1e3) & (off <= hi * 1e3))
    return Masks(edge_ok, dc_ok, spur_ok)


def interpolate_dc(freqs: np.ndarray, power: np.ndarray, center_freq: float, halfwidth_hz: float) -> np.ndarray:
    """Replace the zero-IF DC spike by a quadratic fitted to the channels between 1x and 4x `halfwidth_hz`
    from the centre (the same geometry as hi_rotation.clean_dc_and_edges). Returns a copy."""
    p = power.copy()
    off = np.abs(freqs - center_freq)
    dc = off <= halfwidth_hz
    side = (off > halfwidth_hz) & (off <= 4 * halfwidth_hz)
    if dc.any() and side.sum() >= 3:
        coef = np.polyfit(freqs[side] - center_freq, p[side], 2)
        p[dc] = np.polyval(coef, freqs[dc] - center_freq)
    return p
