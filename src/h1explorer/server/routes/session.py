from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ValidationError

from h1explorer.core.constants import GALACTIC_CONSTANTS
from h1explorer.core.io.profile import InstrumentProfile, bundled_profiles, load_profile
from h1explorer.core.pipeline import STEP_ORDER, downstream
from h1explorer.core.pointing import PointingSettings
from h1explorer.server.deps import ApiError, need_session, state

router = APIRouter(prefix="/session")

SETTINGS_MODELS: dict[str, type[BaseModel]] = {"pointing": PointingSettings}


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
    return {"session": s.model_dump(mode="json"), "settings_schemas": schemas,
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
    st.pointing.clear()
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
    st.pointing.clear()
    st.stale = set(STEP_ORDER[1:])
    return _view(st)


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
    st.stale |= {step, *downstream(step)}
    return {"settings": merged.model_dump(), "stale": sorted(st.stale)}


@router.post("/undo")
def undo(request: Request):
    st = need_session(request)
    ok = st.store.undo()
    st.pointing.clear()
    return {"done": ok, **_view(st)}


@router.post("/redo")
def redo(request: Request):
    st = need_session(request)
    ok = st.store.redo()
    st.pointing.clear()
    return {"done": ok, **_view(st)}
