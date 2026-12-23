"""Velocity axis, baseline windows, baseline subtraction, smoothing and line summary (spec 05).

Ports `hi_rotation.subtract_baseline` and the baseline cell of observation3/outer_rotation_v2.ipynb. Velocities are
v_LSR in km/s (radio convention), masks are True where usable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field

from h1explorer.core.constants import C_KMS, F0_HZ
from h1explorer.core.flags import make_flag
from h1explorer.core.models import Flag

N_H_PER_K_KMS = 1.823e18      # cm^-2 per K km/s, optically thin (Dickey & Lockman 1990)

# l range (deg) -> (emission v_LSR range, verified). Spec 05 section 3; the last two rows are placeholders.
# The second row starts at 83, not 90: outer_rotation_v2.ipynb uses this range for all its pointings, l = 83-138. Near l = 90 the
# terminal velocity is within a few km/s of zero, so nothing is expected far above it.
_EMISSION_BY_QUADRANT = (
    ((0.0, 83.0), (-150.0, 200.0), True),
    ((83.0, 180.0), (-150.0, 35.0), True),
    ((180.0, 270.0), (-50.0, 150.0), False),
    ((270.0, 360.0), (-200.0, 150.0), False),
)


def default_emission_vrange(l_deg: float) -> tuple[tuple[float, float], bool]:
    """Default v_LSR range that may contain H I, and whether that default has been verified (spec 05 section 3)."""
    l = l_deg % 360.0
    for (a, b), rng, ok in _EMISSION_BY_QUADRANT:
        if a <= l < b:
            return rng, ok
    raise ValueError(f"bad longitude {l_deg}")


class LineSettings(BaseModel):
    baseline_mode: Literal["auto", "manual"] = Field("auto", title="Baseline windows", description="auto: one window per file from its own centre frequency (outside the emission range). manual: the windows below.")
    emission_vrange_kms: tuple[float, float] | None = Field(None, title="Emission range (km/s)", description="v_LSR range that may contain H I; never used for the baseline. Empty = default for the file's quadrant of l.")
    baseline_same_side_of_dc: bool = Field(True, title="Baseline on line side of DC", description="Take the baseline only on the same side of the DC as the emission (Observation3 showed a 10 % step across the DC).")
    base_dc_gap_kms: float = Field(5.0, ge=0, title="Gap next to DC (km/s)", description="Extra margin beyond the DC mask, km/s.")
    min_baseline_kms: float = Field(20.0, gt=0, title="Shortest baseline (km/s)", description="BASELINE_TOO_SHORT is raised below this total window width, km/s.")
    manual_windows_kms: list[tuple[float, float]] = Field(default_factory=list, title="Manual windows (km/s)", description="v_LSR windows used when baseline_mode is manual, e.g. [(140, 170), (230, 290)].")
    baseline_order: int = Field(1, ge=0, le=5, title="Baseline order", description="Polynomial order of the baseline.")
    smooth_channels: int = Field(4, ge=1, title="Smoothing (channels)", description="Boxcar width after calibration, channels (4 x 0.25 = about 1 km/s). Masked channels are excluded from the average.")


def velocity_axis(freqs_hz: np.ndarray, lsr_total_kms: float) -> np.ndarray:
    """v_LSR = c (f0 - f)/f0 + correction (spec 04). Radio convention; positive = receding."""
    return C_KMS * (F0_HZ - np.asarray(freqs_hz, dtype=np.float64)) / F0_HZ + lsr_total_kms


def v_of_dc(center_freq_hz: float, lsr_total_kms: float) -> float:
    return float(velocity_axis(np.array([center_freq_hz]), lsr_total_kms)[0])


def usable_velocity_range(v: np.ndarray, usable: np.ndarray) -> tuple[float, float]:
    return float(v[usable].min()), float(v[usable].max())


@dataclass
class BaselineChoice:
    mask: np.ndarray                         # channels used for the fit
    windows: list[tuple[float, float]]       # (lo, hi) v_LSR actually covered, one per side
    width_kms: float                         # total covered width (sum of window spans)
    flags: list[Flag] = field(default_factory=list)


def choose_baseline_windows(v: np.ndarray, usable: np.ndarray, v_dc: float, s: LineSettings,
                            emission: tuple[float, float], dc_mask_khz: float) -> BaselineChoice:
    """Port of the baseline cell of outer_rotation_v2 (BASE_WINS = "auto"); manual windows are used as given.

    auto: usable channels outside `emission`, farther than the DC mask plus base_dc_gap from the DC, and, if
    baseline_same_side_of_dc, on the same side of the DC as the emission. If the DC lies inside the emission
    range there is no clean side and both sides are used."""
    flags: list[Flag] = []
    if s.baseline_mode == "manual":
        base = np.zeros_like(usable)
        for a, b in s.manual_windows_kms:
            base |= usable & (v > a) & (v < b)
    else:
        dc_edge = C_KMS * dc_mask_khz * 1e3 / F0_HZ + s.base_dc_gap_kms
        side = 0.0
        if s.baseline_same_side_of_dc:
            side = float(np.sign(0.5 * (emission[0] + emission[1]) - v_dc))
            if emission[0] - dc_edge < v_dc < emission[1] + dc_edge:
                side = 0.0
        out_line = (v < emission[0]) | (v > emission[1])
        far_dc = np.abs(v - v_dc) > dc_edge
        same = np.ones_like(usable) if side == 0 else (np.sign(v - v_dc) == side)
        base = usable & out_line & far_dc & same
        if not s.baseline_same_side_of_dc:
            lo_side, hi_side = (base & (v < v_dc)).any(), (base & (v > v_dc)).any()
            mid_side = np.sign(0.5 * (emission[0] + emission[1]) - v_dc)
            if (lo_side and mid_side > 0) or (hi_side and mid_side < 0):
                flags.append(make_flag("BASELINE_OPPOSITE_SIDE_OF_DC", "the baseline includes channels on the other side of the DC from the emission"))
    # one window per contiguous side of the emission range (or per manual window)
    if s.baseline_mode == "manual":
        wins = [(float(v[base & (v > a) & (v < b)].min()), float(v[base & (v > a) & (v < b)].max()))
                for a, b in s.manual_windows_kms if (base & (v > a) & (v < b)).any()]
    else:
        parts = [v[base & (v < emission[0])], v[base & (v > emission[1])]]
        wins = [(float(p.min()), float(p.max())) for p in parts if p.size]
    width = float(sum(b - a for a, b in wins))
    if base.sum() < s.baseline_order + 5:
        raise ValueError("too few line-free channels for the baseline fit: change the emission range or the windows")
    if width < s.min_baseline_kms:
        flags.append(make_flag("BASELINE_TOO_SHORT", f"only {width:.0f} km/s of baseline (minimum {s.min_baseline_kms:g} km/s)", data={"width_kms": width}))
    return BaselineChoice(base, wins, width, flags)


def band_cut_flag(v: np.ndarray, usable: np.ndarray, emission: tuple[float, float]) -> Flag | None:
    """BAND_CUTS_LINE when the recorded band does not span the expected emission range; says by how much."""
    lo, hi = usable_velocity_range(v, usable)
    short_lo, short_hi = max(0.0, lo - emission[0]), max(0.0, emission[1] - hi)
    if short_lo > 0 or short_hi > 0:
        parts = []
        if short_lo > 0:
            parts.append(f"{short_lo:.0f} km/s missing below {lo:+.0f}")
        if short_hi > 0:
            parts.append(f"{short_hi:.0f} km/s missing above {hi:+.0f}")
        return make_flag("BAND_CUTS_LINE", "emission range " + f"{emission[0]:+g}..{emission[1]:+g} km/s: " + "; ".join(parts),
                         data={"missing_below_kms": short_lo, "missing_above_kms": short_hi, "band": (lo, hi)})
    return None


def subtract_baseline(v: np.ndarray, T: np.ndarray, fit_mask: np.ndarray, order: int = 1):
    """Polynomial fit of T on fit_mask (x = v/100 for conditioning, as in the notebooks). Returns (T_line, baseline, rms)
    where rms is the standard deviation of the fit residuals on fit_mask (the noise estimate)."""
    fit = fit_mask & np.isfinite(T)
    if fit.sum() < order + 5:
        raise ValueError("too few channels for the baseline fit")
    coef = np.polyfit(v[fit] / 100.0, T[fit], order)
    base = np.polyval(coef, v / 100.0)
    rms = float(np.std(T[fit] - base[fit]))
    return T - base, base, rms


def smooth(T: np.ndarray, ok: np.ndarray, n: int) -> np.ndarray:
    """Boxcar of n channels averaging only usable channels, so a masked gap never leaks into its neighbours.
    Channels that are not usable are returned as NaN."""
    if n <= 1:
        return np.where(ok, T, np.nan)
    k = np.ones(n)
    num = np.convolve(np.where(ok, T, 0.0), k, mode="same")
    den = np.convolve(ok.astype(float), k, mode="same")
    out = np.full(T.shape, np.nan)
    good = ok & (den > 0)
    out[good] = num[good] / den[good]
    return out


def line_summary(v: np.ndarray, T: np.ndarray, ok: np.ndarray, v_range: tuple[float, float] | None = None) -> dict:
    """Peak, integrated intensity and optically thin column density over v_range (default: all usable channels).
    N_H = 1.823e18 x integral(T dv) cm^-2 assumes optically thin gas (Dickey & Lockman 1990); it is a lower limit otherwise.
    Masked channels are not interpolated: the integral covers usable channels only."""
    m = ok & np.isfinite(T)
    if v_range is not None:
        m &= (v >= v_range[0]) & (v <= v_range[1])
    if not m.any():
        raise ValueError("no usable channels in range")
    dv = float(np.median(np.abs(np.diff(v))))
    i = int(np.argmax(np.where(m, T, -np.inf)))
    integral = float(np.sum(T[m]) * dv)
    return dict(peak_k=float(T[i]), v_peak_kms=float(v[i]), integral_k_kms=integral, n_h_cm2=N_H_PER_K_KMS * integral,
                channels=int(m.sum()), assumption="optically thin (N_H = 1.823e18 x integral T dv)")
