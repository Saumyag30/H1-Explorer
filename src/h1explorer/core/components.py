"""Gaussian decomposition of an H I spectrum (spec 05 section 4). Port of `decompose` and `flag_component`
from observation3/outer_rotation_v2.ipynb cell 14. Reference: Haud 2000, A&A 364, 83."""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel, Field
from scipy.optimize import curve_fit

from h1explorer.core.flags import make_flag
from h1explorer.core.models import Flag

SIG_BOUND_FRAC = 0.97       # sigma above this fraction of the upper bound counts as "at bound"
MIN_COVERAGE = 0.90         # usable fraction of the channels within +/-2 sigma


class ComponentSettings(BaseModel):
    fit_vrange_kms: tuple[float, float] = Field((-160.0, 40.0), title="Fit range (km/s)", description="v_LSR range searched for components (default for l 90-180).")
    max_components: int = Field(5, ge=1, le=10, title="Most components", description="Largest number of Gaussians tried.")
    min_peak_sigma: float = Field(5.0, gt=0, title="Detection threshold (σ)", description="A new component needs a residual peak above this many rms.")
    sigma_bounds_kms: tuple[float, float] = Field((4.0, 40.0), title="Allowed widths σ (km/s)", description="Allowed Gaussian sigma, km/s (the 20 deg beam blends gas, so very narrow components are not expected).")
    decimate: int = Field(4, ge=1, title="Channel step", description="Use every n-th channel; neighbouring smoothed channels are not independent. Set to the smoothing width.")


def gsum(x, *p):
    y = np.zeros_like(x, dtype=np.float64)
    for i in range(0, len(p), 3):
        y = y + p[i] * np.exp(-0.5 * ((x - p[i + 1]) / p[i + 2]) ** 2)
    return y


def decompose(v: np.ndarray, T: np.ndarray, ok: np.ndarray, rms: float, s: ComponentSettings) -> list[dict]:
    """Greedy Gaussian fit: add the highest residual peak, refit all, keep the fit with the lowest BIC.
    Stops when the residual peak is below min_peak_sigma x rms, when the fit fails, or when a component has fewer than
    3 data points within +/-sigma or an amplitude above 1.5 x max + 3 rms (it would be unconstrained, not real).
    Returns components sorted by velocity: amp, v, v_err, sig."""
    lo_v, hi_v = s.fit_vrange_kms
    m = ok & np.isfinite(T) & (v > lo_v) & (v < hi_v)
    x, y = v[m][::max(s.decimate, 1)], T[m][::max(s.decimate, 1)]
    if x.size < 10:
        return []
    best, params, resid = None, [], y.copy()
    for n in range(1, s.max_components + 1):
        i = int(np.argmax(resid))
        if resid[i] < s.min_peak_sigma * rms:
            break
        params = list(params) + [resid[i], x[i], 8.0]
        lo = sum([[0, lo_v, s.sigma_bounds_kms[0]] for _ in range(n)], [])
        hi = sum([[np.inf, hi_v, s.sigma_bounds_kms[1]] for _ in range(n)], [])
        try:
            p, cov = curve_fit(gsum, x, y, p0=params, bounds=(lo, hi), maxfev=20000)
        except (RuntimeError, ValueError):
            break
        if any(np.sum(np.abs(x - p[j + 1]) < p[j + 2]) < 3 or p[j] > 1.5 * y.max() + 3 * rms for j in range(0, len(p), 3)):
            break
        rss = float(np.sum((y - gsum(x, *p)) ** 2))
        bic = len(x) * np.log(rss / len(x)) + 3 * n * np.log(len(x))
        if best is None or bic < best[0]:
            best = (bic, p, cov)
        params = list(p)
        resid = y - gsum(x, *p)
    if best is None:
        return []
    _, p, cov = best
    err = np.sqrt(np.clip(np.diag(cov), 0, None))
    comps = [dict(amp=float(p[j]), v=float(p[j + 1]), v_err=float(err[j + 1]), sig=float(p[j + 2])) for j in range(0, len(p), 3)]
    return sorted(comps, key=lambda c: c["v"])


def flag_component(c: dict, v: np.ndarray, ok: np.ndarray, s: ComponentSettings) -> tuple[dict, list[Flag]]:
    """SIGMA_AT_BOUND when sigma > 0.97 x upper bound; LOW_COVERAGE when less than 90 % of the channels that
    +/-2 sigma would span are usable data. The coverage is stored in c['coverage']."""
    flags: list[Flag] = []
    if c["sig"] > SIG_BOUND_FRAC * s.sigma_bounds_kms[1]:
        flags.append(make_flag("SIGMA_AT_BOUND", f"sigma = {c['sig']:.1f} km/s reached the upper bound {s.sigma_bounds_kms[1]:g}; centre {c['v']:+.1f} km/s is unreliable",
                               data={"v": c["v"], "sig": c["sig"]}))
    dv = abs(float(np.median(np.diff(v))))
    win = np.abs(v - c["v"]) < 2.0 * c["sig"]
    c["coverage"] = float(np.sum(win & ok) / (4.0 * c["sig"] / dv))
    if c["coverage"] < MIN_COVERAGE:
        flags.append(make_flag("LOW_COVERAGE", f"only {100 * c['coverage']:.0f} % of +/-2 sigma around {c['v']:+.1f} km/s is recorded",
                               data={"v": c["v"], "coverage": c["coverage"]}))
    return c, flags
