from __future__ import annotations

import math

from astropy import units as u
from fastapi import APIRouter, Query, Request

from h1explorer.core import sky
from h1explorer.core.constants import GALACTIC_CONSTANTS
from h1explorer.core.coords import site_location, to_time
from h1explorer.core.pointing import PointingSettings, compute_pointing
from h1explorer.server.deps import ApiError, need_session

router = APIRouter()

MAX_CONTEXT_SAMPLES = 2000


def _settings(st) -> PointingSettings:
    return PointingSettings.model_validate(st.store.session.settings.get("pointing", {}))


@router.post("/pointing/run")
def run(request: Request):
    """Compute pointing for every sky and cold file with known alt/az. The hot file's name angles
    are not its real pointing (the horn looks at the ground), so it is skipped."""
    st = need_session(request)
    s = st.store.session
    r0 = GALACTIC_CONSTANTS[st.store.constants_key][0]
    cfg, prof = _settings(st), st.store.profile
    st.pointing.clear()
    errors = []
    for e in s.files:
        if e.role not in ("sky", "cold"):
            continue
        try:
            st.pointing[e.id] = compute_pointing(e, prof, cfg, r0)
        except ValueError as exc:
            errors.append({"file_id": e.id, "message": str(exc)})
    st.stale.discard("pointing")
    return {"count": len(st.pointing), "errors": errors}


@router.get("/pointing")
def get(request: Request):
    st = need_session(request)
    return {"results": [r.model_dump(mode="json") for r in st.pointing.values()], "stale": "pointing" in st.stale}


@router.get("/provenance/pointing/{file_id}")
def provenance(file_id: str, request: Request):
    st = need_session(request)
    r = st.pointing.get(file_id)
    if r is None:
        raise ApiError(404, "NO_RESULT", "run the pointing step first", step="pointing", target=file_id)
    return r.provenance


def _context_at(t, loc):
    plane = sky.galactic_plane_altaz(t, loc)
    horizon = sky.horizon_galactic(t, loc)
    return {"time": t.isot + "Z", "bodies": sky.bodies(t, loc), "galactic_plane": plane, "horizon": horizon}


@router.get("/sky/context")
def context(request: Request, time: str | None = None, start: str | None = None, end: str | None = None,
            step_s: float = Query(60.0, gt=0)):
    """Sun, Moon, Galactic plane and the horizon (in l, b) at one time, or sampled over [start, end]."""
    st = need_session(request)
    p = st.store.profile
    loc = site_location(p.site.lat_deg, p.site.lon_deg, p.site.height_m)
    if time:
        return _context_at(to_time(time), loc)
    if not (start and end):
        raise ApiError(422, "BAD_REQUEST", "give either `time` or both `start` and `end`")
    t0, t1 = to_time(start), to_time(end)
    n = int(math.floor((t1 - t0).to_value(u.s) / step_s + 1e-6)) + 1      # guards float round-off at exact multiples
    if n < 1 or n > MAX_CONTEXT_SAMPLES:
        raise ApiError(422, "BAD_REQUEST", f"{n} samples requested; allowed 1..{MAX_CONTEXT_SAMPLES}")
    return {"step_s": step_s, "samples": [_context_at(t0 + i * step_s * u.s, loc) for i in range(n)]}
