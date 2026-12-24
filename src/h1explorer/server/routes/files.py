from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from h1explorer.core.io.scan import READERS
from h1explorer.core.pipeline import downstream
from h1explorer.server.deps import ApiError, need_session

router = APIRouter(prefix="/files")


class FilePatch(BaseModel):
    role: Literal["sky", "hot", "cold", "excluded", "unknown"] | None = None
    alt_deg: float | None = Field(None, ge=-90, le=90)
    az_deg: float | None = Field(None, ge=0, lt=360)


@router.get("")
def list_files(request: Request):
    st = need_session(request)
    s = st.store.session
    return {"files": [e.model_dump(mode="json") for e in s.files], "selection": s.settings.get("observations", {})}


@router.patch("/{file_id}")
def patch_file(file_id: str, body: FilePatch, request: Request):
    st = need_session(request)
    try:
        e = st.store.update_file(file_id, **body.model_dump(exclude_none=True))
    except KeyError:
        raise ApiError(404, "FILE_NOT_FOUND", f"no file {file_id}", step="observations", target=file_id)
    st.pointing.pop(file_id, None)
    st.stale |= {"pointing", *downstream("pointing")}
    return {"file": e.model_dump(mode="json"), "selection": st.store.session.settings["observations"]}


@router.get("/{file_id}/detail")
def detail(file_id: str, request: Request, clip: bool = False):
    """Header, name-parse breakdown and, on request, the clipping fraction (reads data, so lazy)."""
    st = need_session(request)
    try:
        e = st.store.file(file_id)
    except KeyError:
        raise ApiError(404, "FILE_NOT_FOUND", f"no file {file_id}", step="observations", target=file_id)
    out = {"file": e.model_dump(mode="json"), "name_parse": e.name_fields, "clip_fraction": None}
    if clip:
        r = READERS[e.reader]
        out["clip_fraction"] = r.clip_fraction(Path(e.path), e.header)
    return out
