"""End to end through the API: new session -> pointing -> spectra job -> diagnostic -> calibration -> line."""

import threading
import time
from datetime import datetime, timezone

import numpy as np
import pytest
from astropy import units as u
from fastapi.testclient import TestClient

from h1explorer.core.coords import pointing_to_sky, site_location, to_time
from h1explorer.core.io import default_profile
from h1explorer.core.line import velocity_axis
from h1explorer.core.lsr import lsr_correction
from h1explorer.server.app import create_app
from h1explorer.server.jobs import JobManager, sse_events
from tests.synth import FC, write_synthetic_sky

H = {"X-HI-Token": "tok"}
P = default_profile()
LOC = site_location(P.site.lat_deg, P.site.lon_deg, P.site.height_m)
ROWS = [(74, 10, "a", "2026-10-27T13:20:44"), (60, 33, "b", "2026-10-27T13:29:57"), (30, 44, "c", "2026-10-27T13:44:48"),
        (55, 129, "d_COLD_cal", "2026-10-27T14:06:56"), (55, 129, "e_HOTCAL", "2026-10-27T14:09:21")]
LINES = [(12.0, 0.0, 7.0), (8.0, -50.0, 9.0)]            # amplitude K, v_LSR km/s, sigma km/s


def ms(iso):
    return int(datetime.fromisoformat(iso).replace(tzinfo=timezone.utc).timestamp() * 1000)


def vcorr(alt, az, t):
    tm = to_time(t) + 2.0 * u.s
    return lsr_correction(pointing_to_sky(alt, az, tm, LOC), tm, LOC).total_kms


def sky_t(f, vc):
    v = velocity_axis(f, vc)
    return 10.0 + sum(a * np.exp(-0.5 * ((v - v0) / s) ** 2) for a, v0, s in LINES)


@pytest.fixture(scope="module")
def data_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("proc")
    vc_cold = vcorr(55, 129, "2026-10-27T14:06:56")
    for i, (alt, az, tag, t) in enumerate(ROWS):
        name = f"Observation3_{alt}deg_{az}degNorth_{tag}.{t.replace(':', '_')}_000.sdriq"
        if "COLD" in tag:
            prof = lambda f: 15.0 + 3.0 * np.exp(-0.5 * (velocity_axis(f, vc_cold) / 8) ** 2)
        elif "HOT" in tag:
            prof = lambda f: 270.0 + 0 * f
        else:
            vc = vcorr(alt, az, t)
            prof = lambda f, vc=vc: sky_t(f, vc)
        write_synthetic_sky(d / name, ms(t), prof, dur=4.0, t_rx=60.0, seed=i + 1)
    return d


@pytest.fixture(scope="module")
def client(data_dir, tmp_path_factory):
    c = TestClient(create_app("tok"))
    r = c.post("/api/session/new", headers=H, json=dict(data_dir=str(data_dir), workspace_dir=str(tmp_path_factory.mktemp("ws"))))
    assert r.status_code == 200, r.text
    assert c.post("/api/pointing/run", headers=H).status_code == 200
    return c


def wait(client, job):
    st = client.app.state.hi
    j = st.jobs.wait(job["id"], 120)
    assert j.state == "done", j.error
    return j


def test_requires_prior_steps(client):
    fresh = TestClient(create_app("tok"))
    assert fresh.post("/api/spectra/run", headers=H, json={}).status_code == 409


def test_flow(client):
    assert client.get("/api/diagnostic", headers=H).status_code == 409                 # no spectra yet
    q = client.app.state.hi.jobs.subscribe()
    job = client.post("/api/spectra/run", headers=H, json={}).json()
    wait(client, job)
    evs = []
    while not q.empty():
        evs.append(q.get())
    assert evs[-1]["state"] == "done" and any(0 < e["progress"] < 1 for e in evs)
    files = {e["id"]: e for e in client.get("/api/files", headers=H).json()["files"]}
    sky = [i for i, e in files.items() if e["role"] == "sky"]
    assert len(sky) == 3

    avg = client.get(f"/api/spectra/{sky[0]}/average", headers=H).json()
    assert len(avg["freqs_hz"]) == 2048 == len(avg["power"]) and avg["cache_hit"] is False
    wf = client.get(f"/api/spectra/{sky[0]}/waterfall", headers=H)
    nr, nc = map(int, wf.headers["X-Shape"].split(","))
    assert len(wf.content) == 4 * nr * nc and nc == 512 and len(wf.headers["X-Rows-Kept"]) == nr

    wait(client, client.post("/api/spectra/run", headers=H, json={}).json())             # second run is served from the cache
    assert client.get(f"/api/spectra/{sky[0]}/average", headers=H).json()["cache_hit"] is True

    d = client.get("/api/diagnostic", headers=H).json()
    assert len(d["ratio"]) == 2048 and {r["id"] for r in d["dc_table"]} == set(sky)

    cal = client.post("/api/calibration/run", headers=H).json()
    assert abs(cal["t_rx_median"] - 60.0) < 1.5
    assert {f["code"] for f in cal["flags"]} == {"LOAD_TEMPS_ASSUMED"}
    assert len(cal["sensitivity"]) == 5
    off = np.abs(np.array(cal["freqs_hz"]) - FC)
    assert not np.array(cal["valid"])[off < 44e3].any() and np.array(cal["valid"])[(off > 46e3) & (off < 900e3)].all()      # DC stays out of the gain
    assert len({g for g in cal["gain"] if g}) > 500                    # significant digits, not decimals: G is about 1e-8
    assert client.get("/api/line/" + sky[0], headers=H).status_code == 404

    done = client.post("/api/line/run", headers=H, json={}).json()["files"]
    assert set(done) == set(sky)
    for fid in sky:
        r = client.get(f"/api/line/{fid}", headers=H).json()
        v = [c["v"] for c in r["components"]]
        assert len(v) == 2 and abs(v[0] + 50) < 2 and abs(v[1]) < 2, v
        assert 0.1 < r["rms_k"] < r["rms_unsmoothed_k"] < 2.0 and r["emission_verified"] is True
        assert r["baseline_width_kms"] > 20
        codes = {f["code"] for f in r["flags"]}
        assert "BAND_CUTS_LINE" in codes                                                   # centre 1420.000 MHz band starts near -113 km/s
        assert len(r["v"]) == 2048 and [x is None for x in r["T_smooth"]] == [not u for u in r["usable"]]


def test_settings_staleness_and_cache(client):
    r = client.patch("/api/session/settings/line", headers=H, json={"baseline_order": 2}).json()
    assert r["stale"] == ["export", "line", "rotation"]
    bad = client.patch("/api/session/settings/line", headers=H, json={"baseline_order": 9})
    assert bad.status_code == 422 and bad.json()["error_code"] == "INVALID_SETTINGS"
    client.patch("/api/session/settings/line", headers=H, json={"baseline_order": 1})
    info = client.get("/api/cache", headers=H).json()
    assert info["size_bytes"] > 0
    assert client.post("/api/cache/clear", headers=H, json={"step": "spectra"}).json()["removed"] >= 5
    assert client.get("/api/cache", headers=H).json()["size_bytes"] == 0
    s = client.get("/api/session", headers=H).json()
    assert s["settings_effective"]["spectra"]["dc_mask_khz"] == 45.0 and "line" in s["settings_schemas"]


def test_job_manager_cancel_and_error():
    jm = JobManager(1)
    started = threading.Event()

    def slow(progress, cancel):
        started.set()
        from h1explorer.core.spectra import Cancelled
        while not cancel.is_set():
            time.sleep(0.01)
        raise Cancelled()

    j = jm.submit("x", slow)
    started.wait(2)
    assert jm.cancel(j.id) and jm.wait(j.id).state == "cancelled"
    bad = jm.submit("x", lambda p, c: 1 / 0)
    assert jm.wait(bad.id).state == "error" and "ZeroDivisionError" in bad.error["detail"]
    q = jm.subscribe()
    ok = jm.submit("x", lambda p, c: p(0.5, "half") or 7)
    jm.wait(ok.id)
    frame = next(sse_events(q, timeout=1))
    assert frame.startswith("event: job\ndata: ") and ok.id in frame
    assert jm.cancel(ok.id) is False
    jm.shutdown()
