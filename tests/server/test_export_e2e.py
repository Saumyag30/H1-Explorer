"""M5: demo data through the whole app to an export, in folders with spaces, and again from the saved session after the data moved."""

import csv
import json
import socket
import threading

import pytest
from fastapi.testclient import TestClient

from h1explorer.core import demo
from h1explorer.core.citations import CITATIONS
from h1explorer.core.export import OUTPUTS, SUMMARY_COLUMNS, write_export
from h1explorer.core.rotation import METHODS
from h1explorer.core.spectra import Cancelled
from h1explorer.server import exporting
from h1explorer.server.app import create_app
from tests.server.test_processing_api import H, wait

TABLES = ["summary", "rotation_points", "outer_objects"]


def ok(r):
    assert r.status_code == 200, r.text
    return r.json()


def post(c, path, body=None):
    return ok(c.post(f"/api{path}", headers=H, json=body or {}))


def process(c):
    post(c, "/pointing/run")
    wait(c, post(c, "/spectra/run"))
    post(c, "/calibration/run")
    post(c, "/line/run")


def export(c, outputs):
    j = post(c, "/export", {"outputs": outputs})
    wait(c, j)
    return ok(c.get(f"/api/jobs/{j['id']}", headers=H))["result"]


def rows(folder, name):
    with open(f"{folder}/{name}", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return tmp_path_factory.mktemp("RadioAstronomy Observations")


@pytest.fixture(scope="module")
def client(root):
    c = TestClient(create_app("tok", workspace=root / "H1 Explorer" / "sessions"))
    j = post(c, "/demo")                                              # works before a session is open
    wait(c, j)
    folder = ok(c.get(f"/api/jobs/{j['id']}", headers=H))["result"]["folder"]
    post(c, "/session/new", {"data_dir": folder, "name": "Demo"})
    assert c.post("/api/export", headers=H, json={"outputs": ["summary"]}).status_code == 409     # nothing computed yet
    assert c.get("/api/export/methods", headers=H).status_code == 409
    process(c)
    return c


@pytest.fixture(scope="module")
def outer(client):
    """An export with every output, after the outer-Galaxy method."""
    post(client, "/rotation/run", {"method": "outer_tracers"})
    o = ok(client.get("/api/export", headers=H))
    assert [x["key"] for x in o["outputs"]] == list(OUTPUTS) and not any(x["missing"] for x in o["outputs"]) and o["stale"] == []
    return export(client, list(OUTPUTS))


def test_demo_gives_its_known_answers(client):
    pts = post(client, "/rotation/run", {"method": "tangent_erfc"})["points"]
    assert len(pts) == 3
    for p in pts:
        assert p["v_kms"] == pytest.approx(demo.V_EDGE_KMS, abs=1.0)
    lines = [r for r in client.app.state.hi.line.values() if r["l_deg"] > 90]
    assert len(lines) == 3
    for r in lines:
        for want in (0.0, -50.0):
            assert min(abs(c["v"] - want) for c in r["components"]) < 1.0


def test_demo_keeps_complete_files_and_can_be_cancelled(client, tmp_path):
    folder = client.app.state.hi.store.session.data_dir
    calls = []
    demo.write_demo(folder, lambda *a: calls.append(a))
    assert not calls                                                  # nothing written again
    stop = threading.Event()
    with pytest.raises(Cancelled):
        demo.write_demo(tmp_path, lambda f, m: stop.set() if f > 0 else None, stop)
    assert [p.name for p in tmp_path.iterdir()] == [demo.ANSWERS]


def test_everything_is_written(outer):
    files = set(outer["files"])
    assert {"summary.csv", "rotation_points.csv", "outer_objects.csv", "session.json", "provenance.json", "methods.md", "references.bib"} <= files
    for stem in ("sky_map", "calibration", "rotation_curve"):
        assert {f"{stem}.png", f"{stem}.svg"} <= files
    assert sum(f.startswith("spectrum_") for f in files) == 12


def test_summary_has_the_columns_of_run_analysis(outer):
    s = rows(outer["folder"], "summary.csv")
    assert list(s[0]) == SUMMARY_COLUMNS and len(s) == 6
    inner = [r for r in s if "_inner" in r["name"]]
    assert all(r["tangent_used"] == "True" and abs(float(r["v_t_erfc"]) - 60) < 1 for r in inner)       # although the outer method ran last
    assert all(r["tangent_used"] == "False" and r["R_kpc"] == "" and "OUTSIDE_TANGENT_RANGE" in r["flags"] for r in s if r not in inner)
    burst = next(r for r in s if r["name"] == next(x.name for x in demo.RECORDINGS if x.burst))
    assert "RFI_ROWS_DROPPED" in burst["flags"]


def test_point_and_object_tables_agree(client, outer):
    pts, objs = rows(outer["folder"], "rotation_points.csv"), rows(outer["folder"], "outer_objects.csv")
    assert len(objs) == sum(len(p["objects"]) for p in client.app.state.hi.rotation["points"]) > len(pts) > 0
    assert {r["constants"] for r in pts} == {"clemens85"} and all(float(r["R_kpc"]) > 8.5 for r in pts)


def test_methods_text_names_every_setting_and_source(client, outer):
    md = open(f"{outer['folder']}/methods.md", encoding="utf-8").read()
    bib = open(f"{outer['folder']}/references.bib", encoding="utf-8").read()
    assert "computer-generated demo data" in md and "estimates, not measurements" in md
    schemas = ok(client.get("/api/session", headers=H))["settings_schemas"]
    for group in ("pointing", "spectra", "calibration", "line", "components", "rotation", "outer"):
        for p in schemas[group]["properties"].values():
            assert f"| {p['title']} |".replace("|v_LSR|", "") in md
    cited = ok(client.get("/api/export/methods", headers=H))["citations"]
    assert "Xu2023" in cited and "McClureGriffiths2016" not in cited                   # only what this session used
    assert bib.count("@article") == len(cited) and all(CITATIONS[k].full in md and f"{{{k}," in bib for k in cited)


def test_methods_text_says_what_the_observer_changed(client):
    post(client, "/line/run")
    before = ok(client.get("/api/export/methods", headers=H))["markdown"]
    assert "| Hot load (K) | 270 | Instrument profile: Estimate" in before
    ok(client.patch("/api/session/settings/calibration", headers=H, json={"t_hot_k": 280}))
    r = client.post("/api/export", headers=H, json={"outputs": ["methods"]})
    assert r.status_code == 409 and r.json()["error_code"] == "STALE_RESULTS"        # 280 K was not used for these results
    post(client, "/calibration/run")
    post(client, "/line/run")
    assert "| Hot load (K) | 280 | Set by the observer; the instrument profile has 270." in ok(client.get("/api/export/methods", headers=H))["markdown"]
    ok(client.patch("/api/session/settings/calibration", headers=H, json={"t_hot_k": 270}))
    post(client, "/calibration/run")
    post(client, "/line/run")


def test_provenance_covers_every_step(outer):
    p = json.load(open(f"{outer['folder']}/provenance.json", encoding="utf-8"))
    assert set(p["steps"]) == {"pointing", "spectra", "calibration", "line", "rotation"} and all(p["steps"].values())
    keys = {k for s in (p["steps"]["calibration"], p["steps"]["rotation"], *p["steps"]["pointing"].values(), *(x["fft"] for x in p["steps"]["spectra"].values())) for k in s["references"]}
    assert keys and keys <= set(CITATIONS)
    assert all(k in CITATIONS for m in METHODS.values() for k in m.citations)


def test_only_exports_can_be_opened(client, outer, monkeypatch, root):
    seen = []
    monkeypatch.setattr("h1explorer.server.routes.export.open_folder", seen.append)
    post(client, "/export/open", {"folder": outer["folder"]})
    assert str(seen[0]) == outer["folder"] or seen[0].samefile(outer["folder"])
    for bad in (str(root), outer["folder"] + "/../../..", outer["folder"] + "/nope"):
        assert client.post("/api/export/open", headers=H, json={"folder": bad}).status_code == 404
    assert len(seen) == 1


def test_a_cancelled_export_leaves_nothing(client, tmp_path):
    stop = threading.Event()
    data = exporting.collect(client.app.state.hi)
    with pytest.raises(Cancelled):
        write_export(data, ["summary", "sky_map"], tmp_path, lambda f, m: stop.set(), stop)
    assert not list(tmp_path.iterdir())


def test_same_session_on_another_machine_gives_identical_tables(client, outer, root):
    s = client.app.state.hi.store.session
    moved = root / "another drive" / "RotationCurve"
    moved.parent.mkdir()
    old = root / "H1 Explorer" / demo.FOLDER
    assert str(old) == s.data_dir
    old.rename(moved)
    c = TestClient(create_app("tok", workspace=root / "second"))
    v = post(c, "/session/open", {"path": f"{outer['folder']}/session.json"})
    assert len(v["missing_files"]) == 8
    assert post(c, "/session/relink", {"data_dir": str(root)})["still_missing"]                           # wrong folder: nothing changes
    v = post(c, "/session/relink", {"data_dir": str(moved)})
    assert v["still_missing"] == [] == v["missing_files"]
    process(c)
    post(c, "/rotation/run", v["session"]["results_index"]["rotation"])                                      # the method and pointings are in the session
    again = export(c, TABLES)
    for name in ("summary.csv", "rotation_points.csv", "outer_objects.csv"):
        assert open(f"{again['folder']}/{name}", "rb").read() == open(f"{outer['folder']}/{name}", "rb").read()


def test_the_network_guard_works():
    with socket.socket() as s, pytest.raises(AssertionError, match="network access"):
        s.connect(("192.0.2.1", 80))
