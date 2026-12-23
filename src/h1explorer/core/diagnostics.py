"""Instrument diagnostic: is the structure in the data instrument or sky? (spec 02 section 3)

Port of cell 5 of rotationNew_v3.ipynb. The cold field holds almost no H I beyond a small local peak,
so cold / smoothed-hot should be smooth. Narrow structure, especially at the centre frequency or as a
periodic ripple, is instrumental. Nothing here is applied automatically: suggested spurs are only suggestions.

Choices the spec leaves open, made here and documented:
  * step size = median(ratio in +50..+200 kHz) / median(ratio in -200..-50 kHz) - 1;
  * ripple: the ratio over +50..+950 kHz is divided by a quadratic fit, resampled on a uniform offset grid,
    Hann-windowed and Fourier transformed; amplitude is the fractional amplitude of the strongest line with a
    period of 10-50 kHz;
  * spurs: runs of channels where |ratio - running median (31 ch)| exceeds 6 robust sigma, runs separated by
    at most 2 channels merged, the DC mask region excluded.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.signal import savgol_filter

from h1explorer.core.constants import C_KMS, F0_HZ
from h1explorer.core.flags import make_flag
from h1explorer.core.models import Flag

SMOOTH_HZ = 70e3            # Savitzky-Golay window on the hot spectrum (cell 5 of the v3 notebook)
STEP_FLAG = 0.02            # COLD_STEP_AT_DC above this fractional step
RIPPLE_FLAG = 0.01          # RIPPLE_DETECTED above this fractional amplitude
RIPPLE_PERIOD_KHZ = (10.0, 50.0)
RIPPLE_RANGE_KHZ = (50.0, 950.0)
SPUR_NSIGMA = 6.0
SPUR_RUNNING_MEDIAN = 31
SPUR_MERGE_GAP = 2


@dataclass
class Ripple:
    period_khz: float | None
    amplitude: float | None       # fractional


@dataclass
class DiagnosticResult:
    offset_khz: np.ndarray
    ratio: np.ndarray             # cold / smoothed hot; NaN outside the usable band
    step: float | None            # fractional step across DC
    ripple: Ripple
    suggested_spurs_khz: list[tuple[float, float]]
    flags: list[Flag] = field(default_factory=list)


def smooth_hot(freqs: np.ndarray, hot: np.ndarray, usable: np.ndarray, window_hz: float = SMOOTH_HZ) -> np.ndarray:
    """Savitzky-Golay (order 3) over about 70 kHz on the usable channels; the window is odd."""
    n = int(round(window_hz / float(np.median(np.diff(freqs))))) | 1
    out = hot.astype(np.float64).copy()
    out[usable] = savgol_filter(hot[usable], n, 3)
    return out


def _running_median(y: np.ndarray, n: int) -> np.ndarray:
    pad = n // 2
    yp = np.pad(y, pad, mode="edge")
    return np.median(np.lib.stride_tricks.sliding_window_view(yp, n), axis=1)


def find_spurs(off_khz: np.ndarray, ratio: np.ndarray, ok: np.ndarray, chan_khz: float) -> list[tuple[float, float]]:
    """Suggested spur ranges (kHz offsets), see the module docstring."""
    idx = np.where(ok & np.isfinite(ratio))[0]
    if idx.size < SPUR_RUNNING_MEDIAN * 2:
        return []
    r = ratio[idx]
    d = r - _running_median(r, SPUR_RUNNING_MEDIAN)
    sig = 1.4826 * np.median(np.abs(d - np.median(d))) + 1e-30
    hit = idx[np.abs(d) > SPUR_NSIGMA * sig]
    runs: list[list[int]] = []
    for i in hit:
        if runs and i - runs[-1][-1] <= SPUR_MERGE_GAP + 1:
            runs[-1].append(int(i))
        else:
            runs.append([int(i)])
    return [(float(off_khz[r[0]] - chan_khz / 2), float(off_khz[r[-1]] + chan_khz / 2)) for r in runs]


def measure_ripple(off_khz: np.ndarray, ratio: np.ndarray, ok: np.ndarray) -> Ripple:
    lo, hi = RIPPLE_RANGE_KHZ
    sel = ok & np.isfinite(ratio) & (off_khz >= lo) & (off_khz <= hi)
    if sel.sum() < 64:
        return Ripple(None, None)
    x, y = off_khz[sel], ratio[sel]
    y = y / np.polyval(np.polyfit(x, y, 2), x) - 1.0                      # fractional deviation from a smooth trend
    step = float(np.median(np.diff(x)))
    grid = np.arange(x[0], x[-1], step)
    y = np.interp(grid, x, y)
    w = np.hanning(len(y))
    spec = np.abs(np.fft.rfft(y * w)) * 2.0 / w.sum()                     # amplitude of a sinusoid
    freq = np.fft.rfftfreq(len(y), step)                                  # cycles per kHz
    with np.errstate(divide="ignore"):
        period = np.where(freq > 0, 1.0 / freq, np.inf)
    band = (period >= RIPPLE_PERIOD_KHZ[0]) & (period <= RIPPLE_PERIOD_KHZ[1])
    if not band.any():
        return Ripple(None, None)
    k = int(np.argmax(np.where(band, spec, -1)))
    return Ripple(float(period[k]), float(spec[k]))


def instrument_diagnostic(freqs: np.ndarray, center_freq: float, hot: np.ndarray, cold: np.ndarray,
                          edge_ok: np.ndarray, dc_mask_khz: float = 45.0) -> DiagnosticResult:
    """Cold / smoothed-hot ratio and what is in it. `hot` and `cold` are RFI-clean average spectra."""
    off_khz = (freqs - center_freq) / 1e3
    chan_khz = float(np.median(np.diff(freqs))) / 1e3
    hot_s = smooth_hot(freqs, hot, edge_ok)
    ratio = np.full(len(freqs), np.nan)
    ratio[edge_ok] = cold[edge_ok] / hot_s[edge_ok]

    lo = edge_ok & (off_khz >= -200) & (off_khz <= -50)
    hi = edge_ok & (off_khz >= 50) & (off_khz <= 200)
    step = float(np.median(ratio[hi]) / np.median(ratio[lo]) - 1.0) if lo.any() and hi.any() else None
    ripple = measure_ripple(off_khz, ratio, edge_ok)
    away_from_dc = edge_ok & (np.abs(off_khz) > dc_mask_khz)
    spurs = find_spurs(off_khz, ratio, away_from_dc, chan_khz)

    flags: list[Flag] = []
    if step is not None and abs(step) > STEP_FLAG:
        flags.append(make_flag("COLD_STEP_AT_DC", f"cold/hot ratio steps by {100 * step:+.1f} % across the DC (flag above {100 * STEP_FLAG:.0f} %)",
                               data={"step": step}))
    if ripple.amplitude is not None and ripple.amplitude > RIPPLE_FLAG:
        flags.append(make_flag("RIPPLE_DETECTED", f"ripple of {100 * ripple.amplitude:.1f} % with period {ripple.period_khz:.1f} kHz over +50..+950 kHz",
                               data={"amplitude": ripple.amplitude, "period_khz": ripple.period_khz}))
    if spurs:
        flags.append(make_flag("SPUR_IN_BAND", "suggested spur ranges (kHz): " + ", ".join(f"{a:.0f} to {b:.0f}" for a, b in spurs),
                               data={"spurs_khz": spurs}))
    return DiagnosticResult(off_khz, ratio, step, ripple, spurs, flags)


def velocity_of_offset_khz(off_khz: float, center_freq: float, vcorr_kms: float) -> float:
    """v_LSR of a frequency offset from the centre (radio convention), given the file's LSR correction."""
    f = center_freq + off_khz * 1e3
    return C_KMS * (F0_HZ - f) / F0_HZ + vcorr_kms


def dc_velocity_table(center_freq: float, files: list[dict], spurs_khz: list[tuple[float, float]] | None = None,
                      emission_ranges: dict[str, tuple[float, float]] | None = None) -> tuple[list[dict], list[Flag]]:
    """Where the DC (and each suggested spur) falls in v_LSR for each sky file (last table of cell 5).

    files: dicts with id, name, l_deg, vcorr_kms. emission_ranges: file id -> (v_low, v_high) of the expected
    emission (spec 05 section 3); DC_IN_EMISSION is raised when the DC lies inside it."""
    rows, flags = [], []
    for f in files:
        v_dc = velocity_of_offset_khz(0.0, center_freq, f["vcorr_kms"])
        row = dict(id=f["id"], name=f["name"], l_deg=f["l_deg"], v_dc_lsr_kms=v_dc,
                   spurs=[dict(offset_khz=(a, b), v_lsr_kms=tuple(sorted((velocity_of_offset_khz(a, center_freq, f["vcorr_kms"]),
                                                                          velocity_of_offset_khz(b, center_freq, f["vcorr_kms"]))))) for a, b in (spurs_khz or [])])
        rng = (emission_ranges or {}).get(f["id"])
        row["dc_in_emission"] = bool(rng and rng[0] <= v_dc <= rng[1])
        if row["dc_in_emission"]:
            flags.append(make_flag("DC_IN_EMISSION", f"{f['name']}: DC at v_LSR = {v_dc:+.1f} km/s, inside the expected emission range {rng[0]:g} to {rng[1]:g} km/s",
                                   target=f["id"], data={"v_dc": v_dc, "range": rng}))
        rows.append(row)
    return rows, flags
