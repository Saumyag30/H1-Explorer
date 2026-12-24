"""Session store (spec 07 section 4): session.json with 20 kept versions, undo and redo.

Deviation from the spec: the session is written after every change instead of debounced by 1 s
(the file is small; debouncing belongs in the UI client).
"""

from __future__ import annotations

import json
import re
from pathlib import Path, PurePath, PureWindowsPath
from typing import Any

from h1explorer import __version__
from h1explorer.core.constants import GALACTIC_CONSTANTS
from h1explorer.core.io.profile import InstrumentProfile, default_profile
from h1explorer.core.io.scan import READERS, scan_folder, select_calibrators
from h1explorer.core.models import FileEntry, Session

SCHEMA_VERSION = 1
KEEP_VERSIONS = 20
HISTORY = 50


def default_root() -> Path:
    return Path.home() / "Documents" / "H1Explorer" / "sessions"


def safe_name(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .") or "session"


class SessionStore:
    def __init__(self, root: str | Path | None = None) -> None:
        self.root = Path(root) if root else default_root()      # new sessions get a folder in here
        self.session: Session | None = None
        self._undo: list[str] = []
        self._redo: list[str] = []

    # --- creation ---------------------------------------------------------
    def new(self, data_dir: str | Path, *, name: str | None = None, workspace_dir: str | Path | None = None,
            profile: InstrumentProfile | None = None, prefix: str | None = None,
            constants: str = "clemens85") -> list[tuple[Path, str]]:
        """Scan `data_dir` and create a session. Returns the files that could not be read."""
        if constants not in GALACTIC_CONSTANTS:
            raise ValueError(f"unknown constants set {constants!r}")
        data = Path(data_dir)
        if not data.is_dir():
            raise FileNotFoundError(f"data folder not found: {data}")
        profile = profile or default_profile()
        skipped: list[tuple[Path, str]] = []
        files = scan_folder(data, profile, skipped=skipped)
        if prefix:
            for e in files:
                if e.name_fields.get("prefix") != prefix:
                    e.role = "excluded"
                    e.user_overrides["role"] = "excluded"
                    e.user_overrides["reason"] = f"not in session prefix {prefix}"
        name = safe_name(name or (f"{prefix}_" if prefix else "") + (files[0].header.start_time[:10] if files else "session"))
        ws = Path(workspace_dir) if workspace_dir else self.root / name
        self.session = Session(schema_version=SCHEMA_VERSION, app_version=__version__, data_dir=str(data),
                               workspace_dir=str(ws), profile=profile.model_dump(), files=files,
                               settings={"session": {"name": name, "prefix": prefix, "constants": constants}})
        self._select_cal()
        self._undo, self._redo = [], []
        self.save()
        return skipped

    def _select_cal(self) -> None:
        s = self._need()
        sel = select_calibrators([e for e in s.files if e.role != "excluded"])
        s.settings["observations"] = {"hot_id": sel.hot_id, "cold_id": sel.cold_id,
                                      "hot_candidates": sel.hot_candidates, "cold_candidates": sel.cold_candidates,
                                      "flags": [f.model_dump() for f in sel.flags]}

    # --- access -----------------------------------------------------------
    def _need(self) -> Session:
        if self.session is None:
            raise RuntimeError("no session open")
        return self.session

    @property
    def profile(self) -> InstrumentProfile:
        return InstrumentProfile.model_validate(self._need().profile)

    def file(self, file_id: str) -> FileEntry:
        for e in self._need().files:
            if e.id == file_id:
                return e
        raise KeyError(file_id)

    @property
    def constants_key(self) -> str:
        return self._need().settings["session"]["constants"]

    # --- mutation (all go through checkpoint) --------------------------------
    def checkpoint(self) -> None:
        self._undo.append(self._need().model_dump_json())
        del self._undo[:-HISTORY]
        self._redo.clear()

    def update_settings(self, step: str, values: dict[str, Any]) -> None:
        self.checkpoint()
        self._need().settings.setdefault(step, {}).update(values)
        self.save()

    def update_file(self, file_id: str, *, role: str | None = None, alt_deg: float | None = None,
                    az_deg: float | None = None) -> FileEntry:
        e = self.file(file_id)
        self.checkpoint()
        if role is not None:
            e.role = role                       # type: ignore[assignment]
            e.user_overrides["role"] = role
        if alt_deg is not None:
            e.alt_deg = alt_deg
            e.user_overrides["alt_deg"] = alt_deg
        if az_deg is not None:
            e.az_deg = az_deg
            e.user_overrides["az_deg"] = az_deg
        if role is not None:
            self._select_cal()
        self.save()
        return e

    def undo(self) -> bool:
        if not self._undo:
            return False
        self._redo.append(self._need().model_dump_json())
        self.session = Session.model_validate_json(self._undo.pop())
        self.save()
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        self._undo.append(self._need().model_dump_json())
        self.session = Session.model_validate_json(self._redo.pop())
        self.save()
        return True

    def remember(self, key: str, value: Any) -> None:
        """Note in the session what was last run (no undo step), so a reopened session gives the same results."""
        s = self._need()
        if s.results_index.get(key) != value:
            s.results_index[key] = value
            self.save()

    # --- persistence -----------------------------------------------------------
    @staticmethod
    def session_path(workspace: str | Path) -> Path:
        return Path(workspace) / "session.json"

    def save(self) -> Path:
        s = self._need()
        ws = Path(s.workspace_dir)
        ws.mkdir(parents=True, exist_ok=True)
        path = self.session_path(ws)
        if path.exists():
            nums = [int(m.group(1)) for p in ws.glob("session.*.json") if (m := re.fullmatch(r"session\.(\d+)\.json", p.name))]
            n = max(nums, default=0) + 1
            path.replace(ws / f"session.{n}.json")
            for old in sorted(nums)[: max(0, len(nums) + 1 - KEEP_VERSIONS)]:
                (ws / f"session.{old}.json").unlink(missing_ok=True)
        path.write_text(s.model_dump_json(indent=1), encoding="utf-8")
        return path

    def open(self, path: str | Path) -> None:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if raw.get("schema_version") != SCHEMA_VERSION:
            raise ValueError(f"unsupported session schema_version {raw.get('schema_version')!r} (this app reads {SCHEMA_VERSION})")
        self.session = Session.model_validate(raw)
        self._undo, self._redo = [], []

    def relink(self, data_dir: str | Path) -> list[str]:
        """Point the session at a folder its recordings moved to. A recording is accepted when a file of the same name has
        the same start time and length. Ids stay the same, so every setting still applies. Returns the names still missing."""
        root = Path(data_dir)
        if not root.is_dir():
            raise FileNotFoundError(f"data folder not found: {root}")
        s = self._need()
        new, missing = {}, []
        for e in s.files:
            name = PurePath(e.path).name if "\\" not in e.path else PureWindowsPath(e.path).name     # the session may come from Windows
            p = root / name
            try:
                h = READERS[e.reader].read_header(p)
                ok = (h.start_time, h.n_samples) == (e.header.start_time, e.header.n_samples)
            except (OSError, ValueError):
                ok = False
            if ok:
                new[e.id] = str(p)
            elif not Path(e.path).exists():
                missing.append(name)
        if new:
            self.checkpoint()
            for e in s.files:
                e.path = new.get(e.id, e.path)
            s.data_dir = str(root)
            self.save()
        return missing

    def missing_files(self) -> list[str]:
        """Files of the session that no longer exist (the UI offers 'relink folder')."""
        return [e.path for e in self._need().files if not Path(e.path).exists()]
