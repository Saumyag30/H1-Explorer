from datetime import datetime, timezone

import numpy as np
import pytest
from astropy import units as u
from astropy.coordinates import SkyCoord
from fastapi.testclient import TestClient

from h1explorer.__main__ import run_server
from h1explorer.server.app import create_app
from tests.synth import write_sdriq_raw

TOKEN = "test-token"
H = {"X-HI-Token": TOKEN}
FS = 20_000          # low rate keeps 66 s files small; the maths does not depend on it
DUR = 66.0

SESSION = [  # alt, az, tag, UTC start (the Observation3 rows of spec 04 section 5)
    (74, 10, "a", "2026-10-27T13:20:44.285"),
    (60, 33, "b", "2026-10-27T13:29:57.000"),
    (30, 44, "c", "2026-10-27T13:44:48.000"),
    (55, 129, "d_COLD_cal", "2026-10-27T14:06:56.946"),
    (55, 129, "e_HOTCAL", "2026-10-27T14:09:21.019"),
]


def ms(iso):
    return int(datetime.fromisoformat(iso).replace(tzinfo=timezone.utc).timestamp() * 1000)


@pytest.fixture(scope="module")
def data_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("obs3")
    for alt, az, tag, t in SESSION:
        name = f"Observation3_{alt}deg_{az}degNorth_{tag}.{t.replace(':', '_').replace('.', '_')}.sdriq"
        write_sdriq_raw(d / name, np.zeros(int(DUR * FS), dtype=complex), fs=FS, fc=1_420_000_000, ts_ms=ms(t))
    return d


@pytest.fixture()
def client(tmp_path):
    return TestClient(create_app(TOKEN))


def new_session(client, data_dir, tmp_path, **kw):
    r = client.post("/api/session/new", headers=H,
                    json=dict(data_dir=str(data_dir), workspace_dir=str(tmp_path / "ws"), **kw))
    assert r.status_code == 200, r.text
    return r.json()


def test_token_required(client):
    assert client.get("/api/health").status_code == 401
    assert client.get("/api/health", headers={"X-HI-Token": "wrong"}).status_code == 401
    assert client.get("/api/health", headers=H).status_code == 200


def test_health_matrix_maps_galactic_centre(client):
    m = np.array(client.get("/api/health", headers=H).json()["galactic_to_icrs"])
    gc = SkyCoord(l=0 * u.deg, b=0 * u.deg, frame="galactic").icrs
    ra, dec = np.degrees(np.arctan2(m[1, 0], m[0, 0])) % 360, np.degrees(np.arcsin(m[2, 0]))
    assert abs(ra - gc.ra.deg) < 1e-6 and abs(dec - gc.dec.deg) < 1e-6
    assert np.allclose(m @ m.T, np.eye(3), atol=1e-12)


def test_health_lists_constants(client):
    c = {x["key"]: x for x in client.get("/api/health", headers=H).json()["constants"]}
    assert (c["clemens85"]["r0_kpc"], c["clemens85"]["v0_kms"]) == (8.5, 220.0) and "Reid" in c["reid19"]["source"]


def test_static_ui_is_served_without_token(tmp_path):
    (tmp_path / "index.html").write_text("<html>ok</html>")
    c = TestClient(create_app(TOKEN, tmp_path))
    assert c.get("/").status_code == 200 and "ok" in c.get("/").text
    assert c.get("/api/health").status_code == 401           # the API still needs the token


def test_no_session_is_409(client):
    r = client.get("/api/files", headers=H)
    assert r.status_code == 409 and r.json()["error_code"] == "NO_SESSION"


def test_session_new_files_and_selection(client, data_dir, tmp_path):
    v = new_session(client, data_dir, tmp_path, prefix="Observation3")
    s = v["session"]
    assert len(s["files"]) == 5 and v["skipped"] == []
    roles = sorted(f["role"] for f in s["files"])
    assert roles == ["cold", "hot", "sky", "sky", "sky"]
    sel = s["settings"]["observations"]
    assert sel["hot_id"] and sel["cold_id"]
    assert (tmp_path / "ws" / "session.json").exists()
    assert "pointing" in v["settings_schemas"] and v["constants"]["clemens85"] == [8.5, 220.0]


def test_pointing_matches_acceptance_table(client, data_dir, tmp_path):
    new_session(client, data_dir, tmp_path)
    r = client.post("/api/pointing/run", headers=H).json()
    assert r["count"] == 4 and r["errors"] == []             # three sky + cold; the hot file is skipped
    res = client.get("/api/pointing", headers=H).json()
    assert res["stale"] is False
    want = {74: (87.5, -0.8, 3.30), 60: (104.6, -5.4, 5.34), 30: (137.7, -8.0, 9.64), 55: (86.2, -50.6, -15.14)}
    for p in res["results"]:
        l, b, v = want[round(p["alt_deg"])]
        assert abs(p["summary"]["l_deg"] - l) < 0.1 and abs(p["summary"]["b_deg"] - b) < 0.1, p["alt_deg"]
        assert abs(p["lsr"]["total_kms"] - v) < 0.05
        assert len(p["footprint"]["l_deg"]) == 72
    fid = res["results"][0]["file_id"]
    prov = client.get(f"/api/provenance/pointing/{fid}", headers=H).json()
    assert prov["function"].endswith("compute_pointing") and prov["inputs"]["file_id"] == fid


def test_patch_file_changes_roles_and_selection(client, data_dir, tmp_path):
    v = new_session(client, data_dir, tmp_path)
    files = v["session"]["files"]
    cold = next(f for f in files if f["role"] == "cold")
    r = client.patch(f"/api/files/{cold['id']}", headers=H, json={"role": "excluded"})
    assert r.status_code == 200 and r.json()["selection"]["cold_id"] is None
    assert any(f["code"] == "NO_COLD" for f in r.json()["selection"]["flags"])
    assert client.patch(f"/api/files/{cold['id']}", headers=H, json={"az_deg": 400}).status_code == 422
    assert client.patch("/api/files/nope", headers=H, json={"role": "sky"}).json()["error_code"] == "FILE_NOT_FOUND"
    # undo restores the cold file
    u_ = client.post("/api/session/undo", headers=H).json()
    assert u_["done"] and next(f for f in u_["session"]["files"] if f["id"] == cold["id"])["role"] == "cold"
    assert client.post("/api/session/redo", headers=H).json()["done"]


def test_settings_patch_and_stale(client, data_dir, tmp_path):
    new_session(client, data_dir, tmp_path)
    r = client.patch("/api/session/settings/pointing", headers=H, json={"lsr_frame": "lsrd"})
    assert r.status_code == 200 and r.json()["settings"]["lsr_frame"] == "lsrd"
    assert {"pointing", "spectra", "rotation"} <= set(r.json()["stale"])
    assert client.patch("/api/session/settings/pointing", headers=H, json={"lsr_frame": "x"}).json()["error_code"] == "INVALID_SETTINGS"
    assert client.patch("/api/session/settings/nope", headers=H, json={}).status_code == 404
    client.post("/api/pointing/run", headers=H)
    p = client.get("/api/pointing", headers=H).json()
    assert p["results"][0]["lsr"]["frame"] == "lsrd" and p["stale"] is False


def test_session_open_roundtrip(client, data_dir, tmp_path):
    new_session(client, data_dir, tmp_path)
    c2 = TestClient(create_app(TOKEN))
    r = c2.post("/api/session/open", headers=H, json={"path": str(tmp_path / "ws" / "session.json")})
    assert r.status_code == 200 and len(r.json()["session"]["files"]) == 5 and r.json()["missing_files"] == []
    assert c2.post("/api/session/open", headers=H, json={"path": str(tmp_path / "nope.json")}).status_code == 404


def test_file_detail_and_clip(client, data_dir, tmp_path):
    v = new_session(client, data_dir, tmp_path)
    fid = v["session"]["files"][0]["id"]
    d = client.get(f"/api/files/{fid}/detail?clip=true", headers=H).json()
    assert d["clip_fraction"] == 0.0 and d["name_parse"]["prefix"] == "Observation3"


def test_fs_list(client, data_dir, tmp_path):
    r = client.get("/api/fs/list", headers=H, params={"path": str(data_dir)}).json()
    assert len(r["files"]) == 5 and r["parent"] == str(data_dir.parent)
    assert client.get("/api/fs/list", headers=H, params={"path": str(data_dir / "nope")}).status_code == 404


def test_fs_list_accepts_quoted_and_file_paths(client, data_dir):
    q = client.get("/api/fs/list", headers=H, params={"path": f'"{data_dir}"'}).json()
    assert q["path"] == str(data_dir) and len(q["files"]) == 5
    f = client.get("/api/fs/list", headers=H, params={"path": q["files"][0]["path"]}).json()
    assert f["path"] == str(data_dir)


def test_fs_places_exist(client):
    places = client.get("/api/fs/places", headers=H).json()
    assert places[0]["kind"] == "home" and any(p["kind"] == "drive" for p in places)
    for p in places:
        assert client.get("/api/fs/list", headers=H, params={"path": p["path"]}).status_code == 200


def test_recent_sessions(client, data_dir, tmp_path, monkeypatch):
    monkeypatch.setattr("h1explorer.server.routes.session.default_workspace", lambda n: tmp_path / n)
    assert client.get("/api/session/recent", headers=H).json() == []
    new_session(client, data_dir, tmp_path)                     # saved in tmp_path/ws
    (tmp_path / "broken").mkdir(); (tmp_path / "broken" / "session.json").write_text("{")
    r = client.get("/api/session/recent", headers=H).json()
    assert len(r) == 1 and r[0]["n_files"] == 5 and r[0]["data_dir"] == str(data_dir)
    assert client.post("/api/session/open", headers=H, json={"path": r[0]["path"]}).status_code == 200


def test_sky_context(client, data_dir, tmp_path):
    new_session(client, data_dir, tmp_path)
    one = client.get("/api/sky/context", headers=H, params={"time": "2026-10-27T13:30:00"}).json()
    assert set(one) == {"time", "bodies", "galactic_plane", "horizon"} and len(one["horizon"]["l_deg"]) == 180
    rng = client.get("/api/sky/context", headers=H,
                     params={"start": "2026-10-27T13:00:00", "end": "2026-10-27T13:05:00", "step_s": 60}).json()
    assert len(rng["samples"]) == 6
    assert client.get("/api/sky/context", headers=H).status_code == 422


def test_server_refuses_non_loopback():
    with pytest.raises(ValueError, match="127.0.0.1"):
        run_server("0.0.0.0", 1234, "t", None)
