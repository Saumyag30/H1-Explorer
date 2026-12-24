"""Shared server state, token check and error type (spec 08 sections 1 and 4)."""

from __future__ import annotations

import secrets
from pathlib import Path
from typing import Any

from fastapi import HTTPException, Request

from h1explorer.core.pointing import PointingResult
from h1explorer.core.session import SessionStore
from h1explorer.server.jobs import JobManager


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, detail: str | None = None,
                 step: str | None = None, target: str | None = None):
        self.status, self.code, self.message, self.detail, self.step, self.target = status, code, message, detail, step, target


class State:
    def __init__(self, token: str, workspace: Path | None = None, data_dir: Path | None = None) -> None:
        self.token = token
        self.data_dir = data_dir
        self.store = SessionStore(workspace)
        self.jobs = JobManager()
        self.pointing: dict[str, PointingResult] = {}
        self.spectra: dict[str, Any] = {}        # file id -> processing.SpectraEntry
        self.calibration: Any = None             # processing.CalibrationEntry
        self.line: dict[str, dict] = {}          # file id -> line result
        self.rotation: dict | None = None        # last rotation run
        self.stale: set[str] = set()

    def clear_results(self) -> None:
        for j in self.jobs.list():
            self.jobs.cancel(j["id"])
        self.pointing.clear()
        self.spectra.clear()
        self.calibration = None
        self.line.clear()
        self.rotation = None


def require_token(request: Request) -> None:
    given = request.headers.get("X-HI-Token", "")
    if not secrets.compare_digest(given, request.app.state.hi.token):
        raise HTTPException(status_code=401, detail="missing or wrong X-HI-Token")


def state(request: Request) -> State:
    return request.app.state.hi


def need_session(request: Request) -> State:
    st = state(request)
    if st.store.session is None:
        raise ApiError(409, "NO_SESSION", "No session is open. Create or open one first.")
    return st
