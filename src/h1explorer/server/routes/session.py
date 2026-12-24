from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ValidationError

from h1explorer.core.constants import GALACTIC_CONSTANTS
from h1explorer.core.io.profile import InstrumentProfile, bundled_profiles, load_profile
from h1explorer.core.pipeline import STEP_ORDER, downstream
from h1explorer.core.calibration import CalibrationSettings
from h1explorer.core.components import ComponentSettings
from h1explorer.core.line import LineSettings
from h1explorer.core.pointing import PointingSettings
from h1explorer.core.rotation import OuterSettings, RotationSettings, TangentSettings
from h1explorer.core.spectra import SpectraSettings
from h1explorer.server.deps import ApiError, need_session, state

router = APIRouter(prefix="/session")

SETTINGS_MODELS: dict[str, type[BaseModel]] = {
    "pointing": PointingSettings, "spectra": SpectraSettings, "calibration": CalibrationSettings,
    "line": LineSettings, "components": ComponentSettings,
    "rotation": RotationSettings, "tangent": TangentSettings, "outer": OuterSettings}
# Settings groups that belong to a step of another name.
SETTINGS_STEP = {"components": "line", "tangent": "rotation", "outer": "rotation"}


class NewSession(BaseModel):
    data_dir: str
    name: str | None = None
    workspace_dir: str | None = None
    profile: str = "horn_rsp1b_patiala"
    prefix: str | None = None
    constants: str = "clemens85"


class OpenSession(BaseModel):
    path: str


def _view(st) -> dict[str, Any]:
    s = st.store.session
    schemas = {k: m.model_json_schema() for k, m in SETTINGS_MODELS.items()}
    from h1explorer.server import processing as P
    effective = {"spectra": P.spectra_settings(st).model_dump(mode="json"), "calibration": P.calibration_settings(st).model_dump(mode="json"),
                 "line": P.line_settings(st).model_dump(mode="json"), **P.rotation_settings_all(st)}
    return {"session": s.model_dump(mode="json"), "settings_schemas": schemas, "settings_effective": effective,
            "stale": sorted(st.stale), "constants": {k: list(v) for k, v in GALACTIC_CONSTANTS.items()},
            "missing_files": st.store.missing_files()}


@router.post("/new")
def new(body: NewSession, request: Request):
    st = state(request)
    ps = bundled_profiles()
    if body.profile not in ps:
        raise ApiError(404, "PROFILE_NOT_FOUND", f"no profile {body.profile!r}")
    try:
        skipped = st.store.new(body.data_dir, name=body.name, workspace_dir=body.workspace_dir,
                               profile=load_profile(ps[body.profile]), prefix=body.prefix, constants=body.constants)
    except FileNotFoundError as e:
        raise ApiError(404, "FOLDER_NOT_FOUND", str(e))
    except ValueError as e:
        raise ApiError(422, "BAD_REQUEST", str(e))
    st.clear_results()
    st.stale = set()
    out = _view(st)
    out["skipped"] = [{"path": str(p), "reason": r} for p, r in skipped]
    return out


@router.post("/open")
def open_(body: OpenSession, request: Request):
    st = state(request)
    try:
        st.store.open(body.path)
    except FileNotFoundError:
        raise ApiError(404, "SESSION_NOT_FOUND", f"no such file: {body.path}")
    except ValueError as e:
        raise ApiError(422, "BAD_SESSION", str(e))
    st.clear_results()
    st.stale = set(STEP_ORDER[1:])
    return _view(st)


class Relink(BaseModel):
    data_dir: str


@router.post("/relink")
def relink(body: Relink, request: Request):
    """The recordings moved: find them by name, start time and length in another folder."""
    st = need_session(request)
    try:
        still = st.store.relink(body.data_dir)
    except FileNotFoundError as e:
        raise ApiError(404, "FOLDER_NOT_FOUND", str(e))
    return {**_view(st), "still_missing": still}


@router.get("/recent")
def recent(request: Request):
    """Sessions saved in the workspace folder, newest first. Unreadable files are left out."""
    root = state(request).store.root
    out = []
    for p in root.glob("*/session.json") if root.is_dir() else []:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            out.append({"path": str(p), "name": (d["settings"].get("session") or {}).get("name") or p.parent.name,
                        "data_dir": d["data_dir"], "n_files": len(d["files"]), "modified": p.stat().st_mtime})
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return sorted(out, key=lambda r: -r["modified"])[:12]


@router.get("")
def get(request: Request):
    return _view(need_session(request))


@router.patch("/settings/{step}")
def patch_settings(step: str, values: dict[str, Any], request: Request):
    st = need_session(request)
    model = SETTINGS_MODELS.get(step)
    if model is None:
        raise ApiError(404, "UNKNOWN_STEP", f"no settings for step {step!r}", step=step)
    current = st.store.session.settings.get(step, {})
    try:
        merged = model.model_validate({**current, **values})
    except ValidationError as e:
        raise ApiError(422, "INVALID_SETTINGS", "invalid settings", detail=e.json(), step=step)
    st.store.update_settings(step, merged.model_dump())
    owner = SETTINGS_STEP.get(step, step)
    st.stale |= {owner, *downstream(owner)}
    return {"settings": merged.model_dump(), "stale": sorted(st.stale)}


@router.post("/undo")
def undo(request: Request):
    st = need_session(request)
    ok = st.store.undo()
    st.clear_results()
    return {"done": ok, **_view(st)}


@router.post("/redo")
def redo(request: Request):
    st = need_session(request)
    ok = st.store.redo()
    st.clear_results()
    return {"done": ok, **_view(st)}
