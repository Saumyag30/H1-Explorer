"""Published rotation curves drawn next to the results (spec 06 section 7).

A curve is only comparable with points computed with the same R0 and V0, so every curve names the constants set it
belongs to.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np

# Clemens (1985) Table 3: A (R < 0.09 R0), B (0.09-0.45 R0), C (0.45-1.6 R0), D (> 1.6 R0). Ported from hi_rotation.py.
_CLEMENS = {
    "clemens85": dict(R0=8.5, A=[0.0, 3069.81, -15809.8, 43980.1, -68287.3, 54904.0, -17731.0],
                      B=[325.0912, -248.1467, 231.87099, -110.73531, 25.073006, -2.110625],
                      C=[-2342.6564, 2507.60391, -1024.068760, 224.562732, -28.4080026, 2.0697271, -0.08050808, 0.00129348],
                      D=234.88),
    "clemens85_10": dict(R0=10.0, A=[0.0, 2618.86, -11486.7, 27263.8, -36117.9, 24768.0, -6819.0],
                         B=[319.8354, -194.3591, 155.30181, -63.00332, 12.142556, -0.869573],
                         C=[-1931.3363, 1768.47176, -606.461977, 112.102138, -11.9698505, 0.7367828, -0.02423453, 0.00032952],
                         D=264.76),
}


def clemens1985(r_kpc, which: str = "clemens85") -> np.ndarray:
    """Clemens (1985) Theta(R), km/s, R in kpc."""
    c = _CLEMENS[which]
    r = np.asarray(r_kpc, dtype=float)
    x = r / c["R0"]

    def poly(coef):
        return sum(a * r ** i for i, a in enumerate(coef))

    return np.where(x < 0.09, poly(c["A"]), np.where(x < 0.45, poly(c["B"]), np.where(x < 1.6, poly(c["C"]), c["D"])))


def eilers2019(r_kpc) -> np.ndarray:
    """Eilers et al. (2019) linear fit, km/s; their data cover 5 to 25 kpc."""
    return 229.0 - 1.7 * (np.asarray(r_kpc, dtype=float) - 8.122)


def reid2019(r_kpc, a2: float = 0.96, a3: float = 1.62, r0_kpc: float = 8.15) -> np.ndarray:
    """Two-parameter universal rotation curve (Persic, Salucci & Stel 1996) with the fit A5 values of Reid et al. (2019).

    Form of the subroutine in their Appendix B: lambda = (a3/1.5)^5 = L/L*, R_opt = a2 R0. The tests check it against
    values printed in their Table 4."""
    lam = (a3 / 1.5) ** 5
    log_lam = np.log10(lam)
    rho2 = (np.asarray(r_kpc, dtype=float) / (a2 * r0_kpc)) ** 2
    norm = 200.0 * lam ** 0.41 / np.sqrt(0.80 + 0.49 * log_lam + 0.75 * np.exp(-0.4 * lam) / (0.47 + 2.25 * lam ** 0.4))
    disk = (0.72 + 0.44 * log_lam) * 1.97 * rho2 ** 0.61 / (rho2 + 0.61) ** 1.43
    halo = 1.6 * np.exp(-0.4 * lam) * rho2 / (rho2 + 2.25 * lam ** 0.4)
    return norm * np.sqrt(disk + halo)


@dataclass(frozen=True)
class ReferenceCurve:
    key: str
    label: str
    constants: str                      # key in GALACTIC_CONSTANTS the curve belongs to
    valid_r_kpc: tuple[float, float]    # solid inside, dashed outside
    citation: str
    theta: Callable[[np.ndarray], np.ndarray]


REFERENCES: dict[str, ReferenceCurve] = {c.key: c for c in (
    ReferenceCurve("clemens85", "Clemens 1985", "clemens85", (0.0, 13.6),
                   "Clemens 1985, ApJ 295, 422, Table 3 (constant 234.88 km/s beyond 1.6 R0)", clemens1985),
    ReferenceCurve("clemens85_10", "Clemens 1985 (10 kpc)", "clemens85_10", (0.0, 16.0),
                   "Clemens 1985, ApJ 295, 422, Table 3 (constant 264.76 km/s beyond 1.6 R0)", lambda r: clemens1985(r, "clemens85_10")),
    ReferenceCurve("eilers19", "Eilers et al. 2019", "eilers19", (5.0, 25.0), "Eilers et al. 2019, ApJ 871, 120", eilers2019),
    ReferenceCurve("reid19", "Reid et al. 2019", "reid19", (0.25, 20.0),
                   "Reid et al. 2019, ApJ 885, 131, fit A5 (universal curve, Appendix B; range of their Table 4)", reid2019),
)}
