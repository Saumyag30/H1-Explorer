"""Tangent-point methods: terminal velocity from a threshold or an erfc edge, then R and Theta (spec 06 sections 3-5).

Ports of hi_rotation.py (`terminal_velocity_threshold`, `terminal_velocity_erfc`, `tangent_point_rotation`) and of
`walk_edge` and `erfc_edge` in observation2/rotationNew_v3.ipynb. In quadrant IV the terminal edge is at negative
velocity, so the edge functions are called with -v.
"""

from __future__ import annotations

from typing import Literal

import numpy as np
from pydantic import BaseModel, Field
from scipy.optimize import curve_fit
from scipy.special import erfc

from h1explorer.core.flags import make_flag
from h1explorer.core.models import Flag
from h1explorer.core.rotation.base import MethodResult, PointingSpectrum, RotationConstants, reference_differences

DISAGREE_KMS = 10.0        # spec 06 section 4
NEAR_L90_DEG = 80.0        # spec 06 section 5
MAX_ABS_B_DEG = 10.0       # run_analysis.py
SIGMA_BOUNDS_KMS = (1.0, 40.0)
MIN_FIT_CHANNELS = 10


class TangentSettings(BaseModel):
    edge_search: Literal["from_high_velocity", "from_peak"] = Field("from_high_velocity", title="Edge search", description="from_high_velocity: scan inward from the highest velocity (hi_rotation.py, the rule of Clemens 1985). from_peak: walk outward from the strongest peak (rotationNew_v3 notebook).")
    threshold_sigma: float = Field(5.0, gt=0, title="Threshold (σ)", description="Level of the threshold edge, in units of the baseline rms. The v3 notebook used 3.")
    min_run: int = Field(3, ge=1, title="Channels in a row", description="from_high_velocity: channels above the level that start the line. from_peak: channels below it that end the line (v3 notebook: 5).")
    search_range_kms: tuple[float, float] = Field((-20.0, 250.0), title="Search range (km/s)", description="v_LSR range scanned inward from high velocity; mirrored for l = 270 to 360.")
    fit_below_kms: float = Field(30.0, gt=0, title="Fit window below the edge (km/s)", description="The erfc fit starts this far below the threshold edge (v3 notebook: 40).")
    fit_above_kms: float = Field(30.0, gt=0, title="Fit window above the edge (km/s)", description="The erfc fit ends this far above the threshold edge (v3 notebook: 15).")
    dispersion_kms: float = Field(0.0, ge=0, title="Dispersion correction (km/s)", description="Subtracted from the threshold edge only. The v3 notebook used 7; 0 leaves the edge as measured.")
    v_sys_err_kms: float = Field(0.0, ge=0, title="Systematic velocity error (km/s)", description="Added in quadrature to the fit error. The v3 notebook used 3.")
    pointing_error_deg: float | None = Field(None, ge=0, title="Pointing error (deg)", description="1-sigma error of l used in the error bars. Empty = value of the instrument profile.")
    edge_width_warn_kms: float = Field(12.0, gt=0, title="Wide-edge warning (km/s)", description="A fitted edge width above this is reported as beam smearing: the edge may read low (v3 notebook value).")


# What rotationNew_v3.ipynb used, offered as one click in the app. The baseline of that notebook is a line-step setting.
NOTEBOOK_V3 = dict(edge_search="from_peak", threshold_sigma=3.0, min_run=5, fit_below_kms=40.0, fit_above_kms=15.0,
                   dispersion_kms=7.0, v_sys_err_kms=3.0)


def terminal_velocity_threshold(v, t, valid, level: float, min_run: int = 3, v_range=(-20.0, 250.0)) -> float:
    """Highest velocity at which the spectrum is still above `level`: scan from high velocity down for the first run of
    `min_run` channels above it, then interpolate the crossing linearly. NaN if there is none."""
    order = np.argsort(v)
    v, t, valid = v[order], t[order], valid[order]
    idx = np.where(valid & (v >= v_range[0]) & (v <= v_range[1]))[0]
    above = t[idx] > level
    for k in range(len(idx) - 1, min_run - 2, -1):
        if above[k - min_run + 1: k + 1].all():
            i = idx[k]
            if i + 1 < len(v) and t[i + 1] < level:
                return float(v[i] + (t[i] - level) / (t[i] - t[i + 1]) * (v[i + 1] - v[i]))
            return float(v[i])
    return float("nan")


def walk_edge(v, t, valid, level: float, min_run: int = 5) -> float:
    """From the strongest peak walk to higher velocity until `min_run` usable channels in a row are not above `level`;
    returns the last channel above it. Masked channels are stepped over, not counted. NaN if the peak is below it."""
    order = np.argsort(v)
    v, t, valid = v[order], t[order], valid[order]
    idx = np.where(valid)[0]
    if not len(idx):
        return float("nan")
    k = int(np.argmax(t[idx]))
    if t[idx[k]] < level:
        return float("nan")
    last, run = idx[k], 0
    for i in idx[k + 1:]:
        if t[i] > level:
            last, run = i, 0
        else:
            run += 1
            if run >= min_run:
                break
    return float(v[last])


def erfc_model(v, amp, v0, sig, c):
    return 0.5 * amp * erfc((v - v0) / (np.sqrt(2) * sig)) + c


def terminal_velocity_erfc(v, t, valid, v_guess: float, below: float = 30.0, above: float = 30.0) -> dict | None:
    """Fit T(v) = A/2 erfc((v - v0)/(sqrt(2) s)) + c around `v_guess` (McClure-Griffiths & Dickey 2016).

    Returns v0, its 1-sigma error, s, A and c, or None if the fit fails or v0 ends at the edge of its window
    (then no edge was found; the v3 notebook rejects those too)."""
    lo, hi = v_guess - below, v_guess + above
    sel = valid & (v > lo) & (v < hi) & np.isfinite(t)
    vv, tt = v[sel], t[sel]
    if len(vv) < MIN_FIT_CHANNELS:
        return None
    a0 = max(np.percentile(tt, 90) - np.percentile(tt, 10), 1e-3)
    try:
        p, cov = curve_fit(erfc_model, vv, tt, p0=[a0, v_guess - 5.0, 8.0, 0.0],
                           bounds=([0, lo, SIGMA_BOUNDS_KMS[0], -np.inf], [np.inf, hi, SIGMA_BOUNDS_KMS[1], np.inf]))
    except (RuntimeError, ValueError):
        return None
    if min(p[1] - lo, hi - p[1]) < 0.5 or not np.isfinite(cov[1, 1]):
        return None
    return dict(v0=float(p[1]), v0_err=float(np.sqrt(cov[1, 1])), sigma=float(p[2]), amp=float(p[0]), c=float(p[3]))


def tangent_point_rotation(l_deg, v_t, r0_kpc: float, v0_kms: float, lsr_peculiar_kms: float = 0.0, v_t_err=0.0, l_err_deg=0.0):
    """(l, V_t) -> (R, Theta, sigma_R, sigma_Theta).

    Quadrant I: R = R0 sin l, Theta = V_t + (V0 + dV) sin l. Quadrant IV: R = R0 |sin l|, Theta = -V_t + (V0 + dV) |sin l|.
    sigma_R = R0 |cos l| sigma_l; sigma_Theta^2 = sigma_Vt^2 + (V0 cos l sigma_l)^2."""
    l = np.radians(np.asarray(l_deg, dtype=float))
    s, sl = np.sin(l), np.radians(l_err_deg)
    theta = np.where(s >= 0, 1.0, -1.0) * np.asarray(v_t) + (v0_kms + lsr_peculiar_kms) * np.abs(s)
    return (r0_kpc * np.abs(s), theta, r0_kpc * np.abs(np.cos(l)) * sl,
            np.sqrt(np.asarray(v_t_err) ** 2 + (v0_kms * np.cos(l) * sl) ** 2))


def in_tangent_range(l_deg: float, b_deg: float) -> bool:
    l = l_deg % 360.0
    return (0 < l < 90 or 270 < l < 360) and abs(b_deg) < MAX_ABS_B_DEG


def _measure(p: PointingSpectrum, s: TangentSettings, use_erfc: bool) -> tuple[dict, list[Flag]]:
    """Both edges of one pointing in v_LSR, and the flags they raise."""
    sgn = 1.0 if p.l_deg % 360.0 < 180.0 else -1.0
    x = sgn * p.v
    ok = p.usable & np.isfinite(p.T)
    level = s.threshold_sigma * p.rms_k
    if s.edge_search == "from_peak":
        edge = walk_edge(x, p.T, ok, level, s.min_run)
    else:
        edge = terminal_velocity_threshold(x, p.T, ok, level, s.min_run, s.search_range_kms)
    d = dict(level_k=level, sign=sgn, edge_threshold=None, fit=None, window=None)
    if not np.isfinite(edge):
        return d, [make_flag("EDGE_FIT_FAILED", f"no emission above {s.threshold_sigma:g} x rms = {level:.2f} K in the search range", target=p.file_id)]
    d["edge_threshold"] = sgn * edge
    if not use_erfc:
        return d, []
    flags: list[Flag] = []
    lo, hi = edge - s.fit_below_kms, edge + s.fit_above_kms
    d["window"] = sorted((sgn * lo, sgn * hi))
    dc = sgn * p.v_dc
    if dc + p.dc_half_kms > lo and dc - p.dc_half_kms < hi:
        flags.append(make_flag("DC_IN_FIT_WINDOW", f"the DC region at v_LSR = {p.v_dc:+.0f} km/s overlaps the fit window {d['window'][0]:.0f}..{d['window'][1]:.0f} km/s", target=p.file_id))
    fit = terminal_velocity_erfc(x, p.T, ok & (np.abs(x - dc) > p.dc_half_kms), edge, s.fit_below_kms, s.fit_above_kms)
    if fit is None:
        flags.append(make_flag("EDGE_FIT_FAILED", "the erfc fit found no edge inside its window", target=p.file_id))
        return d, flags
    d["fit"] = {**fit, "v0": sgn * fit["v0"]}
    if fit["sigma"] > 0.99 * SIGMA_BOUNDS_KMS[1] or fit["sigma"] < 1.01 * SIGMA_BOUNDS_KMS[0]:
        f = make_flag("SIGMA_AT_BOUND", f"the edge width {fit['sigma']:.1f} km/s is at its limit, so the edge velocity is unreliable", target=p.file_id)
        flags.append(f.model_copy(update={"step": "rotation"}))
    if abs(fit["v0"] - edge) > DISAGREE_KMS:
        flags.append(make_flag("THRESHOLD_ERFC_DISAGREE", f"threshold edge {sgn * edge:+.1f} and erfc edge {sgn * fit['v0']:+.1f} km/s differ by {abs(fit['v0'] - edge):.1f} km/s", target=p.file_id))
    if fit["sigma"] > s.edge_width_warn_kms:
        flags.append(make_flag("BEAM_SMEARING", f"wide edge (σ = {fit['sigma']:.0f} km/s): blended by the beam or a wing of the main line, so the edge may read low", target=p.file_id))
    return d, flags


def _run(method: str, pointings: list[PointingSpectrum], constants: RotationConstants, s: TangentSettings) -> MethodResult:
    use_erfc = method == "tangent_erfc"
    points, details, all_flags = [], {}, []
    l_err = s.pointing_error_deg or 0.0
    for p in pointings:
        if not in_tangent_range(p.l_deg, p.b_deg):
            f = make_flag("OUTSIDE_TANGENT_RANGE", f"l = {p.l_deg:.1f}, b = {p.b_deg:.1f} deg: needs 0 < l < 90 or 270 < l < 360, and |b| < {MAX_ABS_B_DEG:g} deg", target=p.file_id)
            details[p.file_id] = dict(skipped=f.message)
            all_flags.append(f)
            continue
        d, flags = _measure(p, s, use_erfc)
        details[p.file_id] = d
        l = p.l_deg % 360.0
        if NEAR_L90_DEG < l < 360.0 - NEAR_L90_DEG:
            flags.append(make_flag("NEAR_L90", f"l = {l:.1f} deg: R is close to R0, so the point tests little more than V0", target=p.file_id))
        all_flags += flags
        fit = d["fit"]
        if use_erfc:
            if fit is None:
                continue
            v, fit_err, width = fit["v0"], fit["v0_err"], fit["sigma"]
        else:
            if d["edge_threshold"] is None:
                continue
            v, fit_err, width = d["edge_threshold"] - d["sign"] * s.dispersion_kms, 0.0, None
        v_err = float(np.hypot(fit_err, s.v_sys_err_kms))
        r, th, r_e, th_e = (float(a) for a in tangent_point_rotation(p.l_deg, v, constants.r0_kpc, constants.v0_kms, constants.lsr_peculiar_kms, v_err, l_err))
        points.append(dict(
            file_id=p.file_id, l_deg=p.l_deg, b_deg=p.b_deg, method=method, tracer=None, component=None, objects=[],
            v_kms=float(v), v_err_kms=v_err, sigma_kms=width, r_kpc=r, r_lo=r_e, r_hi=r_e, theta_kms=th, theta_lo=th_e, theta_hi=th_e,
            theta_cat_kms=None, theta_cat_lo=None, theta_cat_hi=None, diff=reference_differences(r, th), flags=[f.code for f in flags],
            flagged=any(f.level != "info" for f in flags), constants=constants.key))
    return MethodResult(method, constants, points, details, all_flags, s.model_dump())


def run_threshold(pointings, constants, settings) -> MethodResult:
    return _run("tangent_threshold", pointings, constants, settings)


def run_erfc(pointings, constants, settings) -> MethodResult:
    return _run("tangent_erfc", pointings, constants, settings)
