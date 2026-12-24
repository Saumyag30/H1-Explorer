"""Outer Galaxy: distances from published catalogues, velocities from the observed H I (spec 06 section 6).

Port of cells 8-11 of observation3/outer_rotation_v2.ipynb.
"""

from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

import astropy.units as u
import numpy as np
from astropy.coordinates import SkyCoord
from astropy.io import ascii as astropy_ascii
from pydantic import BaseModel, Field

from h1explorer.core.flags import make_flag
from h1explorer.core.models import Flag
from h1explorer.core.rotation.base import MethodResult, PointingSpectrum, RotationConstants
from h1explorer.core.rotation.montecarlo import sample_rotation, spread
from h1explorer.core.rotation.references import REFERENCES

CATALOGUES = Path(__file__).resolve().parents[2] / "data" / "catalogues"
VALID_L = (90.0, 270.0)
E_VLSR_STELLAR_KMS = 3.0        # velocity error given to the Russeil (2003) complexes by the notebook


class OuterSettings(BaseModel):
    use_masers: bool = Field(True, title="Maser parallaxes", description="Star-forming regions with VLBI parallaxes (Xu et al. 2023, Table 1). Distance = 1/parallax.")
    use_stellar: bool = Field(True, title="Stellar distances", description="Star-forming complexes with stellar distances (Russeil 2003, Table 3).")
    beam_half_deg: float = Field(10.0, gt=0, title="Search radius (deg)", description="Catalogue objects within this angle of the pointing are used (half of the 20 deg beam).")
    match_kms: float = Field(15.0, gt=0, title="Velocity match (km/s)", description="Largest difference between an H I component and the object's catalogue velocity.")
    min_abs_vcat_kms: float = Field(15.0, ge=0, title="Skip local objects below (km/s)", description="Objects slower than this match local gas seen in every direction, and random motions dominate, so Θ would just return V0.")
    v_random_kms: float = Field(7.0, ge=0, title="Random cloud motion (km/s)", description="Assumed random motion relative to circular rotation, added in quadrature to the fit error.")
    default_distance_error: float = Field(0.20, gt=0, title="Default distance error", description="Fraction of the distance used when the catalogue gives no error.")
    n_mc: int = Field(4000, ge=100, le=100000, title="Monte Carlo draws", description="Draws per object for the error bars.")
    seed: int = Field(1, ge=0, title="Random seed", description="The same seed gives the same error bars again.")
    allow_inner: bool = Field(False, title="Use outside l = 90 to 270", description="Also use pointings inside the solar circle's longitudes. They are flagged.")


@lru_cache(maxsize=1)
def load_masers(path: Path = CATALOGUES / "hmsfr_masers_xu2023_table1_mrt.txt") -> tuple[dict, ...]:
    t = astropy_ascii.read(path, format="mrt")

    def f(k):
        return np.asarray(t[k], dtype=float)

    ra = 15 * (f("RAh") + f("RAm") / 60 + f("RAs") / 3600)
    dec = np.where(np.asarray(t["DE-"]) == "-", -1.0, 1.0) * (f("DEd") + f("DEm") / 60 + f("DEs") / 3600)
    g = SkyCoord(ra=ra * u.deg, dec=dec * u.deg).galactic
    plx, e_plx, vlsr, e_vlsr = f("plx"), f("e_plx"), f("VLSR"), f("e_VLSR")
    return tuple(dict(kind="maser", name=str(n), alias="" if str(a) == "--" else str(a), l=float(g.l.deg[i]), b=float(g.b.deg[i]),
                      plx=float(plx[i]), e_plx=float(e_plx[i]), d=float(1 / plx[i]), vlsr=float(vlsr[i]), e_vlsr=float(e_vlsr[i]), arm=str(t["Arm"][i]))
                 for i, (n, a) in enumerate(zip(t["Name"], t["Alias"])))


@lru_cache(maxsize=1)
def _stellar_rows(path: Path = CATALOGUES / "method1_tracers.csv") -> tuple[dict, ...]:
    with open(path, encoding="utf-8", newline="") as fh:
        return tuple(csv.DictReader(fh))


def load_stellar(default_error: float = 0.20) -> list[dict]:
    out = []
    for r in _stellar_rows():
        d = float(r["d_kpc"])
        out.append(dict(kind="stellar", name=r["name"], alias=r.get("ref") or "", l=float(r["l"]), b=float(r["b"]), d=d,
                        e_d=float(r["e_d_kpc"]) if r.get("e_d_kpc") else default_error * d,
                        vlsr=float(r["vlsr"]), e_vlsr=E_VLSR_STELLAR_KMS, arm=r.get("arm") or ""))
    return out


def tracers_for(s: OuterSettings) -> list[dict]:
    return (list(load_masers()) if s.use_masers else []) + (load_stellar(s.default_distance_error) if s.use_stellar else [])


def _in_beam(p: PointingSpectrum, tracers: list[dict], s: OuterSettings) -> list[dict]:
    """Every catalogue object in the beam with the component it matches, or the reason it is not used."""
    if not tracers:
        return []
    sky = SkyCoord(l=[t["l"] for t in tracers] * u.deg, b=[t["b"] for t in tracers] * u.deg, frame="galactic")
    sep = SkyCoord(l=p.l_deg * u.deg, b=p.b_deg * u.deg, frame="galactic").separation(sky).deg
    out = []
    for t, x in zip(tracers, sep):
        if x > s.beam_half_deg:
            continue
        k, why = None, None
        if abs(t["vlsr"]) < s.min_abs_vcat_kms:
            why = "local"
        elif not p.components:
            why = "no component"
        else:
            k = min(range(len(p.components)), key=lambda i: abs(p.components[i]["v"] - t["vlsr"]))
            if abs(p.components[k]["v"] - t["vlsr"]) > s.match_kms:
                k, why = None, "no component at its velocity"
        out.append(dict(tracer=t, sep_deg=float(x), component=k, unused=why))
    return out


def _object_row(r: np.ndarray, th: np.ndarray, tc: np.ndarray, name: str, a: dict) -> dict:
    """One catalogue object of a point: R and Theta from its own draws (one row of the notebook's obs3_outer_results.csv)."""
    (r50, r_lo, r_hi), (t50, t_lo, t_hi), (c50, c_lo, c_hi) = spread(r), spread(th), spread(tc)
    t = a["tracer"]
    return dict(name=name, r_kpc=r50, r_lo=r_lo, r_hi=r_hi, theta_kms=t50, theta_lo=t_lo, theta_hi=t_hi, theta_cat_kms=c50, theta_cat_lo=c_lo,
                theta_cat_hi=c_hi, sep_deg=a["sep_deg"], d_kpc=t["d"], v_cat_kms=t["vlsr"], arm=t["arm"])


def run_sets(pointings: list[PointingSpectrum], sets: list[RotationConstants], s: OuterSettings) -> list[MethodResult]:
    """One result per constants set, all from a single random stream (the notebook computes its two sets this way)."""
    rng = np.random.default_rng(s.seed)
    tracers = tracers_for(s)
    flags: list[Flag] = []
    details: dict[str, dict] = {}
    groups: list[dict] = []              # one per pointing, component and catalogue, in order of first association
    for p in pointings:
        inner = not VALID_L[0] < p.l_deg % 360.0 < VALID_L[1]
        if inner:
            f = make_flag("OUTSIDE_OUTER_RANGE", f"l = {p.l_deg:.1f} deg is outside {VALID_L[0]:g} < l < {VALID_L[1]:g} deg", target=p.file_id)
            flags.append(f)
            if not s.allow_inner:
                details[p.file_id] = dict(skipped=f.message)
                continue
        found = _in_beam(p, tracers, s)
        details[p.file_id] = dict(objects=[dict(
            name=a["tracer"]["alias"] if a["tracer"]["kind"] == "maser" and a["tracer"]["alias"] else a["tracer"]["name"], kind=a["tracer"]["kind"],
            l_deg=a["tracer"]["l"], b_deg=a["tracer"]["b"], d_kpc=a["tracer"]["d"], v_cat_kms=a["tracer"]["vlsr"], arm=a["tracer"]["arm"],
            sep_deg=a["sep_deg"], component=a["component"], unused=a["unused"]) for a in found])
        used = [a for a in found if a["component"] is not None]
        if not used:
            flags.append(make_flag("NO_ASSOCIATION", "no catalogue object in the beam matches an H I component", target=p.file_id))
        mine: dict[tuple, dict] = {}
        for a in used:
            t, c = a["tracer"], p.components[a["component"]]
            key = (a["component"], t["kind"])
            if key not in mine:
                mine[key] = dict(p=p, inner=inner, component=a["component"], kind=t["kind"], c=c, names=[], samples=[[] for _ in sets])
                groups.append(mine[key])
            g = mine[key]
            g["names"].append(t["alias"] if t["kind"] == "maser" and t["alias"] else t["name"])
            for k, cs in enumerate(sets):
                r, th = sample_rotation(rng, t, c["v"], np.hypot(c["v_err"], s.v_random_kms), s.n_mc, cs.r0_kpc, cs.v0_kms)
                _, tc = sample_rotation(rng, t, t["vlsr"], np.hypot(t["e_vlsr"], s.v_random_kms), s.n_mc, cs.r0_kpc, cs.v0_kms)
                m = min(len(r), len(tc))
                g["samples"][k].append((r[:m], th[:m], tc[:m], g["names"][-1], a))
    results = []
    for k, cs in enumerate(sets):
        points = []
        for g in groups:
            parts = g["samples"][k]
            m = min(len(x[0]) for x in parts)          # equal numbers per object: they share one measured velocity
            r, th, tc = (np.concatenate([x[j][:m] for x in parts]) for j in range(3))
            (r50, r_lo, r_hi), (t50, t_lo, t_hi), (c50, c_lo, c_hi) = spread(r), spread(th), spread(tc)
            diff = {key: (float(np.median(th - ref.theta(r))) if ref.valid_r_kpc[0] <= r50 <= ref.valid_r_kpc[1] else None) for key, ref in REFERENCES.items()}
            objects = [_object_row(*x) for x in parts]
            codes = [f["code"] for f in g["c"].get("flags", [])] + (["OUTSIDE_OUTER_RANGE"] if g["inner"] else [])
            p, c = g["p"], g["c"]
            points.append(dict(
                file_id=p.file_id, l_deg=p.l_deg, b_deg=p.b_deg, method="outer_tracers", tracer=g["kind"], component=g["component"], objects=objects,
                v_kms=float(c["v"]), v_err_kms=float(c["v_err"]), sigma_kms=float(c["sig"]), amp_k=float(c["amp"]), r_kpc=r50, r_lo=r_lo, r_hi=r_hi,
                theta_kms=t50, theta_lo=t_lo, theta_hi=t_hi, theta_cat_kms=c50, theta_cat_lo=c_lo, theta_cat_hi=c_hi,
                diff=diff, flags=codes, flagged=bool(codes), constants=cs.key))
        points.sort(key=lambda q: (q["tracer"], q["l_deg"]))
        results.append(MethodResult("outer_tracers", cs, points, details, flags, s.model_dump()))
    return results


def run_outer(pointings: list[PointingSpectrum], constants: RotationConstants, settings: OuterSettings) -> MethodResult:
    return run_sets(pointings, [constants], settings)[0]
