"""Data contracts shared by the rotation methods (spec 06 section 2)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Literal

import numpy as np
from pydantic import BaseModel, Field

from h1explorer.core.constants import GALACTIC_CONSTANTS
from h1explorer.core.models import Flag
from h1explorer.core.rotation.references import REFERENCES


@dataclass
class PointingSpectrum:
    """One pointing as the line step leaves it. `T` is the smoothed line spectrum in K; masks are True where usable."""
    file_id: str
    l_deg: float
    b_deg: float
    v: np.ndarray
    T: np.ndarray
    usable: np.ndarray
    rms_k: float
    v_dc: float
    dc_half_kms: float
    components: list[dict] = field(default_factory=list)      # core.components, each with its "flags"


@dataclass(frozen=True)
class RotationConstants:
    key: str
    r0_kpc: float
    v0_kms: float
    lsr_peculiar_kms: float = 0.0       # dV of spec 06; used by the tangent-point methods


class RotationSettings(BaseModel):
    constants: Literal["clemens85", "clemens85_10", "reid19", "eilers19", "custom"] = Field("clemens85", title="R0 and V0", description="Constants used to turn velocities into R and Θ. Compare points only with a curve that uses the same constants.")
    custom_r0_kpc: float = Field(8.5, gt=0, title="Custom R0 (kpc)", description="Used when the constants are set to custom.")
    custom_v0_kms: float = Field(220.0, gt=0, title="Custom V0 (km/s)", description="Used when the constants are set to custom.")
    lsr_peculiar_kms: float = Field(0.0, title="LSR peculiar motion (km/s)", description="Tangent-point methods only. Clemens (1985) found the LSR moves 7 km/s faster than circular rotation; enter 7 to reproduce his corrected curve, 0 for an uncorrected one.")

    def resolve(self) -> RotationConstants:
        r0, v0 = (self.custom_r0_kpc, self.custom_v0_kms) if self.constants == "custom" else GALACTIC_CONSTANTS[self.constants]
        return RotationConstants(self.constants, r0, v0, self.lsr_peculiar_kms)


@dataclass
class MethodResult:
    method: str
    constants: RotationConstants
    points: list[dict[str, Any]]                    # results table, one row per point (spec 06 section 9)
    details: dict[str, dict[str, Any]]              # file id -> what the per-pointing view draws
    flags: list[Flag]
    settings: dict[str, Any]


@dataclass(frozen=True)
class RotationMethod:
    key: str
    title: str
    summary: str
    valid_l: tuple[tuple[float, float], ...]
    recommended_l: tuple[float, float] | None
    references: tuple[str, ...]                     # shown in the app
    citations: tuple[str, ...]                      # keys of core.citations, for provenance and the export
    settings_step: str                              # key of its settings in the session
    settings_model: type[BaseModel]
    run: Callable[[list[PointingSpectrum], RotationConstants, Any], MethodResult]

    def covers(self, l_deg: float) -> bool:
        return any(a < l_deg % 360.0 < b for a, b in self.valid_l)


def reference_differences(r_kpc: float, theta: float) -> dict[str, float | None]:
    """Theta minus each published curve at R; None where the curve is not defined by its data."""
    out: dict[str, float | None] = {}
    for key, c in REFERENCES.items():
        ok = np.isfinite(r_kpc) and np.isfinite(theta) and c.valid_r_kpc[0] <= r_kpc <= c.valid_r_kpc[1]
        out[key] = float(theta - c.theta(np.array(r_kpc))) if ok else None
    return out
