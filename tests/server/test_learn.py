"""Numbers for the lesson: always answers, and repeats what the session's own steps found."""

from fastapi.testclient import TestClient

from h1explorer.server.app import create_app
from tests.server.test_processing_api import H, client, data_dir, wait  # noqa: F401  (shared fixtures)


def test_without_a_session():
    r = TestClient(create_app("tok")).get("/api/learn/numbers", headers=H)
    assert r.status_code == 200
    assert r.json() == dict(session=False, constants=None, receiver=None, pointings=[], rotation=None)


def test_repeats_the_session(client):  # noqa: F811
    c = client
    assert c.post("/api/pointing/run", headers=H).status_code == 200
    wait(c, c.post("/api/spectra/run", headers=H, json={}).json())
    assert c.post("/api/calibration/run", headers=H).status_code == 200
    assert c.post("/api/line/run", headers=H, json={}).status_code == 200
    d = c.get("/api/learn/numbers", headers=H).json()
    assert d["session"] and d["rotation"] is None and len(d["pointings"]) == 3
    cal = c.get("/api/calibration", headers=H).json()
    assert abs(d["receiver"]["t_rx_k"] - cal["t_rx_median"]) < 0.1
    for p in d["pointings"]:
        assert abs(p["barycentric_kms"] + p["solar_kms"] - p["total_kms"]) < 1e-6
        s = c.get(f"/api/line/{p['file_id']}", headers=H).json()
        assert abs(p["v_dc_kms"] - s["v_dc"]) < 0.01 and abs(p["n_h_cm2"] / s["summary"]["n_h_cm2"] - 1) < 1e-3
    c.post("/api/rotation/run", headers=H, json={"method": "outer_tracers"})
    assert c.get("/api/learn/numbers", headers=H).json()["rotation"]["constants"]["r0_kpc"] == 8.5
