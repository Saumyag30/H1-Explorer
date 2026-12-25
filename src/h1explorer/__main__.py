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

from h1explorer import __version__

LOOPBACK = "127.0.0.1"


def free_port() -> int:
    with socket.socket() as s:
        s.bind((LOOPBACK, 0))
        return s.getsockname()[1]


def run_server(host: str, port: int, token: str, web_dir: Path | None, workspace: Path | None = None, data_dir: Path | None = None) -> None:
    import uvicorn

    from h1explorer.server.app import create_app

    if host != LOOPBACK:
        raise ValueError(f"the server only binds to {LOOPBACK} (got {host!r}); your data stays on this machine")
    uvicorn.run(create_app(token, web_dir, workspace, data_dir), host=host, port=port, log_level="warning")


def make_demo(folder: Path) -> None:
    from h1explorer.core.demo import ANSWERS, write_demo

    def show(fraction: float, message: str) -> None:
        print(f"\r{message} ({100 * fraction:.0f} %)   ", end="", flush=True)

    root = write_demo(folder, show)
    print(f"\nDemo recordings are in {root}\nWhat they contain is in {ANSWERS}. Open them with: h1explorer --data \"{root}\"")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="h1explorer", description="H1 Explorer: 21 cm H I analysis. Without a command it starts the app in your browser.")
    ap.add_argument("--version", action="version", version=f"H1 Explorer {__version__}")
    ap.add_argument("--no-browser", action="store_true", help="only print the address")
    ap.add_argument("--port", type=int, default=0, help="default: a free port")
    ap.add_argument("--workspace", type=Path, help="folder for new sessions (default: Documents/H1Explorer/sessions)")
    ap.add_argument("--data", type=Path, help="folder with recordings to offer on the first screen")
    commands = ap.add_subparsers(dest="command", metavar="demo | shortcut")
    demo = commands.add_parser("demo", help="write artificial recordings with known answers (about 300 MB)")
    demo.add_argument("folder", type=Path, help="where to write them")
    commands.add_parser("shortcut", help="put an H1 Explorer icon on the Windows desktop")
    args = ap.parse_args(argv)
    if args.command == "demo":
        make_demo(args.folder)
        return
    if args.command == "shortcut":
        from h1explorer.shortcut import make_shortcut

        try:
            print(f"The icon is ready: {make_shortcut()}\nDouble-click it to start H1 Explorer.")
        except OSError as e:
            ap.error(str(e))
        return
    if args.data and not args.data.is_dir():
        ap.error(f"data folder not found: {args.data}")
    port = args.port or free_port()
    token = secrets.token_urlsafe(24)
    web = Path(str(resources.files("h1explorer") / "web"))
    url = f"http://{LOOPBACK}:{port}/?token={token}"
    print(f"H1 Explorer running at {url}\nKeep this window open. Press Ctrl+C to stop.", flush=True)
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, args=[url]).start()
    run_server(LOOPBACK, port, token, web, args.workspace and args.workspace.resolve(), args.data and args.data.resolve())


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
