"""Step graph skeleton (spec 07 section 1).

Only the graph, the result container and stale propagation exist in M0. The steps themselves
(spectra, calibration, ...) are added by their own milestones.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from h1explorer.core.models import Flag, Provenance

Status = Literal["ok", "warning", "error", "stale"]

# scan -> pointing -> spectra -> diagnostic -> calibration -> line -> rotation -> export
STEP_ORDER = ("scan", "pointing", "spectra", "diagnostic", "calibration", "line", "rotation", "export")
DEPENDS_ON: dict[str, tuple[str, ...]] = {
    "scan": (),
    "pointing": ("scan",),
    "spectra": ("pointing",),
    "diagnostic": ("spectra",),
    "calibration": ("diagnostic",),
    "line": ("calibration",),
    "rotation": ("line",),
    "export": ("rotation",),
}
# Cheap steps that may auto-run; spectra never auto-run (slow).
AUTO_RUN = frozenset({"pointing", "calibration", "line", "rotation"})


@dataclass
class StepResult:
    data: Any
    flags: list[Flag] = field(default_factory=list)
    provenance: Provenance | None = None
    status: Status = "ok"


def downstream(step: str) -> list[str]:
    """All steps that depend on `step`, directly or not, in pipeline order."""
    if step not in DEPENDS_ON:
        raise KeyError(step)
    out: set[str] = set()
    frontier = {step}
    while frontier:
        nxt = {s for s, deps in DEPENDS_ON.items() if frontier & set(deps)}
        nxt -= out
        out |= nxt
        frontier = nxt
    return [s for s in STEP_ORDER if s in out]


def mark_stale(statuses: dict[str, Status], changed: str) -> dict[str, Status]:
    """Changing a setting marks that step and everything downstream stale (spec 07 section 1)."""
    new = dict(statuses)
    for s in (changed, *downstream(changed)):
        new[s] = "stale"
    return new
