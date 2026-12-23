"""Rotation-curve routes (spec 08 section 3)."""

from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel

from h1explorer.core.rotation import METHODS
from h1explorer.core.rotation.tangent import NOTEBOOK_V3
from h1explorer.server import processing as P
from h1explorer.server.deps import ApiError, need_session

router = APIRouter(prefix="/rotation")


class RotationRun(BaseModel):
    method: str
    file_ids: list[str] | None = None      # default: every pointing with a line result


@router.get("/methods")
def methods(l: float | None = None):
    """The methods and the published curves; with `l`, also whether each method covers that longitude."""
    out = []
    for m in METHODS.values():
        d = dict(key=m.key, title=m.title, summary=m.summary, valid_l=[list(x) for x in m.valid_l], recommended_l=m.recommended_l,
                 references=list(m.references), settings_step=m.settings_step, presets={"v3 notebook settings": NOTEBOOK_V3} if m.settings_step == "tangent" else {})
        out.append(d if l is None else {**d, "valid": m.covers(l)})
    return {"methods": out, "curves": P.reference_curves()}


@router.post("/run")
def run(body: RotationRun, request: Request):
    st = need_session(request)
    return {**P.run_rotation(st, body.method, body.file_ids), "stale": False}


@router.get("")
def get(request: Request):
    st = need_session(request)
    if st.rotation is None:
        raise ApiError(404, "NO_RESULT", "run the rotation step first", step="rotation")
    return {**st.rotation, "stale": "rotation" in st.stale}
