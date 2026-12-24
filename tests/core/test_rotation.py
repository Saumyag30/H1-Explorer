"""Rotation methods against the notebooks they were ported from, the published curves and simple geometry."""

import numpy as np
import pytest
from scipy.ndimage import uniform_filter1d
from scipy.special import erfc

from h1explorer.core.rotation import METHODS, REFERENCES, OuterSettings, PointingSpectrum, RotationConstants, TangentSettings
from h1explorer.core.rotation.montecarlo import rotation_from_distance
from h1explorer.core.rotation.outer import load_masers, load_stellar, run_sets
from h1explorer.core.rotation.references import clemens1985, reid2019
from h1explorer.core.rotation.tangent import (NOTEBOOK_V3, erfc_model, tangent_point_rotation, terminal_velocity_erfc,
                                              terminal_velocity_threshold, walk_edge)

CLEMENS = RotationConstants("clemens85", 8.5, 220.0)
EILERS = RotationConstants("eilers19", 8.122, 229.0)

# Per-pointing table of observation3/outer_rotation_v2.ipynb (cells 16-22 run on the pointings below, seed 1):
# constants, pointing, component, catalogue, objects, R, Theta, Theta - 16th, 84th - Theta, Theta_cat, Theta - reference
POINTINGS = [(83.2, -1.5, [(-38, .4, 9), (1, .2, 8)]), (104.4, -3., [(-52, .5, 11), (-1, .2, 9)]), (111., -2., [(-95, 1.2, 12), (-48, .6, 10), (-3, .2, 8)]),
             (121.5, -6., [(-40, .8, 15)]), (133.8, -1., [(-45, .4, 9), (-5, .2, 7)]), (138., -8., [(-3, .2, 7)])]
NOTEBOOK_OUTER = [
    ("clemens85", 1, 0, "stellar", 9, 10.21, 199.02, 13.44, 17.82, 203.41, -10.55), ("clemens85", 2, 1, "stellar", 13, 10.08, 199.88, 13.9, 17.6, 203.54, -9.37),
    ("clemens85", 3, 0, "stellar", 8, 9.95, 204.81, 13.37, 17.62, 205.32, -4.58), ("clemens85", 4, 0, "stellar", 2, 10.27, 187.95, 12.53, 12.79, 192.89, -21.07),
    ("clemens85", 1, 0, "maser", 12, 9.93, 194.13, 11.55, 13.18, 196.91, -15.07), ("clemens85", 2, 1, "maser", 9, 9.98, 198.71, 11.1, 13.88, 194.96, -10.45),
    ("clemens85", 3, 0, "maser", 4, 9.99, 204.18, 10.48, 11.17, 212.56, -4.7), ("clemens85", 4, 0, "maser", 3, 10.15, 186.77, 12.84, 13.53, 190.26, -22.27),
    ("eilers19", 1, 0, "stellar", 9, 9.85, 211.76, 14.22, 19.76, 216.47, -14.37), ("eilers19", 2, 1, "stellar", 13, 9.72, 212.33, 14.8, 19.07, 216.13, -14.02),
    ("eilers19", 3, 0, "stellar", 8, 9.58, 216.93, 13.98, 18.68, 217.52, -9.61), ("eilers19", 4, 0, "stellar", 2, 9.9, 200.61, 12.75, 12.88, 205.47, -25.38),
    ("eilers19", 1, 0, "maser", 12, 9.58, 206.48, 12.16, 13.85, 209.22, -20.02), ("eilers19", 2, 1, "maser", 9, 9.62, 210.99, 11.75, 14.79, 207.17, -15.49),
    ("eilers19", 3, 0, "maser", 4, 9.63, 216.69, 11.04, 11.57, 224.96, -9.73), ("eilers19", 4, 0, "maser", 3, 9.78, 199.28, 13.05, 13.94, 202.92, -26.91)]
EMPTY = np.zeros(1)


def outer_pointing(i, l, b, comps):
    return PointingSpectrum(str(i), l, b, EMPTY, EMPTY, EMPTY > 0, 1.0, 0.0, 1.0, [dict(v=v, v_err=e, sig=s, amp=1.0, flags=[]) for v, e, s in comps])


def edge_spectrum(sgn, vt, width, seed, l=50.0, v_dc=150.0, dv=0.25):
    """Plateau of 30 K ending in an erfc edge at v_LSR = vt; ascending velocity, a masked DC gap, 1-km/s-correlated noise."""
    rng = np.random.default_rng(seed)
    v = np.arange(-300, 300, dv)
    x = sgn * v
    T = erfc_model(x, 30, sgn * vt, width, 0) * 0.5 * erfc(-(x + 80) / 14.0) + uniform_filter1d(rng.normal(0, 0.5, v.size), 4)
    usable = np.abs(v - v_dc) > 9.5
    return PointingSpectrum("f", l, 0.0, v, T, usable, float(np.std(T[x > 200])), v_dc, 9.5)


# --- published curves --------------------------------------------------------------------------------------

def test_reid_curve_matches_its_published_table():
    for r, theta in ((6.75, 237.16), (8.00, 236.23), (20.00, 223.92)):          # Reid et al. (2019), Table 4
        assert float(reid2019(r)) == pytest.approx(theta, abs=0.01)
    assert float(reid2019(14.1)) == pytest.approx(227, abs=0.5)                  # their section 8.2


def test_clemens_curve():
    assert float(clemens1985(8.5)) == pytest.approx(220.0, abs=1.5)              # his Theta0 at R0
    assert float(clemens1985(14.0)) == 234.88 and float(clemens1985(17.0, "clemens85_10")) == 264.76
    assert all(c.constants in ("clemens85", "clemens85_10", "eilers19", "reid19") for c in REFERENCES.values())


# --- tangent point -----------------------------------------------------------------------------------------

def test_edges_equal_hi_rotation():
    p = edge_spectrum(1, 60.0, 7.0, 1)
    level = 5 * p.rms_k
    edge = terminal_velocity_threshold(p.v, p.T, p.usable, level)
    assert edge == pytest.approx(71.97099, abs=1e-3)
    assert terminal_velocity_erfc(p.v, p.T, p.usable, edge)["v0"] == pytest.approx(59.96669, abs=1e-3)


@pytest.mark.parametrize("sgn,vt,width,seed,edge,v0", [
    (1, 60.0, 7.0, 1, 72.75, 59.9195), (1, 95.0, 15.0, 2, 125.5, 94.9032), (1, 20.0, 5.0, 3, 31.0, 20.0054), (-1, -70.0, 8.0, 4, -86.5, -69.9767)])
def test_edges_equal_v3_notebook(sgn, vt, width, seed, edge, v0):
    p = edge_spectrum(sgn, vt, width, seed, v_dc=150.0 * sgn)
    x = sgn * p.v
    e = walk_edge(x, p.T, p.usable, 3 * p.rms_k, 5)
    assert sgn * e == pytest.approx(edge, abs=1e-6)
    assert sgn * terminal_velocity_erfc(x, p.T, p.usable, e, 40, 15)["v0"] == pytest.approx(v0, abs=0.01)


def test_edge_does_not_depend_on_axis_order():
    p = edge_spectrum(1, 60.0, 7.0, 1)
    r = slice(None, None, -1)
    assert walk_edge(p.v[r], p.T[r], p.usable[r], 3 * p.rms_k) == walk_edge(p.v, p.T, p.usable, 3 * p.rms_k)


def test_tangent_geometry_both_quadrants():
    r, th, re, the = tangent_point_rotation(30.0, 110.0, 8.5, 220.0, v_t_err=3.0, l_err_deg=2.0)
    assert (float(r), float(th)) == pytest.approx((4.25, 220.0))
    c = np.cos(np.radians(30)) * np.radians(2)
    assert float(re) == pytest.approx(8.5 * c) and float(the) == pytest.approx(np.hypot(3, 220 * c))
    r4, th4, *_ = tangent_point_rotation(330.0, -110.0, 8.5, 220.0)
    assert (float(r4), float(th4)) == pytest.approx((4.25, 220.0))
    assert float(tangent_point_rotation(30.0, 110.0, 8.5, 220.0, 7.0)[1]) == pytest.approx(223.5)


@pytest.mark.parametrize("l,sgn", [(50.0, 1), (310.0, -1)])
def test_tangent_methods_recover_the_edge(l, sgn):
    p = edge_spectrum(sgn, 60.0 * sgn, 7.0, 5, l=l, v_dc=150.0 * sgn)
    res = METHODS["tangent_erfc"].run([p], CLEMENS, TangentSettings(pointing_error_deg=2.0))
    q = res.points[0]
    assert q["v_kms"] == pytest.approx(60 * sgn, abs=0.5) and q["theta_kms"] == pytest.approx(60 + 220 * abs(np.sin(np.radians(l))), abs=0.5)
    assert q["diff"]["clemens85"] == pytest.approx(q["theta_kms"] - float(clemens1985(q["r_kpc"])))
    thr = METHODS["tangent_threshold"].run([p], CLEMENS, TangentSettings()).points[0]
    assert 5 < thr["v_kms"] * sgn - 60 < 20 and thr["theta_kms"] > q["theta_kms"]      # beyond the true edge, by design
    v3 = METHODS["tangent_erfc"].run([p], CLEMENS, TangentSettings(**NOTEBOOK_V3)).points[0]
    assert v3["v_kms"] == pytest.approx(60 * sgn, abs=0.5) and v3["v_err_kms"] >= 3.0


def test_tangent_flags():
    near_dc = edge_spectrum(1, 60.0, 7.0, 5, v_dc=62.0)
    q = METHODS["tangent_erfc"].run([near_dc], CLEMENS, TangentSettings()).points[0]
    assert "DC_IN_FIT_WINDOW" in q["flags"] and q["flagged"]
    near90 = METHODS["tangent_erfc"].run([edge_spectrum(1, 10.0, 7.0, 5, l=85.0)], CLEMENS, TangentSettings()).points[0]
    assert "NEAR_L90" in near90["flags"] and not {"DC_IN_FIT_WINDOW", "EDGE_FIT_FAILED"} & set(near90["flags"])
    out = METHODS["tangent_erfc"].run([edge_spectrum(1, 10.0, 7.0, 5, l=120.0)], CLEMENS, TangentSettings())
    assert out.points == [] and [f.code for f in out.flags] == ["OUTSIDE_TANGENT_RANGE"]
    empty = edge_spectrum(1, 60.0, 7.0, 5)
    empty.T = np.random.default_rng(1).normal(0, 0.2, empty.v.size)
    empty.rms_k = 0.2
    res = METHODS["tangent_erfc"].run([empty], CLEMENS, TangentSettings())
    assert res.points == [] and [f.code for f in res.flags] == ["EDGE_FIT_FAILED"]


# --- outer Galaxy ------------------------------------------------------------------------------------------

def test_catalogues():
    m, s = load_masers(), load_stellar()
    assert len(m) == 204 and len(s) == 201                       # sizes given in the notebook
    w3oh = next(t for t in m if "W3" in t["alias"] and "OH" in t["alias"])
    assert w3oh["l"] == pytest.approx(133.95, abs=0.05) and w3oh["d"] == pytest.approx(1.95, abs=0.1)      # Xu et al. (2006): 1.95 kpc


def test_distance_geometry():
    r, th = rotation_from_distance(90.0, 0.0, -50.0, 5.0, 8.5, 220.0)
    assert r == pytest.approx(np.hypot(8.5, 5)) and th == pytest.approx(r / 8.5 * 170)
    th_true, l, d = 225.0, np.radians(130), 3.0
    r = np.sqrt(8.5 ** 2 + d ** 2 - 2 * 8.5 * d * np.cos(l))
    v = (th_true * 8.5 / r - 220) * np.sin(l)                     # v_LSR of a circular orbit
    assert rotation_from_distance(130.0, 0.0, v, d, 8.5, 220.0)[1] == pytest.approx(th_true)


def test_outer_equals_v2_notebook():
    res = {r.constants.key: r for r in run_sets([outer_pointing(i, *p) for i, p in enumerate(POINTINGS)], [CLEMENS, EILERS], OuterSettings(allow_inner=True))}
    assert sum(len(r.points) for r in res.values()) == len(NOTEBOOK_OUTER)
    for key, i, comp, kind, n, *want in NOTEBOOK_OUTER:
        q = next(q for q in res[key].points if (q["file_id"], q["component"], q["tracer"]) == (str(i), comp, kind))
        got = [q[k] for k in ("r_kpc", "theta_kms", "theta_lo", "theta_hi", "theta_cat_kms")] + [q["diff"][key]]
        assert len(q["objects"]) == n and got == pytest.approx(want, abs=0.006)


def test_outer_flags_and_switches():
    ps = [outer_pointing(i, *p) for i, p in enumerate(POINTINGS)]
    res = METHODS["outer_tracers"].run(ps, CLEMENS, OuterSettings())
    codes = {(f.code, f.target) for f in res.flags}
    assert ("OUTSIDE_OUTER_RANGE", "0") in codes and ("NO_ASSOCIATION", "5") in codes and "skipped" in res.details["0"]
    assert METHODS["outer_tracers"].run(ps, CLEMENS, OuterSettings()).points == res.points                 # fixed seed
    assert {q["tracer"] for q in METHODS["outer_tracers"].run(ps, CLEMENS, OuterSettings(use_stellar=False)).points} == {"maser"}
    ps[1].components[0]["flags"] = [{"code": "SIGMA_AT_BOUND"}]
    assert all(q["flagged"] == (q["file_id"] == "1") for q in METHODS["outer_tracers"].run(ps, CLEMENS, OuterSettings()).points)
