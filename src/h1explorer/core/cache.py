"""On-disk cache (spec 07 section 3).

Layout: <workspace>/cache/<step>/<key>.npz plus <key>.json (provenance and the settings used).
Key = sha256 of (step, app major.minor, input content keys, the settings subset that step declares).
A file's content key is (absolute path, size, mtime_ns): hashing gigabytes would be too slow.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from h1explorer import __version__
from h1explorer.core.models import Provenance


def file_content_key(path: str | Path) -> str:
    p = Path(path)
    st = p.stat()
    return f"{p.resolve()}|{st.st_size}|{st.st_mtime_ns}"


def make_key(step: str, inputs: list[str], settings: dict[str, Any]) -> str:
    major_minor = ".".join(__version__.split(".")[:2])
    blob = json.dumps({"step": step, "app": major_minor, "inputs": inputs, "settings": settings},
                      sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:32]


class Cache:
    def __init__(self, workspace: str | Path) -> None:
        self.root = Path(workspace) / "cache"

    def _paths(self, step: str, key: str) -> tuple[Path, Path]:
        d = self.root / step
        return d / f"{key}.npz", d / f"{key}.json"

    def load(self, step: str, key: str) -> dict[str, np.ndarray] | None:
        npz, _ = self._paths(step, key)
        if not npz.exists():
            return None
        try:
            with np.load(npz) as z:
                return {k: z[k] for k in z.files}
        except (OSError, ValueError):
            return None            # a half-written or corrupt entry counts as a miss

    def save(self, step: str, key: str, arrays: dict[str, np.ndarray], provenance: Provenance | None = None) -> None:
        npz, meta = self._paths(step, key)
        npz.parent.mkdir(parents=True, exist_ok=True)
        tmp = npz.with_name(npz.stem + ".tmp.npz")
        np.savez(tmp, **arrays)
        tmp.replace(npz)                                  # atomic: never leave a partial entry
        meta.write_text(provenance.model_dump_json(indent=1) if provenance else "{}", encoding="utf-8")

    def provenance(self, step: str, key: str) -> dict | None:
        _, meta = self._paths(step, key)
        return json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else None

    def size_bytes(self, step: str | None = None) -> int:
        base = self.root / step if step else self.root
        return sum(p.stat().st_size for p in base.rglob("*") if p.is_file()) if base.exists() else 0

    def clear(self, step: str | None = None) -> int:
        """Delete cached entries (all, or one step). Returns the number of files removed."""
        base = self.root / step if step else self.root
        n = 0
        if base.exists():
            for p in sorted(base.rglob("*"), reverse=True):
                if p.is_file():
                    p.unlink(); n += 1
                else:
                    p.rmdir()
        return n
