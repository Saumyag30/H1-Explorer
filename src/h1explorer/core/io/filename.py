"""File-name parser (spec 01 section 3).

Convention (azimuth from geographic north through east, confirmed by the observer):
    <Prefix>_<elev>deg_<az>degNorth_<free text>[_HOTCAL|_COLD_cal|_COLD_CAL].<YYYY-MM-DD>T<HH>_<MM>_<SS>_<mmm>.sdriq
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_PATTERN = (
    r"(?P<prefix>[^_]+)_(?P<el>\d+(?:\.\d+)?)deg_(?P<az>\d+(?:\.\d+)?)degNorth_(?P<text>.*?)\."
    r"(?P<d>\d{4}-\d\d-\d\d)T(?P<h>\d\d)_(?P<m>\d\d)_(?P<s>\d\d)_(?P<ms>\d+)\.sdriq$"
)


def role_from_text(text: str) -> str:
    """Contains "HOT" -> hot; contains "COLD" -> cold; else sky (case-insensitive)."""
    t = text.upper()
    if "HOT" in t:
        return "hot"
    if "COLD" in t:
        return "cold"
    return "sky"


def apply_elevation_rule(el: float, az: float) -> tuple[float, float, bool]:
    """Elevation above 90 means the dish went over the zenith: altitude = 180 - el and the
    azimuth in the name is the direction the horn faces. Returns (alt, az, rule_applied)."""
    if el > 90.0:
        return 180.0 - el, az, True
    return el, az, False


def parse_name(path: str | Path, patterns: list[str] | tuple[str, ...] = (DEFAULT_PATTERN,)) -> dict[str, Any] | None:
    """Try each pattern in order. Returns None when none matches.

    Result keys: prefix, el_raw, alt, az, role, text, name_time (ISO UTC, ms), pattern_index,
    el_rule_applied, groups (the raw regex groups, for the "which group gave which value" view).
    """
    name = Path(path).name
    for i, pat in enumerate(patterns):
        m = re.match(pat, name, flags=re.IGNORECASE)
        if not m:
            continue
        g = m.groupdict()
        el, az = float(g["el"]), float(g["az"])
        alt, az_used, applied = apply_elevation_rule(el, az)
        hh, mm, ss, ms = g["h"], g["m"], g["s"], g["ms"]
        dt = datetime.fromisoformat(f"{g['d']}T{hh}:{mm}:{ss}").replace(tzinfo=timezone.utc)
        name_time = dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{int(ms[:3].ljust(3, '0')):03d}Z"
        return dict(prefix=g["prefix"], el_raw=el, alt=alt, az=az_used, role=role_from_text(g["text"]),
                    text=g["text"], name_time=name_time, pattern_index=i,
                    el_rule_applied=applied, groups=g)
    return None
