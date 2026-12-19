"""`h1explorer` / `python -m h1explorer`: start the local server and open the browser (spec 08 section 1)."""

from __future__ import annotations

import argparse
import multiprocessing
import secrets
import socket
import threading
import webbrowser
from importlib import resources
from pathlib import Path

LOOPBACK = "127.0.0.1"


def free_port() -> int:
    with socket.socket() as s:
        s.bind((LOOPBACK, 0))
        return s.getsockname()[1]


def run_server(host: str, port: int, token: str, web_dir: Path | None) -> None:
    import uvicorn

    from h1explorer.server.app import create_app

    if host != LOOPBACK:
        raise ValueError(f"the server only binds to {LOOPBACK} (got {host!r}); your data stays on this machine")
    uvicorn.run(create_app(token, web_dir), host=host, port=port, log_level="warning")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="h1explorer", description="H1 Explorer: 21 cm H I analysis")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--port", type=int, default=0, help="default: a free port")
    args = ap.parse_args(argv)
    port = args.port or free_port()
    token = secrets.token_urlsafe(24)
    web = Path(str(resources.files("h1explorer") / "web"))
    url = f"http://{LOOPBACK}:{port}/?token={token}"
    print(f"H1 Explorer running at {url}\nPress Ctrl+C to stop.")
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, args=[url]).start()
    run_server(LOOPBACK, port, token, web)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
