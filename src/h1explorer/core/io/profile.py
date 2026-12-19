"""Instrument profile (spec 01 section 4): a TOML file validated by pydantic."""

from __future__ import annotations

import tomllib
from importlib import resources
from pathlib import Path

from pydantic import BaseModel, Field


class ProfileInfo(BaseModel):
    name: str


class Site(BaseModel):
    lat_deg: float = Field(ge=-90, le=90)
    lon_deg: float = Field(ge=-180, le=360)
    height_m: float


class Antenna(BaseModel):
    kind: str
    hpbw_deg: float = Field(gt=0)
    beam_shape: str = "gaussian"
    pointing_offset_alt_deg: float = 0.0
    pointing_offset_az_deg: float = 0.0
    pointing_error_deg: float = Field(default=2.0, ge=0)


class Receiver(BaseModel):
    mode: str
    reader: str
    edge_fraction: float = Field(ge=0, lt=0.5)
    dc_mask_khz: float = Field(ge=0)
    spurs_khz: list[tuple[float, float]] = Field(default_factory=list)


class CalibrationDefaults(BaseModel):
    t_hot_k: float = Field(gt=0)
    t_cold_k: float = Field(gt=0)
    hot_method: str
    cold_method: str


class Filenames(BaseModel):
    patterns: list[str]


class InstrumentProfile(BaseModel):
    profile: ProfileInfo
    site: Site
    antenna: Antenna
    receiver: Receiver
    calibration: CalibrationDefaults
    filenames: Filenames
    sources: dict[str, str] = Field(default_factory=dict)   # "table.field" -> source note


def load_profile(path: str | Path) -> InstrumentProfile:
    with open(path, "rb") as f:
        return InstrumentProfile.model_validate(tomllib.load(f))


def bundled_profiles() -> dict[str, Path]:
    """Profiles shipped inside the package, keyed by file stem."""
    root = resources.files("h1explorer") / "data" / "profiles"
    return {p.name[:-5]: Path(str(p)) for p in root.iterdir() if p.name.endswith(".toml")}


def default_profile() -> InstrumentProfile:
    return load_profile(bundled_profiles()["horn_rsp1b_patiala"])
