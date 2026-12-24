"""Demo data (spec 13 section 2): artificial recordings made on request."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from pydantic import BaseModel

from h1explorer.core.demo import FILE_BYTES, FOLDER, RECORDINGS, write_demo
from h1explorer.server.deps import State, state

router = APIRouter(prefix="/demo")


class DemoBody(BaseModel):
    folder: str | None = None


def _default(st: State) -> Path:
    return st.store.root.parent / FOLDER            # next to the sessions folder


@router.get("")
def info(request: Request):
    return {"folder": str(_default(state(request))), "files": len(RECORDINGS), "size_bytes": FILE_BYTES * len(RECORDINGS)}


@router.post("")
def run(body: DemoBody, request: Request):
    st = state(request)
    folder = Path(body.folder) if body.folder else _default(st)
    return st.jobs.submit("demo", lambda progress, cancel: {"folder": str(write_demo(folder, progress, cancel))}).view()
