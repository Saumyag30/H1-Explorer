"""Spectra, diagnostic, calibration, line, jobs, events and cache routes (spec 08 section 3)."""

from __future__ import annotations

import asyncio
import queue

import numpy as np
from fastapi import APIRouter, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from h1explorer.core.line import velocity_axis
from h1explorer.server import processing as P
from h1explorer.server.deps import ApiError, need_session
from h1explorer.server.jobs import sse_format

router = APIRouter()

MAX_WF_ROWS, MAX_WF_COLS = 256, 512


def _r(a, sig: int = 7) -> list:
    """JSON list rounded to `sig` significant digits (not decimals: gains are about 1e-8), NaN as null."""
    a = np.asarray(a, dtype=np.float64)
    return [None if not np.isfinite(x) else float(f"{x:.{sig}g}") for x in a]


class RunBody(BaseModel):
    file_ids: list[str] | None = None


def _job_response(job) -> dict:
    return job.view()


# --- jobs and events ------------------------------------------------------------------------------------

@router.get("/jobs")
def jobs(request: Request):
    return {"jobs": need_session(request).jobs.list()}


@router.get("/jobs/{job_id}")
def job(job_id: str, request: Request):
    j = need_session(request).jobs.get(job_id)
    if j is None:
        raise ApiError(404, "JOB_NOT_FOUND", f"no job {job_id}")
    return j.view()


@router.post("/jobs/{job_id}/cancel")
def cancel(job_id: str, request: Request):
    return {"cancelled": need_session(request).jobs.cancel(job_id)}


@router.get("/events")
async def events(request: Request):
    """One Server-Sent-Events stream of job events (progress, done, error)."""
    q = request.app.state.hi.jobs.subscribe()

    async def gen():
        try:
            yield ": connected\n\n"
            while not await request.is_disconnected():
                try:
                    ev = await asyncio.to_thread(q.get, True, 1.0)
                except queue.Empty:
                    yield ": keep-alive\n\n"
                    continue
                yield sse_format(ev)
        finally:
            request.app.state.hi.jobs.unsubscribe(q)

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


# --- spectra --------------------------------------------------------------------------------------------

@router.post("/spectra/run")
def spectra_run(body: RunBody, request: Request):
    st = need_session(request)
    s = st.store.session
    ids = body.file_ids or [e.id for e in s.files if e.role in ("sky", "hot", "cold")]
    known = {e.id for e in s.files}
    bad = [i for i in ids if i not in known]
    if bad:
        raise ApiError(404, "FILE_NOT_FOUND", f"unknown file ids: {bad}", step="spectra")
    if not ids:
        raise ApiError(409, "NO_FILES", "no sky, hot or cold file to process", step="spectra")
    job = st.jobs.submit("spectra", lambda progress, cancel: P.run_spectra(st, ids, progress, cancel))
    return job.view()


def _spec(st, file_id: str) -> P.SpectraEntry:
    e = st.spectra.get(file_id)
    if e is None:
        raise ApiError(404, "NO_RESULT", "run the spectra step first", step="spectra", target=file_id)
    return e


@router.get("/spectra/{file_id}/average")
def spectra_average(file_id: str, request: Request):
    st = need_session(request)
    e = _spec(st, file_id)
    m = e.masks
    return dict(file_id=file_id, freqs_hz=_r(e.freqs, 13), power=_r(e.avg.mean), center_freq=e.center_freq, sample_rate=e.sample_rate,
                masks=dict(edge_ok=m.edge_ok.tolist(), dc_ok=m.dc_ok.tolist(), spur_ok=m.spur_ok.tolist(), usable=m.usable.tolist()),
                rfi=dict(rows_kept=e.avg.rows_kept.tolist(), clipped_per_row=_r(e.avg.clipped_per_row),
                         clipped_per_channel=_r(e.avg.clipped_per_channel), flagged_fraction=e.avg.flagged_fraction),
                times_s=_r(e.times), flags=[f.model_dump(mode="json") for f in e.avg.flags], cache_hit=e.cache_hit, settings=e.settings,
                stale="spectra" in st.stale)


@router.get("/spectra/{file_id}/waterfall")
def spectra_waterfall(file_id: str, request: Request):
    """Linear power, float32 little-endian, row-major (time, frequency), block-averaged down to at most 256 x 512.
    Shape and axis ranges are in the X-* headers; rows flagged by the RFI step are marked in X-Rows-Kept."""
    st = need_session(request)
    e = _spec(st, file_id)
    n, k = e.spec.shape
    rt, rf = -(-n // MAX_WF_ROWS), -(-k // MAX_WF_COLS)
    nr, nc = n // rt, k // rf
    a = e.spec[: nr * rt, : nc * rf].astype(np.float32).reshape(nr, rt, nc, rf).mean(axis=(1, 3), dtype=np.float32)
    f = e.freqs[: nc * rf].reshape(nc, rf).mean(axis=1)
    keep = "".join("1" if x else "0" for x in e.avg.rows_kept[: nr * rt].reshape(nr, rt).any(axis=1))
    return Response(content=np.ascontiguousarray(a, dtype="<f4").tobytes(), media_type="application/octet-stream",
                    headers={"X-Shape": f"{nr},{nc}", "X-Freq-Range-Hz": f"{f[0]:.3f},{f[-1]:.3f}",
                             "X-Time-Range-S": f"{float(e.times[0]):.3f},{float(e.times[nr * rt - 1]):.3f}", "X-Rows-Kept": keep,
                             "X-Block": f"{rt},{rf}"})


@router.get("/diagnostic")
def diagnostic(request: Request):
    st = need_session(request)
    d = P.compute_diagnostic(st)
    return dict(d, offset_khz=_r(d["offset_khz"]), ratio=_r(d["ratio"]))


# --- calibration ----------------------------------------------------------------------------------------

@router.post("/calibration/run")
def calibration_run(request: Request):
    st = need_session(request)
    P.run_calibration(st)
    st.line.clear()
    st.rotation = None
    st.stale |= {"line", "rotation"}
    return calibration(request)


@router.get("/calibration")
def calibration(request: Request):
    st = need_session(request)
    ce = st.calibration
    if ce is None:
        raise ApiError(404, "NO_RESULT", "run the calibration step first", step="calibration")
    c = ce.cal
    return dict(freqs_hz=_r(c.freqs, 13), valid=c.valid.tolist(), gain=_r(c.gain), t_rx=_r(c.t_rx), hot_smooth=_r(c.hot_smooth),
                cold_raw=_r(c.cold_raw), cold_ref=_r(c.cold_ref), cold_smooth=_r(c.cold_smooth), cold_hi_mask=c.cold_hi_mask.tolist(),
                t_rx_median=c.t_rx_median, y_factor=c.y_factor, t_hot=c.t_hot, t_cold=c.t_cold, hot_id=ce.hot_id, cold_id=ce.cold_id,
                sensitivity=ce.sensitivity, flags=[f.model_dump(mode="json") for f in c.flags], provenance=ce.provenance,
                settings=ce.settings.model_dump(), stale="calibration" in st.stale)


# --- line -----------------------------------------------------------------------------------------------

@router.post("/line/run")
def line_run(body: RunBody, request: Request):
    st = need_session(request)
    done = P.run_line(st, body.file_ids)
    st.rotation = None
    st.stale.add("rotation")
    return {"files": done}


@router.get("/line/{file_id}")
def line(file_id: str, request: Request):
    st = need_session(request)
    r = st.line.get(file_id)
    if r is None:
        raise ApiError(404, "NO_RESULT", "run the line step first", step="line", target=file_id)
    out = {k: v for k, v in r.items() if not isinstance(v, np.ndarray)}
    for k in ("v", "T_cal", "baseline", "T_line", "T_smooth"):
        out[k] = _r(r[k])
    out["usable"], out["base_mask"] = r["usable"].tolist(), r["base_mask"].tolist()
    out["stale"] = "line" in st.stale
    return out


# --- cache ----------------------------------------------------------------------------------------------

class CacheClear(BaseModel):
    step: str | None = None


@router.get("/cache")
def cache_info(request: Request):
    c = P.cache_of(need_session(request))
    return {"size_bytes": c.size_bytes(), "steps": {s: c.size_bytes(s) for s in ("spectra",)}}


@router.post("/cache/clear")
def cache_clear(body: CacheClear, request: Request):
    st = need_session(request)
    n = P.cache_of(st).clear(body.step)
    return {"removed": n}
