# 08 Server: FastAPI

Package: `h1explorer/server/`

## 1. Startup (`h1explorer` command, `__main__.py`)
1. Configure offline astropy (04 section 4).
2. Pick a free port on 127.0.0.1 (never 0.0.0.0). Generate a random session token.
3. Start uvicorn with one worker. Serve the built front end from `h1explorer/web/` at `/`.
4. Open the default browser at `http://127.0.0.1:<port>/?token=<token>`. The token is required on every API call (header `X-HI-Token`), so other local programs cannot drive the app.
5. Options: `--no-browser`, `--port`, `--workspace`, `--data`.
6. Windows: guard with `if __name__ == "__main__":` and use `multiprocessing.freeze_support()` (needed for a frozen build).

## 2. Jobs (jobs.py)
- Long work (spectra, Monte Carlo) runs in a `ProcessPoolExecutor` (max workers = min(4, cpu_count - 1)), because the FFT holds the GIL in parts. Worker functions are top-level and picklable (Windows uses spawn).
- Job states: queued, running, done, error, cancelled. Each job has progress 0-1 and a message.
- Cancellation: a shared `multiprocessing.Event` per job.
- Progress events: Server-Sent Events at `GET /api/events` (one stream; events tagged by job id and step). SSE is simpler than WebSocket and enough here.

## 3. Endpoints (JSON, pydantic models from core)
| Method | Path | Purpose |
| --- | --- | --- |
| GET | /api/health | version, offline status, IERS table date |
| GET | /api/profiles | list bundled and user profiles |
| POST | /api/profiles | save a user profile (TOML) |
| POST | /api/session/new | body: data_dir, workspace_dir, profile -> Session |
| POST | /api/session/open | body: path to session.json |
| GET | /api/session | current Session |
| PATCH | /api/session/settings/{step} | partial settings update; returns new settings and list of stale steps |
| POST | /api/session/undo, /redo | |
| GET | /api/fs/list?path= | folder browser for choosing data (local only, directories and known file types) |
| GET | /api/files | FileEntry list with flags |
| PATCH | /api/files/{id} | role, alt, az, exclude, time override |
| GET | /api/files/{id}/detail | header, clip fraction (lazy), name parse breakdown |
| POST | /api/pointing/run | compute all pointings |
| GET | /api/pointing | per file: alt/az, RA/Dec, l/b, intermediate values, LSR parts, beam footprint, drift track, Sun/Moon, flags |
| GET | /api/sky/context?time= | Sun, Moon, galactic plane in alt/az for the horizon view |
| POST | /api/spectra/run | body: file ids (default all) -> job id |
| GET | /api/spectra/{id}/waterfall | downsampled waterfall (binary float32 + shape header, or JSON for small) |
| GET | /api/spectra/{id}/average | freqs, power, masks, rfi stats |
| GET | /api/diagnostic | ratio, detected step, ripple, suggested spurs, DC velocity table |
| POST | /api/calibration/run | |
| GET | /api/calibration | G, T_rx, cold before/after, Y factor, flags, sensitivity |
| POST | /api/line/run | optional file ids |
| GET | /api/line/{id} | v, T raw, baseline, T_line, windows, components, summary, flags |
| GET | /api/rotation/methods?l= | methods valid for given l values |
| POST | /api/rotation/run | method key, pointing ids, constants key, settings |
| GET | /api/rotation | results table, reference curves sampled on R grid, flags |
| GET | /api/provenance/{step}/{target} | provenance record |
| POST | /api/export | options -> job id; result = folder path |
| POST | /api/cache/clear | step or all |
| GET | /api/learn/numbers | real numbers for the learning section (current session's l, v range, rest frequency) |

Large arrays: send float32 binary (`application/octet-stream`) with a small JSON header endpoint when arrays exceed about 100k values (waterfalls); otherwise JSON lists rounded to sensible precision.

## 4. Errors
- All errors return `{error_code, message, detail, step, target}`. The UI shows message plus an expandable detail with the traceback (local app, so tracebacks are fine to show).
- Validation errors from pydantic map to field-level messages in settings panels.

## 5. Tests
- pytest with `httpx.AsyncClient`: full flow on synthetic data from new session to export.
- Token missing -> 401.
- Server refuses to bind to non-loopback addresses.
