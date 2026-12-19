from __future__ import annotations

import os
import string
from pathlib import Path

import numpy as np
from astropy import units as u
from astropy.coordinates import CartesianRepresentation, SkyCoord
from fastapi import APIRouter, Query, Request

from h1explorer import __version__
from h1explorer.core.constants import GALACTIC_CONSTANTS, GALACTIC_CONSTANT_SOURCES
from h1explorer.core.coords import iers_last_mjd
from h1explorer.core.io.profile import bundled_profiles, load_profile
from h1explorer.core.io.scan import READERS
from h1explorer.server.deps import ApiError

router = APIRouter()


def galactic_to_icrs_matrix() -> list[list[float]]:
    """3x3 rotation taking Galactic unit vectors to ICRS (columns = images of the Galactic axes);
    served so the front end never hardcodes it (spec 11 section 5)."""
    cols = []
    for v in np.eye(3):
        c = SkyCoord(CartesianRepresentation(*v), frame="galactic").icrs
        cols.append(c.cartesian.xyz.value)
    return np.array(cols).T.tolist()


@router.get("/health")
def health():
    return {"version": __version__, "offline": True, "iers_last_mjd": iers_last_mjd(),
            "galactic_to_icrs": galactic_to_icrs_matrix(), "readers": sorted(READERS),
            "constants": [{"key": k, "r0_kpc": v[0], "v0_kms": v[1], "source": GALACTIC_CONSTANT_SOURCES[k]}
                          for k, v in GALACTIC_CONSTANTS.items()]}


@router.get("/profiles")
def profiles():
    return [{"key": k, "name": load_profile(p).profile.name, "bundled": True} for k, p in bundled_profiles().items()]


@router.get("/profiles/{key}")
def profile(key: str):
    ps = bundled_profiles()
    if key not in ps:
        raise ApiError(404, "PROFILE_NOT_FOUND", f"no profile {key!r}")
    return load_profile(ps[key]).model_dump()


@router.get("/fs/list")
def fs_list(path: str = Query("", description="folder to list; empty lists drives (Windows) or /")):
    """Folder browser for choosing data. Directories and files with a known extension only."""
    if not path:
        if os.name == "nt":
            drives = [f"{d}:\\" for d in string.ascii_uppercase if Path(f"{d}:\\").exists()]
            return {"path": "", "parent": None, "dirs": [{"name": d, "path": d} for d in drives], "files": []}
        path = "/"
    p = Path(path)
    if not p.is_dir():
        raise ApiError(404, "NOT_A_FOLDER", f"not a folder: {path}")
    exts = {e for r in READERS.values() for e in r.extensions}
    dirs, files = [], []
    try:
        for c in sorted(p.iterdir(), key=lambda x: x.name.lower()):
            try:
                if c.is_symlink():
                    continue
                if c.is_dir():
                    dirs.append({"name": c.name, "path": str(c)})
                elif c.suffix.lower() in exts:
                    files.append({"name": c.name, "path": str(c), "size": c.stat().st_size})
            except OSError:
                continue
    except PermissionError:
        raise ApiError(403, "PERMISSION_DENIED", f"cannot read {path}")
    parent = str(p.parent) if p.parent != p else None
    return {"path": str(p), "parent": parent, "dirs": dirs, "files": files}
