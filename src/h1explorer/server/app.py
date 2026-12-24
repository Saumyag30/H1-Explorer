"""FastAPI application factory (spec 08)."""

from __future__ import annotations

import traceback
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from h1explorer.server.deps import ApiError, State, require_token
from h1explorer.server.routes import demo, export, files, learn, meta, pointing, processing, rotation, session


def create_app(token: str, web_dir: Path | None = None, workspace: Path | None = None, data_dir: Path | None = None) -> FastAPI:
    """workspace: folder for new sessions (default Documents/H1Explorer/sessions). data_dir: folder offered on the first screen."""
    app = FastAPI(title="H1 Explorer", docs_url=None, redoc_url=None, openapi_url="/api/openapi.json")
    app.state.hi = State(token, workspace, data_dir)

    @app.exception_handler(ApiError)
    async def api_error(_: Request, exc: ApiError):
        return JSONResponse(status_code=exc.status, content=dict(
            error_code=exc.code, message=exc.message, detail=exc.detail, step=exc.step, target=exc.target))

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException):
        return JSONResponse(status_code=exc.status_code, content=dict(
            error_code="HTTP_%d" % exc.status_code, message=str(exc.detail), detail=None, step=None, target=None))

    @app.exception_handler(Exception)
    async def unexpected(_: Request, exc: Exception):
        # local app: showing the traceback is useful and not sensitive (spec 08 section 4)
        return JSONResponse(status_code=500, content=dict(
            error_code="INTERNAL", message=str(exc), detail="".join(traceback.format_exception(exc)), step=None, target=None))

    for module in (meta, session, files, pointing, processing, rotation, learn, export, demo):
        app.include_router(module.router, prefix="/api", dependencies=[Depends(require_token)])

    if web_dir is not None and web_dir.is_dir():
        app.mount("/", StaticFiles(directory=web_dir, html=True), name="web")
    return app
