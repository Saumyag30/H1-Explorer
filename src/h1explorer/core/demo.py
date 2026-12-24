"""Artificial recordings with known answers (spec 13 section 2), written as .sdriq files the app reads like any other.

The signal model joins those of hi_rotation_curve/tests/synthetic_test.py (bandpass, 60 K receiver, DC offset, burst,
terminal edge at +60 km/s) and observation3/tests/make_synthetic_obs3.py (components at 0, -50, -95 km/s, ripple near
+810 kHz). Nothing here is an observation, and the same edge at every inner longitude is not how the Galaxy rotates.
"""

from __future__ import annotations

import shutil
import struct
import threading
import zlib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import astropy.units as u
import numpy as np
from scipy import fft
from scipy.special import erfc

from h1explorer.core.coords import pointing_to_sky, site_location, to_time
from h1explorer.core.io.profile import default_profile
from h1explorer.core.line import velocity_axis
from h1explorer.core.lsr import lsr_correction
from h1explorer.core.models import Session
from h1explorer.core.spectra import Cancelled

FS, FC, DURATION_S = 2_400_000, 1_420_000_000, 4.0
T_RX_K, T_HOT_K, T_COLD_K = 60.0, 270.0, 15.0
V_EDGE_KMS, EDGE_WIDTH_KMS, PLATEAU_K = 60.0, 7.0, 40.0
COMPONENTS = ((35.0, 0.0, 9.0), (12.0, -50.0, 8.0), (5.0, -95.0, 10.0))      # K, km/s, sigma in km/s
BLOCK = 2 ** 20
N_BLOCKS = int(DURATION_S * FS) // BLOCK
COUNTS = 60.0                               # scale from the model to 16-bit counts, the same for every file
DC_OFFSET = 300 + 200j
HEADER = struct.Struct("<IQQII")
FILE_BYTES = HEADER.size + 4 + 4 * BLOCK * N_BLOCKS
FOLDER = "H1 Explorer demo"
ANSWERS = "demo_answers.txt"


@dataclass(frozen=True)
class Recording:
    alt: int
    az: int
    time: str
    kind: str               # inner | outer | cold | hot
    burst: bool = False

    @property
    def name(self) -> str:
        tag = {"cold": "COLD_cal", "hot": "HOTCAL"}.get(self.kind, self.kind)
        return f"Demo_{self.alt}deg_{self.az}degNorth_{tag}.{self.time.replace(':', '_')}_000.sdriq"


RECORDINGS = (
    Recording(59, 224, "2026-10-27T13:02:00", "inner"), Recording(65, 229, "2026-10-27T13:07:00", "inner", burst=True),
    Recording(71, 237, "2026-10-27T13:12:00", "inner"), Recording(57, 25, "2026-10-27T13:20:00", "outer"),
    Recording(43, 30, "2026-10-27T13:26:00", "outer"), Recording(32, 34, "2026-10-27T13:50:00", "outer"),
    Recording(55, 129, "2026-10-27T14:06:56", "cold"), Recording(55, 129, "2026-10-27T14:09:21", "hot"))


def is_demo(session: Session) -> bool:
    """True when any recording in use is one of the artificial ones, so that exports can say so."""
    names = {r.name for r in RECORDINGS}
    return any(e.role != "excluded" and e.path.replace("\\", "/").rsplit("/", 1)[-1] in names for e in session.files)


def _bandpass(f_off: np.ndarray) -> np.ndarray:
    """Rippled, sloping band with a filter roll-off, times a fine ripple around +810 kHz."""
    x = f_off / (FS / 2)
    band = (1 + 0.25 * np.cos(2 * np.pi * 3.3 * x) + 0.1 * x) * 0.5 * (1 - np.tanh((np.abs(x) - 0.9) / 0.03))
    return band * (1 + 0.08 * np.cos(2 * np.pi * (f_off - 810e3) / 9e3) * np.exp(-0.5 * ((f_off - 810e3) / 40e3) ** 2))


def _brightness(r: Recording, f: np.ndarray) -> np.ndarray:
    """Antenna temperature without the receiver, K, at absolute frequency f."""
    if r.kind == "hot":
        return np.full_like(f, T_HOT_K)
    p = default_profile().site
    loc = site_location(p.lat_deg, p.lon_deg, p.height_m)
    mid = to_time(r.time) + 0.5 * N_BLOCKS * BLOCK / FS * u.s
    v = velocity_axis(f, lsr_correction(pointing_to_sky(r.alt, r.az, mid, loc), mid, loc).total_kms)
    if r.kind == "cold":
        return T_COLD_K + 3.0 * np.exp(-0.5 * (v / 8.0) ** 2)
    if r.kind == "outer":
        return 5.0 + sum(a * np.exp(-0.5 * ((v - v0) / s) ** 2) for a, v0, s in COMPONENTS)
    return 8.0 + PLATEAU_K * 0.5 * erfc((v - V_EDGE_KMS) / (np.sqrt(2) * EDGE_WIDTH_KMS)) * 0.5 * erfc(-(v + 80.0) / (np.sqrt(2) * 10.0))


def _write(path: Path, r: Recording, seed: int, tick: Callable[[], None]) -> None:
    rng = np.random.default_rng(seed)
    f_off = np.fft.fftfreq(BLOCK, 1 / FS)
    amp = (np.sqrt(_bandpass(f_off) * (T_RX_K + _brightness(r, FC + f_off)) * BLOCK) * COUNTS / np.sqrt(2)).astype(np.float32)
    ms = int(datetime.fromisoformat(r.time).replace(tzinfo=timezone.utc).timestamp() * 1000)
    head = HEADER.pack(FS, FC, ms, 16, 0)
    part = path.with_suffix(".part")                              # a stopped run never leaves a file that looks complete
    try:
        with open(part, "wb") as fh:
            fh.write(head + struct.pack("<I", zlib.crc32(head) & 0xFFFFFFFF))
            for i in range(N_BLOCKS):
                tick()
                w = rng.standard_normal(2 * BLOCK, dtype=np.float32).view(np.complex64)
                x = fft.ifft(w * amp, workers=2) + np.complex64(DC_OFFSET)
                if r.burst and i == 3:
                    x[1000:60000] *= 30
                fh.write(np.clip(np.round(x.view(np.float32)), -32768, 32767).astype("<i2").tobytes())
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)


def answers() -> str:
    comps = ", ".join(f"{v:+g}" for _, v, _ in COMPONENTS)
    return "\n".join([
        "H1 Explorer demo data", "", "These recordings are computer-generated. They are not observations.", "",
        "What went in:",
        f"- 'inner' files: a hydrogen plateau of {PLATEAU_K:g} K whose upper edge is at v_LSR = {V_EDGE_KMS:+g} km/s, {EDGE_WIDTH_KMS:g} km/s wide",
        f"- 'outer' files: Gaussian components at v_LSR = {comps} km/s, with peaks of {', '.join(f'{a:g}' for a, _, _ in COMPONENTS)} K and widths (sigma) of {', '.join(f'{s:g}' for _, _, s in COMPONENTS)} km/s",
        f"- receiver temperature {T_RX_K:g} K, hot load {T_HOT_K:g} K, cold sky {T_COLD_K:g} K with 3 K of local hydrogen",
        "- a constant (DC) offset, so a spike at the centre frequency",
        f"- a strong burst of interference in {next(r.name for r in RECORDINGS if r.burst)}",
        "- a ripple around +810 kHz from the centre, near -85 km/s, which disturbs the faint component at -95 km/s", "",
        "What the app should find:",
        f"- 'Tangent point, fitted edge': a terminal velocity near {V_EDGE_KMS:+g} km/s in every inner file",
        "- 'Outer Galaxy': components near 0 and -50 km/s in every outer file",
        "The real Galaxy does not have the same terminal velocity at every longitude, so these points do not follow a published curve.", ""])


def write_demo(folder: str | Path, progress: Callable[[float, str], None] | None = None, cancel: threading.Event | None = None) -> Path:
    """Write the eight recordings and their answers into `folder` (made if needed). Files already there in full are kept."""
    root = Path(folder)
    root.mkdir(parents=True, exist_ok=True)
    todo = [(i, r) for i, r in enumerate(RECORDINGS) if not ((root / r.name).is_file() and (root / r.name).stat().st_size == FILE_BYTES)]
    need = len(todo) * FILE_BYTES
    if shutil.disk_usage(root).free < need + 100_000_000:
        raise OSError(f"the demo needs {need / 1e6:.0f} MB of free space in {root}")
    (root / ANSWERS).write_text(answers(), encoding="utf-8")
    done = 0

    def tick() -> None:
        nonlocal done
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        if progress:
            progress(done / (len(todo) * N_BLOCKS), f"Making demo recordings, {done // N_BLOCKS + 1} of {len(todo)}")
        done += 1

    for i, r in todo:
        _write(root / r.name, r, i + 1, tick)
    return root
