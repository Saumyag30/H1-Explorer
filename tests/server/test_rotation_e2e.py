"""M3 acceptance: a synthetic recording with a known terminal velocity goes through the whole app, from .sdriq to Theta.

The recordings are those of hi_rotation_curve/tests/synthetic_test.py: T_rx = 60 K, a 40 K plateau whose upper edge is an
erfc of width 7 km/s at v_LSR = +60 km/s, a rippled bandpass, a DC offset, an RFI burst, and a cold field with its own H I."""

import numpy as np
import pytest
from fastapi.testclient import TestClient
from scipy.special import erfc

from h1explorer.core.line import velocity_axis
from h1explorer.server.app import create_app
from tests.server.test_processing_api import H, ms, vcorr, wait
from tests.synth import write_synthetic_sky

V_EDGE = 60.0
SKY = [(74, 10, "2026-10-27T13:20:44", True), (82, 343, "2026-10-27T13:59:49", False)]
OUTER = (55, 20, "2026-10-27T15:30:00")            # l = 121, b = -1.4: a Perseus-like component at -45 km/s


def profile(vc):
    def t(f):
        v = velocity_axis(f, vc)
        return 40 * 0.5 * erfc((v - V_EDGE) / (np.sqrt(2) * 7)) * 0.5 * erfc(-(v + 80) / (np.sqrt(2) * 10)) + 8.0
    return t


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    d = tmp_path_factory.mktemp("rot")

    def write(alt, az, t, tag, prof, seed, rfi=False):
        write_synthetic_sky(d / f"Observation9_{alt}deg_{az}degNorth_{tag}.{t.replace(':', '_')}_000.sdriq", ms(t), prof, dur=4.0, t_rx=60.0, seed=seed, rfi=rfi)

    for i, (alt, az, t, rfi) in enumerate(SKY):
        write(alt, az, t, f"s{i}", profile(vcorr(alt, az, t)), i + 1, rfi)
    vo = vcorr(*OUTER)
    write(*OUTER, "outer", lambda f: 10 + sum(a * np.exp(-0.5 * ((velocity_axis(f, vo) - v0) / s) ** 2) for a, v0, s in ((30, 0, 7), (20, -45, 9))), 7)
    vc = vcorr(55, 129, "2026-10-27T14:06:56")
    write(55, 129, "2026-10-27T14:06:56", "COLD_cal", lambda f: 15.0 + 3.0 * np.exp(-0.5 * (velocity_axis(f, vc) / 8) ** 2), 3)
    write(55, 129, "2026-10-27T14:09:21", "HOTCAL", lambda f: 270.0 + 0 * f, 4)
    c = TestClient(create_app("tok"))
    assert c.post("/api/session/new", headers=H, json=dict(data_dir=str(d), workspace_dir=str(tmp_path_factory.mktemp("ws")))).status_code == 200
    assert c.post("/api/pointing/run", headers=H).status_code == 200
    assert c.post("/api/rotation/run", headers=H, json={"method": "tangent_erfc"}).status_code == 409       # no line yet
    wait(c, c.post("/api/spectra/run", headers=H, json={}).json())
    assert c.post("/api/calibration/run", headers=H).status_code == 200
    # The true edge (+60 km/s) is far above what the sky has at these longitudes, so the emission range must be widened for it.
    assert c.patch("/api/session/settings/line", headers=H, json={"emission_vrange_kms": [-150, 200]}).status_code == 200
    assert c.post("/api/line/run", headers=H, json={}).status_code == 200
    return c


def run(c, method, **kw):
    r = c.post("/api/rotation/run", headers=H, json={"method": method, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_terminal_velocity_is_recovered(client):
    pts = run(client, "tangent_erfc")["points"]
    assert len(pts) == 2
    for p in pts:
        s = abs(np.sin(np.radians(p["l_deg"])))
        assert p["v_kms"] == pytest.approx(V_EDGE, abs=1.0)              # the original script allowed 2 km/s
        assert p["r_kpc"] == pytest.approx(8.5 * s, abs=1e-6) and p["theta_kms"] == pytest.approx(V_EDGE + 220 * s, abs=1.0)
    for p in run(client, "tangent_threshold")["points"]:
        assert 66 < p["v_kms"] < 76                                      # beyond the true edge, as documented


def test_outer_point_from_a_known_component(client):
    r = run(client, "outer_tracers")
    assert r["points"] and {p["tracer"] for p in r["points"]} == {"maser", "stellar"}
    for p in r["points"]:
        assert p["v_kms"] == pytest.approx(-45, abs=1.0) and 9 < p["r_kpc"] < 11.5
    assert sum("skipped" in d for d in r["details"].values()) == 2


def test_settings_constants_and_staleness(client):
    a = {p["file_id"]: p for p in run(client, "tangent_erfc")["points"]}
    p = client.patch("/api/session/settings/rotation", headers=H, json={"constants": "reid19"}).json()
    assert p["stale"] == ["export", "rotation"] and client.get("/api/rotation", headers=H).json()["stale"] is True
    r = run(client, "tangent_erfc")
    assert r["constants"] == dict(key="reid19", r0_kpc=8.15, v0_kms=236.0, lsr_peculiar_kms=0.0)
    for q in r["points"]:
        assert q["theta_kms"] - a[q["file_id"]]["theta_kms"] == pytest.approx(16 * abs(np.sin(np.radians(q["l_deg"]))), abs=1e-6)
    assert client.patch("/api/session/settings/tangent", headers=H, json={"threshold_sigma": 3}).json()["stale"] == ["export", "rotation"]
    assert "line" in client.patch("/api/session/settings/components", headers=H, json={"max_components": 4}).json()["stale"]
    assert client.post("/api/line/run", headers=H, json={}).status_code == 200
    assert client.get("/api/rotation", headers=H).status_code == 404                  # a new line result removes the old curve
    m = client.get("/api/rotation/methods?l=120", headers=H).json()
    assert {x["key"]: x["valid"] for x in m["methods"]} == dict(tangent_erfc=False, tangent_threshold=False, outer_tracers=True)
    assert {c["key"] for c in m["curves"]} == {"clemens85", "clemens85_10", "eilers19", "reid19"}
    eff = client.get("/api/session", headers=H).json()["settings_effective"]
    assert eff["tangent"]["pointing_error_deg"] == 2.0 and eff["rotation"]["constants"] == "reid19"
