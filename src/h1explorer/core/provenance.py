"""Helpers for provenance records (spec 07 section 2)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable

from h1explorer import __version__
from h1explorer.core.models import Provenance


def make_provenance(function: Callable | str, *, settings: dict[str, Any] | None = None,
                    inputs: dict[str, Any] | None = None, formula: str | None = None,
                    references: list[str] | None = None,
                    started: datetime | None = None) -> Provenance:
    """Build a Provenance record; `function` is a callable or its dotted path."""
    name = function if isinstance(function, str) else f"{function.__module__}.{function.__qualname__}"
    return Provenance(function=name, version=__version__, settings=settings or {},
                      inputs=inputs or {}, formula=formula, references=references or [],
                      started=started, finished=datetime.now(timezone.utc))
