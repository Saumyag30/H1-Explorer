"""Monte Carlo propagation of distance and velocity errors to R and Theta (spec 06 section 6)."""

from __future__ import annotations

import numpy as np


def rotation_from_distance(l_deg, b_deg, v_lsr, d_kpc, r0_kpc: float, v0_kms: float):
    """Theta(R) of gas on a circular orbit at a known distance d.

    R^2 = R0^2 + d^2 cos^2 b - 2 R0 d cos b cos l;  Theta = (R/R0) (v_LSR/(sin l cos b) + V0).
    Ill-conditioned near l = 0 and 180 deg, where sin l -> 0."""
    l, b = np.radians(l_deg), np.radians(b_deg)
    dp = d_kpc * np.cos(b)
    r = np.sqrt(r0_kpc ** 2 + dp ** 2 - 2 * r0_kpc * dp * np.cos(l))
    return r, (r / r0_kpc) * (v_lsr / (np.sin(l) * np.cos(b)) + v0_kms)


def sample_rotation(rng: np.random.Generator, tracer: dict, v: float, v_sig: float, n: int, r0_kpc: float, v0_kms: float):
    """Samples of (R, Theta). A maser's distance is drawn from its parallax, a stellar distance from its own error;
    non-positive draws are dropped, so slightly fewer than `n` may come back."""
    if tracer["kind"] == "maser":
        plx = rng.normal(tracer["plx"], tracer["e_plx"], n)
        d = 1.0 / plx[plx > 0]
    else:
        d = rng.normal(tracer["d"], tracer["e_d"], n)
        d = d[d > 0]
    return rotation_from_distance(tracer["l"], tracer["b"], rng.normal(v, v_sig, len(d)), d, r0_kpc, v0_kms)


def spread(a: np.ndarray) -> tuple[float, float, float]:
    """(median, median - 16th percentile, 84th percentile - median)."""
    lo, mid, hi = np.percentile(a, [16, 50, 84])
    return float(mid), float(mid - lo), float(hi - mid)
