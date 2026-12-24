"""Export (spec 07 section 5): tables, figures, session copy, provenance and a methods text in one new folder.

Tables hold no absolute paths and no dates of export, so the same session gives the same bytes on another machine.
Figures are drawn with matplotlib's object interface (no pyplot state), on a white page for print.
"""

from __future__ import annotations

import csv
import io
import json
import platform
import re
import shutil
import threading
from dataclasses import dataclass, field
from datetime import datetime
from importlib.metadata import version as package_version
from pathlib import Path, PureWindowsPath
from typing import Any, Callable

import numpy as np

from h1explorer import __version__
from h1explorer.core.calibration import Calibration
from h1explorer.core.citations import CITATIONS, bibtex
from h1explorer.core.demo import is_demo
from h1explorer.core.methods import MethodsText
from h1explorer.core.models import Session
from h1explorer.core.pointing import PointingResult
from h1explorer.core.rotation import REFERENCES, MethodResult, TangentSettings
from h1explorer.core.rotation.tangent import terminal_velocity_threshold, walk_edge
from h1explorer.core.spectra import Cancelled

Progress = Callable[[float, str], None]

# key, file name, what it holds; the order in the app
OUTPUTS: dict[str, tuple[str, str]] = {
    "summary": ("summary.csv", "One row per pointing: position, noise, edges, R and Θ, flags"),
    "rotation_points": ("rotation_points.csv", "The points of your last rotation curve, with errors and differences from published curves"),
    "outer_objects": ("outer_objects.csv", "One row per catalogue object used by the outer-Galaxy method"),
    "sky_map": ("sky_map", "Your beams on the Galactic plane"),
    "calibration": ("calibration", "Hot and cold spectra, and the receiver temperature"),
    "spectra": ("spectrum_*", "Every pointing: calibrated spectrum, baseline, line and components"),
    "rotation_curve": ("rotation_curve", "Your points with the published curves"),
    "session": ("session.json", "The session with every setting; opens in this app"),
    "provenance": ("provenance.json", "Function, settings, inputs and references of every result"),
    "methods": ("methods.md, references.bib", "A methods text with every setting and its source, and the reference list"),
}
FIGURES = ("sky_map", "calibration", "spectra", "rotation_curve")
PNG_DPI = 300


@dataclass
class ExportData:
    """Everything the export reads: a snapshot of the results, so later changes in the app do not mix in."""
    session: Session
    pointing: dict[str, PointingResult]
    flagged_fraction: dict[str, float]                  # file id -> fraction of cells dropped or clipped
    calibration: Calibration | None
    line: dict[str, dict[str, Any]]                     # file id -> result of the line step
    rotation: dict[str, Any] | None                     # last rotation run
    edges: MethodResult | None                          # fitted-edge tangent run over all pointings, for summary.csv
    tangent: TangentSettings
    methods: MethodsText | None
    steps_provenance: dict[str, Any] = field(default_factory=dict)
    sky_image: Path | None = None                       # H I map in plate carree (docs/sky_textures.md), optional

    def name(self, file_id: str) -> str:
        return next(file_name(e.path) for e in self.session.files if e.id == file_id)

    def sky_ids(self) -> list[str]:
        """Pointings with a line result, in the order of the session's file list."""
        return [e.id for e in self.session.files if e.role == "sky" and e.id in self.line and e.id in self.pointing]


def file_name(path: str) -> str:
    return PureWindowsPath(path).name if "\\" in path else Path(path).name


# --- tables ---------------------------------------------------------------------------------------------

def _num(x: Any, digits: int) -> str:
    if x is None or not np.isfinite(x):
        return ""
    s = f"{float(x):.{digits}f}"
    s = s.rstrip("0").rstrip(".") if "." in s else s
    return "0" if s == "-0" else s


def _csv(rows: list[dict[str, Any]], columns: list[str]) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=columns, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


SUMMARY_COLUMNS = ["name", "utc_mid", "alt", "az", "ra", "dec", "l", "b", "quadrant", "lsr_corr", "rms_K", "flagged_frac", "peak_K",
                   "v_pos_threshold", "v_neg_threshold", "v_t_erfc", "v_t_erfc_err", "edge_sigma", "R_kpc", "R_err", "theta_kms",
                   "theta_err", "tangent_used", "flags"]


def _edge(v, t, ok, level: float, s: TangentSettings) -> float:
    if s.edge_search == "from_peak":
        return walk_edge(v, t, ok, level, s.min_run)
    return terminal_velocity_threshold(v, t, ok, level, s.min_run, s.search_range_kms)


def summary_csv(d: ExportData) -> str:
    """Columns of run_analysis.py plus flags. The edges, R and Theta follow the session's tangent-point settings, whatever
    method the app shows; the fitted edge exists only where that method applies (quadrants I and IV, |b| < 10 deg)."""
    points = {p["file_id"]: p for p in d.edges.points} if d.edges else {}
    rows = []
    for fid in d.sky_ids():
        e = next(x for x in d.session.files if x.id == fid)
        p, r = d.pointing[fid], d.line[fid]
        s = p.summary
        ok = r["usable"] & np.isfinite(r["T_smooth"])
        level = d.tangent.threshold_sigma * r["rms_k"]
        fit = ((d.edges.details.get(fid) or {}).get("fit") if d.edges else None) or {}
        q = points.get(fid)
        codes = [f.code for f in [*e.flags, *p.flags]] + [f["code"] for f in r["flags"]]
        codes += [f.code for f in d.edges.flags if f.target == fid] if d.edges else []
        rows.append(dict(
            name=file_name(e.path), utc_mid=p.time_mid, alt=_num(p.alt_deg, 3), az=_num(p.az_deg, 3), ra=_num(s["ra_deg"], 3), dec=_num(s["dec_deg"], 3),
            l=_num(s["l_deg"], 2), b=_num(s["b_deg"], 2), quadrant=int(s["l_deg"] % 360 // 90) + 1, lsr_corr=_num(p.lsr["total_kms"], 2),
            rms_K=_num(r["rms_k"], 3), flagged_frac=_num(d.flagged_fraction.get(fid), 4), peak_K=_num(np.max(r["T_smooth"][ok]) if ok.any() else None, 2),
            v_pos_threshold=_num(_edge(r["v"], r["T_smooth"], ok, level, d.tangent), 2),
            v_neg_threshold=_num(-_edge(-r["v"], r["T_smooth"], ok, level, d.tangent), 2),
            v_t_erfc=_num(fit.get("v0"), 2), v_t_erfc_err=_num(fit.get("v0_err"), 2), edge_sigma=_num(fit.get("sigma"), 2),
            R_kpc=_num(q and q["r_kpc"], 3), R_err=_num(q and q["r_lo"], 3), theta_kms=_num(q and q["theta_kms"], 2), theta_err=_num(q and q["theta_lo"], 2),
            tangent_used=q is not None, flags=" ".join(dict.fromkeys(codes))))
    return _csv(rows, SUMMARY_COLUMNS)


def rotation_csv(d: ExportData) -> str:
    """Spec 06 section 9; the same columns as "Copy as CSV" in the app."""
    rot, refs = d.rotation, list(REFERENCES)
    c = rot["constants"]
    rows = [{"file": d.name(p["file_id"]), "l_deg": _num(p["l_deg"], 3), "b_deg": _num(p["b_deg"], 3), "method": p["method"], "distance_from": p["tracer"] or "",
             "objects": " ".join(o["name"] for o in p["objects"]), "v_kms": _num(p["v_kms"], 3), "v_err_kms": _num(p["v_err_kms"], 3), "sigma_kms": _num(p["sigma_kms"], 3),
             "R_kpc": _num(p["r_kpc"], 3), "R_err_lo": _num(p["r_lo"], 3), "R_err_hi": _num(p["r_hi"], 3),
             "Theta_kms": _num(p["theta_kms"], 3), "Theta_err_lo": _num(p["theta_lo"], 3), "Theta_err_hi": _num(p["theta_hi"], 3), "Theta_catalogue_kms": _num(p["theta_cat_kms"], 3),
             **{f"Theta_minus_{k}": _num(p["diff"][k], 3) for k in refs}, "flags": " ".join(p["flags"]), "constants": p["constants"],
             "R0_kpc": _num(c["r0_kpc"], 3), "V0_kms": _num(c["v0_kms"], 3), "lsr_peculiar_kms": _num(c["lsr_peculiar_kms"], 3)} for p in rot["points"]]
    return _csv(rows, ["file", "l_deg", "b_deg", "method", "distance_from", "objects", "v_kms", "v_err_kms", "sigma_kms", "R_kpc", "R_err_lo", "R_err_hi", "Theta_kms",
                       "Theta_err_lo", "Theta_err_hi", "Theta_catalogue_kms", *[f"Theta_minus_{k}" for k in refs], "flags", "constants", "R0_kpc", "V0_kms", "lsr_peculiar_kms"])


OUTER_COLUMNS = ["pointing", "l", "b", "method", "object", "arm", "sep_deg", "d_kpc", "v_cat", "v_HI", "v_HI_err", "comp_sigma", "comp_amp_K", "comp_idx", "flag", "constants",
                 "R", "R_lo", "R_hi", "Theta_HI", "Theta_HI_lo", "Theta_HI_hi", "Theta_cat", "Theta_cat_lo", "Theta_cat_hi"]


def outer_csv(d: ExportData) -> str:
    """One row per catalogue object, as obs3_outer_results.csv, for the constants chosen in the session."""
    rows = []
    for p in d.rotation["points"]:
        for o in p["objects"]:
            rows.append(dict(
                pointing=d.name(p["file_id"]), l=_num(p["l_deg"], 2), b=_num(p["b_deg"], 2), method=p["tracer"], object=o["name"], arm=o["arm"], sep_deg=_num(o["sep_deg"], 1),
                d_kpc=_num(o["d_kpc"], 2), v_cat=_num(o["v_cat_kms"], 1), v_HI=_num(p["v_kms"], 1), v_HI_err=_num(p["v_err_kms"], 1), comp_sigma=_num(p["sigma_kms"], 1),
                comp_amp_K=_num(p["amp_k"], 1), comp_idx=p["component"], flag=" ".join(p["flags"]), constants=p["constants"],
                R=_num(o["r_kpc"], 2), R_lo=_num(o["r_lo"], 2), R_hi=_num(o["r_hi"], 2), Theta_HI=_num(o["theta_kms"], 1), Theta_HI_lo=_num(o["theta_lo"], 1),
                Theta_HI_hi=_num(o["theta_hi"], 1), Theta_cat=_num(o["theta_cat_kms"], 1), Theta_cat_lo=_num(o["theta_cat_lo"], 1), Theta_cat_hi=_num(o["theta_cat_hi"], 1)))
    return _csv(rows, OUTER_COLUMNS)


# --- figures ----------------------------------------------------------------------------------------------

INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, RED = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#ec4647"
CURVE_COLOR = {"clemens85": YELLOW, "clemens85_10": YELLOW, "eilers19": BLUE, "reid19": MAGENTA}      # as in the app
STYLE = {"font.size": 9, "font.family": "DejaVu Sans", "text.color": INK, "axes.labelcolor": MUTED, "axes.edgecolor": AXIS, "axes.titlesize": 10, "axes.titlelocation": "left",
         "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.6,
         "xtick.color": MUTED, "ytick.color": MUTED, "legend.frameon": False, "legend.fontsize": 8, "svg.hashsalt": "h1explorer", "path.simplify": True}
_DRAW = threading.Lock()              # matplotlib's style settings are global


def _figure(size: tuple[float, float], **kw):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    fig = Figure(figsize=size, layout="constrained", facecolor="white", **kw)
    fig.get_layout_engine().set(w_pad=0.08, h_pad=0.08)
    FigureCanvasAgg(fig)
    return fig


def lb_text(l: float, b: float) -> str:
    return f"l = {l:.1f}°, b = {b:+.1f}°".replace("-", "\u2212")


def _wrap(x, centre: float):
    """Longitudes within 180 deg of `centre`."""
    return (np.asarray(x, dtype=float) - centre + 180.0) % 360.0 - 180.0 + centre


def _ring(l, b, centre: float):
    """A closed outline with longitudes continuous around `centre`; broken where it crosses the opposite meridian."""
    x, y = _wrap([*l, l[0]], centre), np.array([*b, b[0]], dtype=float)
    cut = np.where(np.abs(np.diff(x)) > 180)[0] + 1
    return np.insert(x, cut, np.nan), np.insert(y, cut, np.nan)


def draw_sky_map(d: ExportData):
    """Half-power circles of the beams in Galactic coordinates, l increasing to the left, on the H I map when it is there."""
    ids = d.sky_ids()
    ls = np.array([d.pointing[i].summary["l_deg"] for i in ids])
    centre = float(np.degrees(np.angle(np.mean(np.exp(1j * np.radians(ls)))))) % 360.0
    rings = [_ring(d.pointing[i].footprint["l_deg"], d.pointing[i].footprint["b_deg"], centre) for i in ids]
    pad = 6.0
    x0, x1 = min(np.nanmin(r[0]) for r in rings) - pad, max(np.nanmax(r[0]) for r in rings) + pad
    y0, y1 = max(-90.0, min(np.nanmin(r[1]) for r in rings) - pad), min(90.0, max(np.nanmax(r[1]) for r in rings) + pad)
    if x1 - x0 >= 360:
        x0, x1 = centre - 180, centre + 180
    fig = _figure((8.2, min(8.0, max(3.4, 1.2 + 5.6 * (y1 - y0) / (x1 - x0)))))
    ax = fig.add_subplot()
    dark = d.sky_image is not None and d.sky_image.is_file()
    if dark:
        from PIL import Image
        with Image.open(d.sky_image) as im:
            a = np.asarray(im.convert("RGB"))
        h, w = a.shape[:2]                                   # l = 0 at the centre column, increasing to the left; b = +90 on top
        cols = np.floor((0.5 - np.linspace(x1, x0, 1600) % 360.0 / 360.0) % 1.0 * w).astype(int) % w
        rows = np.clip(np.floor((90.0 - np.linspace(y1, y0, max(2, int(1600 * (y1 - y0) / (x1 - x0))))) / 180.0 * h).astype(int), 0, h - 1)
        ax.imshow(a[np.ix_(rows, cols)], extent=(x1, x0, y0, y1), aspect="equal", interpolation="bilinear", zorder=0)
        ax.grid(False)
    ink, halo = ("white", "black") if dark else (BLUE, "white")
    from matplotlib.patheffects import withStroke
    ax.axhline(0, color=ink, lw=0.7, ls=(0, (6, 4)), alpha=0.7)
    for n, (i, (x, y)) in enumerate(zip(ids, rings), 1):
        s = d.pointing[i].summary
        ax.plot(x, y, color=ink, lw=1.1, path_effects=[withStroke(linewidth=2.4, foreground=halo, alpha=0.55)])
        ax.text(float(_wrap(s["l_deg"], centre)), s["b_deg"], str(n), color=ink, ha="center", va="center", fontweight="bold", path_effects=[withStroke(linewidth=2.2, foreground=halo)])
        ax.plot([], [], " ", label=f"{n}   {lb_text(s['l_deg'], s['b_deg'])}")
    ax.set(xlim=(x1, x0), ylim=(y0, y1), aspect="equal", xlabel="Galactic longitude l (deg)", ylabel="Galactic latitude b (deg)", title="Pointings and half-power beams")
    ax.xaxis.set_major_formatter(lambda v, _: f"{v % 360:g}")
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1), handlelength=0, handletextpad=0, borderaxespad=0)
    if dark:
        fig.supxlabel("Background: H I column density, HI4PI Collaboration 2016, A&A 594, A116", fontsize=7, color=MUTED, x=0.01, ha="left")
    return fig


def _db(p):
    p = np.asarray(p, dtype=float)
    return 10 * np.log10(np.where(p > 0, p, np.nan))


def draw_calibration(d: ExportData):
    c = d.calibration
    fig = _figure((8.2, 5.6))
    a, b = fig.subplots(2, 1, sharex=True)
    f = c.freqs / 1e6
    on = lambda y: np.where(c.valid, y, np.nan)
    a.plot(f, _db(on(c.hot_smooth)), color=RED, lw=1.4, label=f"hot load ({c.t_hot:g} K)")
    a.plot(f, _db(on(c.cold_raw)), color=BLUE, lw=0.6, alpha=0.55, label=f"cold sky ({c.t_cold:g} K), as recorded")
    a.plot(f, _db(on(c.cold_smooth)), color=BLUE, lw=1.4, label="cold sky, smoothed" + (", its local H I removed" if c.cold_hi_mask.any() else ""))
    a.set(ylabel="power (dB, arbitrary zero)", title="Hot and cold spectra")
    a.margins(y=0.2)
    a.legend(loc="upper right", ncols=3)
    b.plot(f, c.t_rx, color=INK, lw=0.8)
    b.axhline(c.t_rx_median, color=MUTED, lw=0.8, ls="--")
    b.set(xlabel="frequency (MHz)", ylabel="T_rx (K)", title=f"Receiver temperature with spillover, median {c.t_rx_median:.0f} K (dashed)")
    b.ticklabel_format(axis="x", useOffset=False)
    return fig


def draw_spectrum(d: ExportData, fid: str):
    """Calibrated spectrum with its baseline (top) and the smoothed line with its Gaussian components (bottom)."""
    r, p = d.line[fid], d.pointing[fid]
    fig = _figure((8.2, 5.8))
    a, b = fig.subplots(2, 1, sharex=True)
    o = np.argsort(r["v"])
    v, ok = r["v"][o], r["usable"][o]
    on = lambda y: np.where(ok, y[o], np.nan)
    for x0, x1 in r["windows"]:
        for ax in (a, b):
            ax.axvspan(x0, x1, color=BLUE, alpha=0.09, lw=0, label="baseline window" if ax is a and (x0, x1) == tuple(r["windows"][0]) else None)
    a.plot(v, on(r["T_cal"]), color=INK, lw=0.6, label="calibrated spectrum")
    a.plot(v, r["baseline"][o], color=ORANGE, lw=1.4, label="baseline")
    a.set(ylabel="T (K)", title=f"{lb_text(p.summary['l_deg'], p.summary['b_deg'])}   {p.time_mid[:16].replace('T', ' ')} UTC")
    b.plot(v, on(r["T_smooth"]), color=INK, lw=0.8, label="line, smoothed")
    b.axhline(0, color=AXIS, lw=0.8)
    if r["components"]:
        g = [c["amp"] * np.exp(-0.5 * ((v - c["v"]) / c["sig"]) ** 2) for c in r["components"]]
        for k, y in enumerate(g):
            b.plot(v, y, color=AQUA, lw=0.9, label="Gaussian components" if k == 0 else None)
        if len(g) > 1:
            b.plot(v, sum(g), color=AQUA, lw=1.4, ls="--", label="their sum")
    det = (d.edges.details.get(fid) or {}) if d.edges else {}
    if det.get("fit"):
        x = det["fit"]["v0"]
        b.axvline(x, color=ORANGE, lw=1.2, ls="--", label=f"terminal velocity {x:+.1f} km/s".replace("-", "\u2212"))
    b.set(xlabel=f"v_LSR (km/s, {p.lsr['frame'].upper()})", ylabel="T (K)", xlim=(v[ok].min(), v[ok].max()))
    for ax in (a, b):
        lo, hi = ax.get_ylim()
        ax.set_ylim(lo, hi + 0.28 * (hi - lo))              # room for the legend above the line
        ax.legend(loc="upper right", ncols=4)
    fig.supxlabel(d.name(fid), fontsize=7, color=MUTED, x=0.01, ha="left")
    return fig


def draw_rotation_curve(d: ExportData):
    """Points of the last rotation run. A curve is solid where its own data support it and its constants match, dashed elsewhere."""
    rot = d.rotation
    pts, con = rot["points"], rot["constants"]
    fig = _figure((8.2, 5.2))
    ax = fig.add_subplot()
    x0 = max(0.0, min([con["r0_kpc"], *[p["r_kpc"] - p["r_lo"] for p in pts]]) - 1)
    x1 = max([con["r0_kpc"], *[p["r_kpc"] + p["r_hi"] for p in pts]]) + 1
    y0 = min([190.0, *[p["theta_kms"] - p["theta_lo"] for p in pts]]) - 10
    y1 = max([260.0, *[p["theta_kms"] + p["theta_hi"] for p in pts]]) + 10
    rr = np.linspace(max(x0, 0.05), x1, 600)
    for c in REFERENCES.values():
        same = c.constants == con["key"]
        if not same and c.key == "clemens85_10":
            continue                                        # an older distance scale, listed only when it is the chosen one
        inside = (rr >= c.valid_r_kpc[0]) & (rr <= c.valid_r_kpc[1])
        y = c.theta(rr)
        ax.plot(rr, np.where(inside, y, np.nan), color=CURVE_COLOR[c.key], lw=2.0 if same else 1.2, ls="-" if same else "--", label=c.label if same else f"{c.label} (other R0, V0)")
        if same and not inside.all():
            ax.plot(rr, np.where(inside, np.nan, y), color=CURVE_COLOR[c.key], lw=1.2, ls=":")
    kinds = {None: ("o", "this session"), "maser": ("o", "this session, maser distances"), "stellar": ("s", "this session, stellar distances")}
    for kind, (marker, label) in kinds.items():
        for flagged in (False, True):
            q = [p for p in pts if p["tracer"] == kind and p["flagged"] is flagged]
            if q:
                ax.errorbar([p["r_kpc"] for p in q], [p["theta_kms"] for p in q], xerr=[[p[k] for p in q] for k in ("r_lo", "r_hi")], yerr=[[p[k] for p in q] for k in ("theta_lo", "theta_hi")],
                            fmt=marker, ms=6.5, color=INK, mfc="white" if flagged else INK, mec=INK, ecolor=MUTED, elinewidth=0.9, capsize=2, zorder=5, label=label + (" (flagged)" if flagged else ""))
    ax.axvline(con["r0_kpc"], color=AXIS, lw=0.9)
    ax.annotate("Sun", (con["r0_kpc"], 0.01), xycoords=("data", "axes fraction"), xytext=(4, 2), textcoords="offset points", color=MUTED)
    ax.set(xlim=(x0, x1), ylim=(y0, y1), xlabel="distance from the Galactic centre R (kpc)", ylabel="rotation speed Θ (km/s)",
           title=f"Rotation curve, R0 = {con['r0_kpc']:g} kpc, V0 = {con['v0_kms']:g} km/s")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncols=3)
    return fig


def _slug(name: str) -> str:
    """File stem that is legal on Windows and short enough for its path limit."""
    return re.sub(r"[^A-Za-z0-9+-]+", "_", name.split(".")[0]).strip("_")[:60]


def _figure_jobs(d: ExportData, chosen: set[str]) -> list[tuple[str, Callable[[], Any]]]:
    jobs: list[tuple[str, Callable[[], Any]]] = []
    if "sky_map" in chosen:
        jobs.append(("sky_map", lambda: draw_sky_map(d)))
    if "calibration" in chosen:
        jobs.append(("calibration", lambda: draw_calibration(d)))
    if "spectra" in chosen:
        used: set[str] = set()
        for fid in d.sky_ids():
            stem = base = f"spectrum_{_slug(d.name(fid))}"
            n = 2
            while stem.lower() in used:                    # Windows ignores case
                stem, n = f"{base}_{n}", n + 1
            used.add(stem.lower())
            jobs.append((stem, lambda fid=fid: draw_spectrum(d, fid)))
    if "rotation_curve" in chosen:
        jobs.append(("rotation_curve", lambda: draw_rotation_curve(d)))
    return jobs


# --- provenance -------------------------------------------------------------------------------------------

def provenance_json(d: ExportData) -> str:
    libs = {n: package_version(n) for n in ("numpy", "scipy", "astropy", "matplotlib")}
    return json.dumps(dict(app="H1 Explorer", version=__version__, python=platform.python_version(), libraries=libs, session=d.session.settings["session"],
                           files={e.id: file_name(e.path) for e in d.session.files}, steps=d.steps_provenance), indent=1, ensure_ascii=False)


# --- everything -------------------------------------------------------------------------------------------

def available(d: ExportData) -> dict[str, str | None]:
    """Output key -> None if it can be written, else what is missing."""
    ids = d.sky_ids()
    line = None if ids else "Run the Spectra step first"
    rot = None if d.rotation and d.rotation["points"] else "Run the Rotation step first"
    outer = rot or (None if d.rotation["method"] == "outer_tracers" else "Only for the outer-Galaxy method")
    return dict(summary=line, rotation_points=rot, outer_objects=outer, sky_map=line, calibration=None if d.calibration else "Run the Spectra step first", spectra=line,
                rotation_curve=rot, session=None, provenance=line, methods=line)


def new_folder(root: Path, now: datetime | None = None) -> Path:
    """<root>/<local time>, never an existing folder."""
    stamp = (now or datetime.now()).strftime("%Y-%m-%d_%H-%M-%S")
    for n in range(1, 100):
        p = root / (stamp if n == 1 else f"{stamp}_{n}")
        try:
            p.mkdir(parents=True)
            return p
        except FileExistsError:
            continue
    raise FileExistsError(f"cannot create a new folder in {root}")


def write_export(d: ExportData, outputs: list[str], root: Path, progress: Progress | None = None, cancel: threading.Event | None = None) -> Path:
    """Write the chosen outputs into a new folder in `root` and return it. A cancelled or failed export leaves no folder."""
    missing = [f"{OUTPUTS[k][0]}: {why}" for k, why in available(d).items() if k in outputs and why]
    if missing:
        raise ValueError("; ".join(missing))
    chosen = set(outputs)
    texts: list[tuple[str, Callable[[], str]]] = []
    for key, name, make in (("summary", "summary.csv", lambda: summary_csv(d)), ("rotation_points", "rotation_points.csv", lambda: rotation_csv(d)),
                            ("outer_objects", "outer_objects.csv", lambda: outer_csv(d)), ("session", "session.json", lambda: d.session.model_dump_json(indent=1)),
                            ("provenance", "provenance.json", lambda: provenance_json(d))):
        if key in chosen:
            texts.append((name, make))
    if "methods" in chosen:
        texts += [("methods.md", lambda: d.methods.markdown), ("references.bib", lambda: bibtex(d.methods.citations))]
    figures = _figure_jobs(d, chosen)
    total, done = len(texts) + 8 * len(figures), 0              # a figure takes far longer than a table
    folder = new_folder(root)

    def step(name: str) -> None:
        if cancel is not None and cancel.is_set():
            raise Cancelled()
        if progress:
            progress(done / max(total, 1), f"Writing {name}")

    try:
        for name, make in texts:
            step(name)
            (folder / name).write_text(make(), encoding="utf-8", newline="\n")
            done += 1
        if figures:
            import matplotlib
            for name, make in figures:
                step(name)
                with _DRAW, matplotlib.rc_context({**matplotlib.rcParamsDefault, **STYLE, "backend": "agg"}):
                    fig = make()
                    if is_demo(d.session):
                        fig.text(0.99, 0.99, "computer-generated demo data", ha="right", va="top", fontsize=7, color=MUTED)
                    fig.savefig(folder / f"{name}.svg", metadata={"Date": None})
                    fig.savefig(folder / f"{name}.png", dpi=PNG_DPI)
                done += 8
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder


__all__ = ["CITATIONS", "ExportData", "FIGURES", "OUTPUTS", "available", "new_folder", "write_export"]
