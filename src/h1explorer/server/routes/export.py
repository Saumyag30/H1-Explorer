"""Export routes (spec 08 section 3): what can be written, the methods text, the export job, and opening its folder."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from fastapi import APIRouter, Request
from pydantic import BaseModel

from h1explorer.core.export import OUTPUTS, available, write_export
from h1explorer.server import exporting as X
from h1explorer.server.deps import ApiError, need_session

router = APIRouter(prefix="/export")


class ExportBody(BaseModel):
    outputs: list[str]


class OpenBody(BaseModel):
    folder: str


@router.get("")
def options(request: Request):
    st = need_session(request)
    why = available(X.collect(st))
    return {"outputs": [dict(key=k, file=f, about=a, missing=why[k]) for k, (f, a) in OUTPUTS.items()], "stale": X.stale_steps(st), "folder": str(X.exports_root(st))}


@router.get("/methods")
def methods(request: Request):
    m = X.methods_text(need_session(request))
    return {"markdown": m.markdown, "citations": m.citations}


@router.post("")
def run(body: ExportBody, request: Request):
    st = need_session(request)
    bad = [k for k in body.outputs if k not in OUTPUTS]
    if bad or not body.outputs:
        raise ApiError(422, "BAD_REQUEST", f"unknown outputs: {bad}" if bad else "choose at least one output", step="export")
    stale = X.stale_steps(st)
    if stale:
        raise ApiError(409, "STALE_RESULTS", f"these results are older than their settings: {', '.join(stale)}. Run them again before exporting", step="export")
    data = X.collect(st)
    missing = [f"{OUTPUTS[k][0]}: {why}" for k, why in available(data).items() if k in body.outputs and why]
    if missing:
        raise ApiError(409, "NO_RESULT", "; ".join(missing), step="export")
    root = X.exports_root(st)

    def job(progress, cancel):
        folder = write_export(data, body.outputs, root, progress, cancel)
        return {"folder": str(folder), "files": sorted(p.name for p in folder.iterdir())}

    return st.jobs.submit("export", job).view()


def open_folder(path: Path) -> None:
    if os.name == "nt":
        os.startfile(path)                                       # type: ignore[attr-defined]
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


@router.post("/open")
def open_(body: OpenBody, request: Request):
    """Show an export in the file manager. Only folders of this session's exports can be opened."""
    root = X.exports_root(need_session(request)).resolve()
    p = Path(body.folder).resolve()
    if not p.is_relative_to(root) or not p.is_dir():
        raise ApiError(404, "NOT_AN_EXPORT", "that folder is not one of this session's exports", step="export")
    try:
        open_folder(p)
    except OSError as e:
        raise ApiError(500, "CANNOT_OPEN", f"could not open the file manager; the files are in {p}", detail=str(e), step="export")
    return {"opened": str(p)}
