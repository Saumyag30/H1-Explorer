"""Shared data contracts (spec 00 section 6)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

Level = Literal["info", "warning", "error"]
Step = Literal["observations", "pointing", "spectra", "calibration", "line", "rotation"]
Role = Literal["sky", "hot", "cold", "excluded", "unknown"]
TimeSource = Literal["header", "filename", "user"]


class Flag(BaseModel):
    code: str
    level: Level
    message: str
    step: Step
    target: str | None = None
    data: dict[str, Any] = Field(default_factory=dict)


class Provenance(BaseModel):
    function: str
    version: str
    settings: dict[str, Any] = Field(default_factory=dict)
    inputs: dict[str, Any] = Field(default_factory=dict)
    formula: str | None = None
    references: list[str] = Field(default_factory=list)
    started: datetime | None = None
    finished: datetime | None = None


class IQHeader(BaseModel):
    sample_rate: float
    center_freq: float
    start_time: str            # ISO 8601 UTC with "Z"
    duration_s: float
    n_samples: int
    bits: int
    crc_ok: bool | None = None
    time_source: TimeSource = "header"


class FileEntry(BaseModel):
    id: str
    path: str
    reader: str
    header: IQHeader
    name_fields: dict[str, Any] = Field(default_factory=dict)
    role: Role = "unknown"
    alt_deg: float | None = None
    az_deg: float | None = None
    user_overrides: dict[str, Any] = Field(default_factory=dict)
    flags: list[Flag] = Field(default_factory=list)


class Session(BaseModel):
    schema_version: int = 1
    app_version: str
    data_dir: str
    workspace_dir: str
    profile: dict[str, Any]          # InstrumentProfile.model_dump(), see core/io/profile.py
    files: list[FileEntry] = Field(default_factory=list)
    settings: dict[str, dict[str, Any]] = Field(default_factory=dict)
    results_index: dict[str, Any] = Field(default_factory=dict)
