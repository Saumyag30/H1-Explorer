"""Session scan (spec 01 section 5): header-only discovery of files, roles and flags."""

from __future__ import annotations

import hashlib
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from h1explorer.core.flags import make_flag
from h1explorer.core.io.base import IQReader
from h1explorer.core.io.filename import parse_name
from h1explorer.core.io.profile import InstrumentProfile
from h1explorer.core.io.sdriq import SdriqReader
from h1explorer.core.models import FileEntry, Flag

READERS: dict[str, IQReader] = {"sdriq": SdriqReader()}

MIN_DURATION_S = 20.0          # SHORT_FILE threshold (spec 01 section 5)
TIME_MISMATCH_S = 2.0          # header vs file-name time (spec 01 section 3)
CAL_FAR_S = 30 * 60.0          # CAL_FAR_IN_TIME (spec 00 section 7)


def _t(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def file_id(path: Path) -> str:
    """Stable id from (absolute path, size, mtime_ns) (spec 07 section 3)."""
    st = path.stat()
    key = f"{path.resolve()}|{st.st_size}|{st.st_mtime_ns}"
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def _known_extensions() -> set[str]:
    return {e for r in READERS.values() for e in r.extensions}


def scan_folder(data_dir: str | Path, profile: InstrumentProfile, recursive: bool = False,
                min_duration_s: float = MIN_DURATION_S,
                skipped: list[tuple[Path, str]] | None = None) -> list[FileEntry]:
    """Describe every readable IQ file in `data_dir` using headers only.

    Files that cannot be read are appended to `skipped` as (path, reason) when given.
    Symlinks are not followed. Sorted by file name.
    """
    root = Path(data_dir)
    exts = _known_extensions()
    walker = root.rglob("*") if recursive else root.iterdir()
    paths = sorted(p for p in walker if p.is_file() and not p.is_symlink() and p.suffix.lower() in exts)
    entries: list[FileEntry] = []
    patterns = profile.filenames.patterns
    for p in paths:
        reader = next((r for r in READERS.values() if p.suffix.lower() in r.extensions and r.sniff(p)), None)
        if reader is None:
            if skipped is not None:
                skipped.append((p, "no reader recognised the file"))
            continue
        try:
            hdr = reader.read_header(p)
        except ValueError as e:
            if skipped is not None:
                skipped.append((p, str(e)))
            continue
        fid = file_id(p)
        flags: list[Flag] = []
        nf = parse_name(p, patterns)
        role, alt, az = "unknown", None, None
        if nf is None:
            flags.append(make_flag("NAME_UNPARSED", f"{p.name}: no file-name pattern matched", target=fid))
            name_fields: dict = {}
        else:
            name_fields = nf
            role, alt, az = nf["role"], nf["alt"], nf["az"]
            if nf["el_rule_applied"]:
                flags.append(make_flag(
                    "ELEVATION_OVER_90_APPLIED",
                    f"elevation {nf['el_raw']:g} deg in the name, so altitude = {alt:g} deg, azimuth {az:g} deg is the facing direction",
                    target=fid, data={"el_raw": nf["el_raw"], "alt": alt}))
            dt = abs((_t(hdr.start_time) - _t(nf["name_time"])).total_seconds())
            if dt > TIME_MISMATCH_S:
                flags.append(make_flag("TIME_MISMATCH", f"header and file-name times differ by {dt:.1f} s",
                                       target=fid, data={"seconds": dt}))
        if hdr.crc_ok is False:
            flags.append(make_flag("CRC_FAIL", f"{p.name}: header CRC mismatch", target=fid))
        extra = getattr(reader, "truncated_bytes", lambda *_: 0)(p, hdr)
        if extra:
            flags.append(make_flag("TRUNCATED_FILE", f"{extra} bytes after the last whole sample", target=fid,
                                   data={"bytes": extra}))
        if hdr.duration_s < min_duration_s:
            flags.append(make_flag("SHORT_FILE", f"only {hdr.duration_s:.1f} s (minimum {min_duration_s:g} s)",
                                   target=fid, data={"duration_s": hdr.duration_s}))
        entries.append(FileEntry(id=fid, path=str(p), reader=reader.name, header=hdr, name_fields=name_fields,
                                 role=role, alt_deg=alt, az_deg=az, flags=flags))

    _flag_differing_setup(entries)
    return entries


def _flag_differing_setup(entries: list[FileEntry]) -> None:
    """CENTER_FREQ_DIFFERS / SAMPLE_RATE_DIFFERS against the most common value among sky files
    (all files when there is no sky file)."""
    ref = [e for e in entries if e.role == "sky"] or entries
    if not ref:
        return
    fc0 = Counter(e.header.center_freq for e in ref).most_common(1)[0][0]
    sr0 = Counter(e.header.sample_rate for e in ref).most_common(1)[0][0]
    for e in entries:
        if e.header.center_freq != fc0:
            e.flags.append(make_flag(
                "CENTER_FREQ_DIFFERS",
                f"centre frequency {e.header.center_freq / 1e6:.6f} MHz, most sky files use {fc0 / 1e6:.6f} MHz",
                target=e.id, data={"center_freq": e.header.center_freq, "reference": fc0}))
        if e.header.sample_rate != sr0:
            e.flags.append(make_flag(
                "SAMPLE_RATE_DIFFERS",
                f"sample rate {e.header.sample_rate / 1e6:.4f} MS/s, most sky files use {sr0 / 1e6:.4f} MS/s",
                target=e.id, data={"sample_rate": e.header.sample_rate, "reference": sr0}))


def group_by_prefix(entries: list[FileEntry]) -> dict[str, list[FileEntry]]:
    """Group by file-name prefix (e.g. Observation2, Observation3); unparsed names go under ''."""
    out: dict[str, list[FileEntry]] = {}
    for e in entries:
        out.setdefault(e.name_fields.get("prefix", ""), []).append(e)
    return out


@dataclass
class CalSelection:
    hot_id: str | None
    cold_id: str | None
    hot_candidates: list[str] = field(default_factory=list)
    cold_candidates: list[str] = field(default_factory=list)
    flags: list[Flag] = field(default_factory=list)


def select_calibrators(entries: list[FileEntry]) -> CalSelection:
    """Default hot/cold choice: the candidate whose start is closest to the middle of the sky files
    (from the earliest sky start to the latest sky end). All candidates are returned for the UI.

    Flags: NO_HOT, NO_COLD, MULTIPLE_HOT, MULTIPLE_COLD (session level) and CAL_FAR_IN_TIME
    (selected file more than 30 min from every sky file's recording interval).
    """
    sky = [e for e in entries if e.role == "sky"]
    hots = [e for e in entries if e.role == "hot"]
    colds = [e for e in entries if e.role == "cold"]
    sel = CalSelection(None, None, [e.id for e in hots], [e.id for e in colds])

    def end(e: FileEntry) -> datetime:
        from datetime import timedelta
        return _t(e.header.start_time) + timedelta(seconds=e.header.duration_s)

    mid = None
    if sky:
        t0 = min(_t(e.header.start_time) for e in sky)
        t1 = max(end(e) for e in sky)
        mid = t0 + (t1 - t0) / 2

    def pick(c: list[FileEntry]) -> FileEntry | None:
        if not c:
            return None
        if mid is None:
            return c[0]
        return min(c, key=lambda e: abs((_t(e.header.start_time) - mid).total_seconds()))

    for label, cands, none_code, multi_code in (("hot", hots, "NO_HOT", "MULTIPLE_HOT"),
                                                ("cold", colds, "NO_COLD", "MULTIPLE_COLD")):
        chosen = pick(cands)
        if chosen is None:
            sel.flags.append(make_flag(none_code, f"no {label} calibration file among the {len(entries)} files"))
            continue
        setattr(sel, f"{label}_id", chosen.id)
        if len(cands) > 1:
            sel.flags.append(make_flag(multi_code, f"{len(cands)} {label} files; using {Path(chosen.path).name}",
                                       target=chosen.id, data={"candidates": [c.id for c in cands]}))
        if sky:
            cs, ce = _t(chosen.header.start_time), end(chosen)
            gap = min(max(0.0, (_t(s.header.start_time) - ce).total_seconds(),
                          (cs - end(s)).total_seconds()) for s in sky)
            if gap > CAL_FAR_S:
                sel.flags.append(make_flag(
                    "CAL_FAR_IN_TIME", f"{label} file is {gap / 60:.0f} min from the nearest sky file",
                    target=chosen.id, data={"gap_s": gap}))
    return sel
