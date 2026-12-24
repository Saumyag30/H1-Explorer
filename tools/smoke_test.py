"""Checks an installed H1 Explorer from outside, with the standard library only: start it, make the demo data, run every step
and export. Used by CI on the wheel; also useful after installing by hand:

    python tools/smoke_test.py PATH_TO_H1EXPLORER_COMMAND [WORK_FOLDER]
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


def main(command: str, work: Path) -> None:
    data, workspace = work / "RadioAstronomy Observations" / "Demo", work / "H1 Explorer" / "sessions"
    subprocess.run([command, "demo", str(data)], check=True)
    app = subprocess.Popen([command, "--no-browser", "--workspace", str(workspace), "--data", str(data)], stdout=subprocess.PIPE, text=True)
    try:
        url = app.stdout.readline().split()[-1]
        base, token = url.split("/?")[0], parse_qs(urlsplit(url).query)["token"][0]
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        def call(path: str, body: dict | None = None):
            req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(), headers={"X-HI-Token": token, "Content-Type": "application/json"})
            with opener.open(req, timeout=120) as r:
                return r.read()

        def api(path: str, body: dict | None = None):
            return json.loads(call("/api" + path, body))

        def job(path: str, body: dict):
            j = api(path, body)
            while j["state"] in ("queued", "running"):
                time.sleep(0.2)
                j = api(f"/jobs/{j['id']}")
            assert j["state"] == "done", j["error"]
            return j["result"]

        for _ in range(150):
            try:
                health = api("/health")
                break
            except OSError:
                assert app.poll() is None, "the app stopped"
                time.sleep(0.2)
        else:
            raise AssertionError("the app did not answer within 30 s")
        page = call("/").decode()
        assert "<div id=\"root\">" in page and "/assets/" in page, "the wheel has no front end"
        assert len(call("/sky/hi4pi.png")) > 1_000_000 and Path(health["data_dir"]) == data.resolve()
        api("/session/new", {"data_dir": str(data), "name": "Smoke test"})
        api("/pointing/run", {})
        job("/spectra/run", {})
        api("/calibration/run", {})
        api("/line/run", {})
        points = api("/rotation/run", {"method": "tangent_erfc"})["points"]
        assert len(points) == 3 and all(abs(p["v_kms"] - 60) < 1 for p in points), points
        outputs = [o["key"] for o in api("/export")["outputs"] if not o["missing"]]
        result = job("/export", {"outputs": outputs})
        assert Path(result["folder"]).is_relative_to(workspace.resolve()) and "rotation_curve.png" in result["files"]
        print(f"H1 Explorer {health['version']} works: {len(result['files'])} files in {result['folder']}")
    finally:
        app.terminate()
        app.wait(20)


if __name__ == "__main__":
    if len(sys.argv) > 2:
        main(sys.argv[1], Path(sys.argv[2]))
    else:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            main(sys.argv[1], Path(d))
