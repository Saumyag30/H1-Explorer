"""Hot/cold calibration (spec 03). Port of cell 6 of observation3/outer_rotation_v2.ipynb, with interpolate_over and
the optional DC fill from rotationNew_v3.ipynb.

    G(f)    = (P_hot - P_cold) / (T_hot - T_cold)
    T_rx(f) = P_cold / G - T_cold          (receiver + spillover; not T_sys)
    T(f)    = P_on / G - T_rx

The masked DC and spur channels must stay out of the gain smoothing: its window is about 70 kHz (15 km/s) wide, so a
DC spike would leak well past the DC mask, into the baseline window. With the spectra setting dc_mode = "interpolate"
the DC channels are not masked; they are then smoothed through and filled in the calibrated sky spectrum, as v3 did.
The local H I of the cold field is interpolated on the ratio cold / smoothed hot.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import numpy as np
from pydantic import BaseModel, Field
from scipy.signal import savgol_filter

from h1explorer.core.constants import C_KMS, F0_HZ
from h1explorer.core.flags import make_flag
from h1explorer.core.models import Flag

TRX_RANGE_K = (30.0, 500.0)      # TRX_OUTLIER outside this median T_rx (spec 03 section 3)


class CalibrationSettings(BaseModel):
    t_hot_k: float = Field(270.0, gt=0, title="Hot load (K)", description="Brightness temperature of the hot load (ground), K. An estimate unless measured: 0.9 x 295 K + 0.1 x 10 K.")
    t_cold_k: float = Field(15.0, gt=0, title="Cold sky (K)", description="Temperature seen on the cold field, K: CMB 2.7 + continuum about 1 + atmosphere about 2.6 + spillover 5-10. An estimate unless measured.")
    load_temps_measured: bool = Field(False, title="Temperatures were measured", description="Tick when t_hot_k and t_cold_k are measured values; removes the 'assumed' notice.")
    hot_file: str | None = Field(None, title="Hot recording", description="File id of the hot load. Empty = nearest in time to the middle of the sky files.")
    cold_file: str | None = Field(None, title="Cold recording", description="File id of the cold field. Empty = nearest in time to the middle of the sky files.")
    gain_smoothing_khz: float = Field(70.0, gt=0, title="Gain smoothing (kHz)", description="Savitzky-Golay window applied to the hot and cold spectra before forming the gain, kHz (rounded to an odd number of channels).")
    gain_smoothing_order: int = Field(3, ge=1, le=5, title="Gain smoothing order", description="Savitzky-Golay polynomial order.")
    remove_cold_hi: bool = Field(True, title="Remove H I from cold sky", description="Interpolate the cold field's own local H I out of the cold reference.")
    cold_hi_mask_kms: float = Field(40.0, gt=0, title="Cold sky H I range (km/s)", description="|v_LSR| range of the cold field treated as local H I, km/s.")
    cold_hi_interp_order: int = Field(3, ge=0, le=5, title="Cold sky fill order", description="Polynomial order across that gap, applied to cold / smoothed hot.")
    cold_hi_pad_kms: float = Field(60.0, gt=0, title="Cold sky fill margin (km/s)", description="Channels this far on each side of that gap set the polynomial (Observation3 v2 notebook: 60; Observation2 v3 notebook: 80).")
    dc_fill: Literal["linear", "none"] = Field("linear", title="DC fill", description="Only used when the spectra setting DC handling is interpolate. linear: fill the DC region of each calibrated sky spectrum with a straight line from its neighbours. none: leave it.")


def smooth_channels(freqs: np.ndarray, width_hz: float) -> int:
    """Odd number of channels spanning about `width_hz`."""
    return int(round(width_hz / float(np.median(np.diff(freqs))))) | 1


def smooth_spectrum(freqs: np.ndarray, power: np.ndarray, valid: np.ndarray, width_hz: float, order: int) -> np.ndarray:
    """Savitzky-Golay smoothing on the valid channels (the receiver bandpass changes over tens of kHz, so
    smoothing over about 70 kHz removes channel noise without touching its shape). Invalid channels are returned unchanged."""
    out = power.astype(np.float64).copy()
    n = min(smooth_channels(freqs, width_hz), (int(valid.sum()) // 2) * 2 - 1)
    if n <= order:
        raise ValueError("too few valid channels to smooth")
    out[valid] = savgol_filter(power[valid], n, order)
    return out


def interpolate_over(x: np.ndarray, y: np.ndarray, bad: np.ndarray, order: int = 3, pad: float | None = None) -> np.ndarray:
    """Replace y[bad] by a polynomial fitted to the good points within `pad` of the gap (x rescaled to [-1, 1] over
    the fitted span, so the fit is well conditioned when x is in Hz). pad defaults to the width of the gap."""
    y = y.astype(np.float64).copy()
    if not bad.any():
        return y
    lo, hi = x[bad].min(), x[bad].max()
    pad = (hi - lo) if pad is None else pad
    nb = (~bad) & np.isfinite(y) & (x >= lo - pad) & (x <= hi + pad)
    if nb.sum() <= order:
        raise ValueError("too few good channels around the gap to interpolate")
    mid, half = 0.5 * (lo + hi), 0.5 * (hi - lo) + pad
    coef = np.polyfit((x[nb] - mid) / half, y[nb], order)
    y[bad] = np.polyval(coef, (x[bad] - mid) / half)
    return y


@dataclass
class Calibration:
    freqs: np.ndarray
    valid: np.ndarray            # channels the calibration is defined on
    gain: np.ndarray             # power per kelvin; NaN where invalid or not positive
    t_rx: np.ndarray             # K
    hot_smooth: np.ndarray
    cold_raw: np.ndarray         # cold spectrum as measured
    cold_ref: np.ndarray         # cold with its local H I removed (equals cold_raw if removal is off)
    cold_smooth: np.ndarray
    cold_hi_mask: np.ndarray     # channels interpolated across
    t_hot: float
    t_cold: float
    y_factor: float              # median P_hot / P_cold
    flags: list[Flag] = field(default_factory=list)

    @property
    def t_rx_median(self) -> float:
        return float(np.nanmedian(self.t_rx))


def calibrate_loads(freqs: np.ndarray, p_hot: np.ndarray, p_cold: np.ndarray, valid: np.ndarray,
                    cold_vlsr: np.ndarray, s: CalibrationSettings,
                    profile_temps: tuple[float, float] | None = (270.0, 15.0)) -> Calibration:
    """Gain and receiver temperature from the two loads (spec 03 section 2, steps 1-4).

    valid: channels that may enter the smoothing: inside the band edges and outside the DC and spur masks.
    cold_vlsr: v_LSR of every channel for the cold file (radio velocity + that file's LSR correction).
    profile_temps: the (T_hot, T_cold) estimates in the profile, to decide LOAD_TEMPS_ASSUMED; None = never warn."""
    width_hz = s.gain_smoothing_khz * 1e3
    hot_s = smooth_spectrum(freqs, p_hot, valid, width_hz, s.gain_smoothing_order)
    cold_ref = p_cold.astype(np.float64).copy()
    hi_bad = np.zeros_like(valid)
    if s.remove_cold_hi:
        # divide out the bandpass (smoothed hot), interpolate the smooth ratio across the local H I, multiply back
        ratio = np.where(valid, p_cold / hot_s, np.nan)
        hi_bad = valid & (np.abs(cold_vlsr) < s.cold_hi_mask_kms)
        sel = valid & np.isfinite(ratio)
        ratio_f = ratio.copy()
        ratio_f[sel] = interpolate_over(freqs[sel], ratio[sel], hi_bad[sel], order=s.cold_hi_interp_order,
                                        pad=s.cold_hi_pad_kms / C_KMS * F0_HZ)
        cold_ref = np.where(valid, ratio_f * hot_s, cold_ref)
    cold_s = smooth_spectrum(freqs, cold_ref, valid, width_hz, s.gain_smoothing_order)

    raw_gain = (hot_s - cold_s) / (s.t_hot_k - s.t_cold_k)
    gain = np.where(valid & (raw_gain > 0), raw_gain, np.nan)
    t_rx = cold_s / gain - s.t_cold_k
    y = float(np.nanmedian(np.where(valid, p_hot / p_cold, np.nan)))

    flags: list[Flag] = []
    n_bad = int((valid & ~(raw_gain > 0)).sum())
    if n_bad:
        flags.append(make_flag("GAIN_NONPOSITIVE", f"{n_bad} channels have P_hot <= P_cold and were made unusable", data={"channels": n_bad}))
    med = float(np.nanmedian(t_rx))
    if not (TRX_RANGE_K[0] <= med <= TRX_RANGE_K[1]):
        flags.append(make_flag("TRX_OUTLIER", f"median T_rx = {med:.0f} K is outside {TRX_RANGE_K[0]:g}-{TRX_RANGE_K[1]:g} K", data={"t_rx_median": med}))
    if not s.load_temps_measured and profile_temps is not None and (s.t_hot_k, s.t_cold_k) == tuple(profile_temps):
        flags.append(make_flag("LOAD_TEMPS_ASSUMED", f"T_hot = {s.t_hot_k:g} K and T_cold = {s.t_cold_k:g} K are estimates, not measurements"))
    return Calibration(freqs, valid, gain, t_rx, hot_s, p_cold.astype(np.float64), cold_ref, cold_s, hi_bad,
                       s.t_hot_k, s.t_cold_k, y, flags)


def calibrate_sky(p_on: np.ndarray, cal: Calibration, s: CalibrationSettings, center_freq: float,
                  dc_mask_khz: float) -> np.ndarray:
    """T(f) = P_on / G - T_rx in kelvin, NaN outside the calibrated band. With dc_fill = linear, the DC region
    (|f - centre| <= dc_mask_khz) is replaced by a straight line fitted to channels within one DC width of it."""
    t = p_on / cal.gain - cal.t_rx
    if s.dc_fill == "linear" and dc_mask_khz > 0:
        fin = np.isfinite(t)
        dc_bad = np.abs(cal.freqs - center_freq) <= dc_mask_khz * 1e3
        t[fin] = interpolate_over(cal.freqs[fin], t[fin], dc_bad[fin], order=1, pad=dc_mask_khz * 1e3)
    return t


def radio_velocity_kms(freqs_hz: np.ndarray) -> np.ndarray:
    """Radio-convention topocentric velocity, positive = receding."""
    return C_KMS * (F0_HZ - freqs_hz) / F0_HZ


def sensitivity(p_hot, p_cold, valid, cold_vlsr, p_on, s: CalibrationSettings, freqs, center_freq, dc_mask_khz,
                fraction: float = 0.10) -> list[dict]:
    """How the calibrated spectrum changes when T_hot and T_cold move by +/- `fraction` (spec 03 section 4).
    Returns one row per variant with the peak T of the spectrum and its change from the baseline settings.
    (Edge velocities are added once the rotation step exists.)"""
    def peak(ss: CalibrationSettings) -> float:
        c = calibrate_loads(freqs, p_hot, p_cold, valid, cold_vlsr, ss, profile_temps=None)
        t = calibrate_sky(p_on, c, ss, center_freq, dc_mask_khz)
        return float(np.nanmax(t))

    base = peak(s)
    rows = [dict(label="as set", t_hot_k=s.t_hot_k, t_cold_k=s.t_cold_k, peak_k=base, d_peak_k=0.0)]
    for label, kw in (("T_hot +10 %", dict(t_hot_k=s.t_hot_k * (1 + fraction))), ("T_hot -10 %", dict(t_hot_k=s.t_hot_k * (1 - fraction))),
                      ("T_cold +10 %", dict(t_cold_k=s.t_cold_k * (1 + fraction))), ("T_cold -10 %", dict(t_cold_k=s.t_cold_k * (1 - fraction)))):
        ss = s.model_copy(update=kw)
        pk = peak(ss)
        rows.append(dict(label=label, t_hot_k=ss.t_hot_k, t_cold_k=ss.t_cold_k, peak_k=pk, d_peak_k=pk - base))
    return rows
