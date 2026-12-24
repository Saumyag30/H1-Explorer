"""Server-side orchestration of the processing steps: spectra, diagnostic, calibration, line (spec 02, 03, 05, 08).

Holds no science; it only gathers inputs (settings, other steps' results), calls the core functions and stores results."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np

from h1explorer.core.cache import Cache
from h1explorer.core.calibration import Calibration, CalibrationSettings, calibrate_loads, calibrate_sky, sensitivity
from h1explorer.core.components import ComponentSettings, decompose, flag_component
from h1explorer.core.diagnostics import DiagnosticResult, dc_velocity_table, instrument_diagnostic
from h1explorer.core.flags import make_flag
from h1explorer.core.io.scan import READERS
from h1explorer.core.line import (LineSettings, band_cut_flag, choose_baseline_windows, default_emission_vrange,
                                  line_summary, smooth, subtract_baseline, v_of_dc, velocity_axis)
from h1explorer.core.masks import Masks, build_masks
from h1explorer.core.models import Flag
from h1explorer.core.provenance import make_provenance
from h1explorer.core.rotation import METHODS, REFERENCES, OuterSettings, PointingSpectrum, RotationSettings, TangentSettings
from h1explorer.core.constants import C_KMS, F0_HZ
from h1explorer.core.spectra import AvgSpec, SpectraSettings, cached_dynamic_spectrum, robust_average
from h1explorer.server.deps import ApiError, State

Progress = Callable[[float, str], None]


@dataclass
class SpectraEntry:
    file_id: str
    freqs: np.ndarray
    times: np.ndarray
    spec: np.ndarray
    avg: AvgSpec
    masks: Masks
    center_freq: float
    sample_rate: float
    cache_hit: bool
    settings: dict[str, Any]


@dataclass
class CalibrationEntry:
    cal: Calibration
    settings: CalibrationSettings
    hot_id: str
    cold_id: str
    sensitivity: list[dict] | None
    provenance: dict[str, Any] = field(default_factory=dict)


# --- settings -----------------------------------------------------------------------------------

def spectra_settings(st: State) -> SpectraSettings:
    base = SpectraSettings.from_profile(st.store.profile).model_dump()
    return SpectraSettings.model_validate({**base, **st.store.session.settings.get("spectra", {})})


def calibration_settings(st: State) -> CalibrationSettings:
    c = st.store.profile.calibration
    base = dict(t_hot_k=c.t_hot_k, t_cold_k=c.t_cold_k)
    return CalibrationSettings.model_validate({**base, **st.store.session.settings.get("calibration", {})})


def line_settings(st: State) -> LineSettings:
    return LineSettings.model_validate(st.store.session.settings.get("line", {}))


def component_settings(st: State, ls: LineSettings, emission: tuple[float, float]) -> ComponentSettings:
    given = st.store.session.settings.get("components", {})
    # Defaults follow the emission range and the smoothing. For l = 90-180 the notebook searches slightly beyond the emission range.
    fit = ComponentSettings().fit_vrange_kms if emission == default_emission_vrange(135.0)[0] else emission
    base = dict(fit_vrange_kms=fit, decimate=ls.smooth_channels)
    return ComponentSettings.model_validate({**base, **given})


def cache_of(st: State) -> Cache:
    return Cache(st.store.session.workspace_dir)


def observation_ids(st: State) -> tuple[str | None, str | None]:
    obs = st.store.session.settings.get("observations", {})
    cs = st.store.session.settings.get("calibration", {})
    return cs.get("hot_file") or obs.get("hot_id"), cs.get("cold_file") or obs.get("cold_id")


# --- spectra --------------------------------------------------------------------------------------

def run_spectra(st: State, file_ids: list[str], progress: Progress, cancel: threading.Event) -> dict[str, Any]:
    s = spectra_settings(st)
    cache = cache_of(st)
    n, hits = len(file_ids), 0
    for i, fid in enumerate(file_ids):
        e = st.store.file(fid)
        reader = READERS[e.reader]
        ds, hit = cached_dynamic_spectrum(cache, reader, Path(e.path), e.header, s,
                                          lambda f, m, i=i: progress((i + f) / n, m), cancel)
        avg = robust_average(ds.spec, s, ds.times, target=fid)
        masks = build_masks(ds.freqs, e.header.center_freq, e.header.sample_rate, s)
        st.spectra[fid] = SpectraEntry(fid, ds.freqs, ds.times, ds.spec, avg, masks, e.header.center_freq,
                                       e.header.sample_rate, hit, s.model_dump())
        hits += hit
        progress((i + 1) / n, f"{Path(e.path).name}: done" + (" (from cache)" if hit else ""))
    st.stale.discard("spectra")
    return {"files": file_ids, "cache_hits": hits}


# --- diagnostic -----------------------------------------------------------------------------------

def _need_spectra(st: State, fid: str | None, what: str) -> SpectraEntry:
    if fid is None:
        raise ApiError(409, "NO_CALIBRATOR", f"the session has no {what} file; set a file's role first", step="spectra")
    ent = st.spectra.get(fid)
    if ent is None:
        raise ApiError(409, "NO_SPECTRA", f"run the spectra step for the {what} file first", step="spectra", target=fid)
    return ent


def compute_diagnostic(st: State) -> dict[str, Any]:
    hot_id, cold_id = observation_ids(st)
    hot, cold = _need_spectra(st, hot_id, "hot"), _need_spectra(st, cold_id, "cold")
    _same_axis(hot, cold)
    s = spectra_settings(st)
    d: DiagnosticResult = instrument_diagnostic(hot.freqs, hot.center_freq, hot.avg.mean, cold.avg.mean, hot.masks.edge_ok & cold.masks.edge_ok, s.dc_mask_khz)
    files, emission = [], {}
    for fid, p in st.pointing.items():
        if p.role != "sky":
            continue
        e = st.store.file(fid)
        files.append(dict(id=fid, name=Path(e.path).name, l_deg=p.summary["l_deg"], vcorr_kms=p.lsr["total_kms"]))
        emission[fid] = _emission_for(st, p.summary["l_deg"])[0]
    table, dc_flags = dc_velocity_table(hot.center_freq, files, [tuple(x) for x in d.suggested_spurs_khz], emission)
    return dict(offset_khz=d.offset_khz, ratio=d.ratio, step=d.step, ripple=dict(period_khz=d.ripple.period_khz, amplitude=d.ripple.amplitude),
                suggested_spurs_khz=[list(x) for x in d.suggested_spurs_khz], dc_table=table,
                flags=[f.model_dump(mode="json") for f in d.flags + dc_flags], hot_id=hot_id, cold_id=cold_id)


def _same_axis(a: SpectraEntry, b: SpectraEntry) -> None:
    if a.freqs.shape != b.freqs.shape or not np.allclose(a.freqs, b.freqs):
        raise ApiError(422, "AXIS_MISMATCH", "the hot and cold files do not share a frequency axis (different centre frequency, rate or FFT length)", step="calibration")


def _emission_for(st: State, l_deg: float) -> tuple[tuple[float, float], bool]:
    given = line_settings(st).emission_vrange_kms
    if given is not None:
        return (float(given[0]), float(given[1])), True
    return default_emission_vrange(l_deg)


# --- calibration -----------------------------------------------------------------------------------

def run_calibration(st: State) -> CalibrationEntry:
    hot_id, cold_id = observation_ids(st)
    hot, cold = _need_spectra(st, hot_id, "hot"), _need_spectra(st, cold_id, "cold")
    _same_axis(hot, cold)
    pc = st.pointing.get(cold_id)
    if pc is None:
        raise ApiError(409, "NO_POINTING", "run the pointing step first: the cold field's own local H I needs its LSR correction", step="pointing", target=cold_id)
    cs = calibration_settings(st)
    prof = st.store.profile.calibration
    valid = hot.masks.usable & cold.masks.usable
    cold_v = velocity_axis(cold.freqs, pc.lsr["total_kms"])
    cal = calibrate_loads(hot.freqs, hot.avg.mean, cold.avg.mean, valid, cold_v, cs, profile_temps=(prof.t_hot_k, prof.t_cold_k))
    sens = None
    for fid, ent in st.spectra.items():
        if st.store.file(fid).role == "sky":
            sens = sensitivity(hot.avg.mean, cold.avg.mean, valid, cold_v, ent.avg.mean, cs, hot.freqs, hot.center_freq,
                               spectra_settings(st).dc_mask_khz)
            break
    prov = make_provenance(calibrate_loads, settings=cs.model_dump(), inputs=dict(hot=hot_id, cold=cold_id),
                           formula=r"G=\frac{P_{hot}-P_{cold}}{T_{hot}-T_{cold}},\; T_{rx}=\frac{P_{cold}}{G}-T_{cold},\; T=\frac{P_{on}}{G}-T_{rx}",
                           references=["SavitzkyGolay1964"])
    out = CalibrationEntry(cal, cs, hot_id, cold_id, sens, prov.model_dump(mode="json"))
    st.calibration = out
    st.stale.discard("calibration")
    return out


# --- line ------------------------------------------------------------------------------------------

def run_line(st: State, file_ids: list[str] | None) -> list[str]:
    ce = st.calibration
    if ce is None:
        raise ApiError(409, "NO_CALIBRATION", "run the calibration step first", step="calibration")
    ls = line_settings(st)
    sset = spectra_settings(st)
    ids = file_ids or [f for f in st.spectra if st.store.file(f).role == "sky"]
    if not ids:
        raise ApiError(409, "NO_SKY_SPECTRA", "no sky file has spectra yet", step="spectra")
    done = []
    for fid in ids:
        ent = _need_spectra(st, fid, "sky")
        p = st.pointing.get(fid)
        if p is None:
            raise ApiError(409, "NO_POINTING", "run the pointing step first", step="pointing", target=fid)
        if ent.freqs.shape != ce.cal.freqs.shape:
            raise ApiError(422, "AXIS_MISMATCH", "sky file and calibration have different frequency axes", step="line", target=fid)
        T = calibrate_sky(ent.avg.mean, ce.cal, ce.settings, ent.center_freq, sset.dc_mask_khz)
        usable = ent.masks.usable & np.isfinite(T)
        v = velocity_axis(ent.freqs, p.lsr["total_kms"])
        l_deg = p.summary["l_deg"]
        emission, verified = _emission_for(st, l_deg)
        flags: list[Flag] = list(ent.avg.flags)
        vdc = v_of_dc(ent.center_freq, p.lsr["total_kms"])
        if emission[0] <= vdc <= emission[1]:
            flags.append(make_flag("DC_IN_EMISSION", f"DC at v_LSR = {vdc:+.1f} km/s lies inside the emission range {emission[0]:g}..{emission[1]:g} km/s", target=fid))
        bc = band_cut_flag(v, usable, emission)
        if bc:
            flags.append(bc)
        try:
            base = choose_baseline_windows(v, usable, vdc, ls, emission, sset.dc_mask_khz)
            T_line, baseline, rms = subtract_baseline(v, T, base.mask, ls.baseline_order)
        except ValueError as exc:
            raise ApiError(422, "BASELINE_FAILED", str(exc), step="line", target=fid)
        flags += base.flags
        Ts = smooth(T_line, usable, ls.smooth_channels)
        rms_raw = rms
        rms = float(np.std(Ts[base.mask & usable]))       # noise of the smoothed spectrum on the baseline, as in outer_rotation_v2 (e["rms"])
        cs_ = component_settings(st, ls, emission)
        comps = []
        for c in decompose(v, Ts, usable, rms, cs_):
            c, cf = flag_component(c, v, usable, cs_)
            c["flags"] = [f.model_dump(mode="json") for f in cf]
            flags += cf
            comps.append(c)
        prov = make_provenance(subtract_baseline, settings=ls.model_dump(), inputs=dict(file=fid, calibration=[ce.hot_id, ce.cold_id]),
                               formula=r"T_{line}=T-\sum_k a_k (v/100)^k")
        st.line[fid] = dict(
            file_id=fid, l_deg=l_deg, v=v, T_cal=T, baseline=baseline, T_line=T_line, T_smooth=Ts, usable=usable, base_mask=base.mask,
            windows=base.windows, baseline_width_kms=base.width_kms, rms_k=rms, rms_unsmoothed_k=rms_raw, emission_vrange=list(emission), emission_verified=verified,
            v_dc=vdc, summary=line_summary(v, Ts, usable, emission), components=comps, flags=[f.model_dump(mode="json") for f in flags],
            provenance=prov.model_dump(mode="json"), component_settings=cs_.model_dump())
        done.append(fid)
    st.stale.discard("line")
    return done


# --- rotation ---------------------------------------------------------------------------------------

REFERENCE_R_KPC = np.round(np.arange(0.25, 20.01, 0.05), 2)


def rotation_settings(st: State) -> RotationSettings:
    return RotationSettings.model_validate({"constants": st.store.constants_key, **st.store.session.settings.get("rotation", {})})


def tangent_settings(st: State) -> TangentSettings:
    s = TangentSettings.model_validate(st.store.session.settings.get("tangent", {}))
    return s if s.pointing_error_deg is not None else s.model_copy(update={"pointing_error_deg": st.store.profile.antenna.pointing_error_deg})


def outer_settings(st: State) -> OuterSettings:
    return OuterSettings.model_validate(st.store.session.settings.get("outer", {}))


def rotation_settings_all(st: State) -> dict[str, dict]:
    return {"rotation": rotation_settings(st).model_dump(mode="json"), "tangent": tangent_settings(st).model_dump(mode="json"),
            "outer": outer_settings(st).model_dump(mode="json")}


def pointing_spectrum(st: State, fid: str) -> PointingSpectrum:
    r, p = st.line.get(fid), st.pointing.get(fid)
    if r is None or p is None:
        raise ApiError(409, "NO_LINE", "run the line step for this pointing first", step="line", target=fid)
    dc_half = spectra_settings(st).dc_mask_khz * 1e3 / F0_HZ * C_KMS
    return PointingSpectrum(fid, r["l_deg"], p.summary["b_deg"], r["v"], r["T_smooth"], r["usable"], r["rms_k"], r["v_dc"], dc_half, r["components"])


def run_rotation(st: State, method: str, file_ids: list[str] | None) -> dict[str, Any]:
    m = METHODS.get(method)
    if m is None:
        raise ApiError(404, "UNKNOWN_METHOD", f"no rotation method {method!r}", step="rotation")
    ids = list(st.line) if file_ids is None else file_ids
    if not ids:
        raise ApiError(409, "NO_LINE", "run the line step first, and choose at least one pointing", step="line")
    pointings = [pointing_spectrum(st, fid) for fid in ids]
    rs = rotation_settings(st)
    ms = tangent_settings(st) if m.settings_step == "tangent" else outer_settings(st)
    res = m.run(pointings, rs.resolve(), ms)
    formula = (r"R=R_0|\sin l|,\; \Theta=\pm V_t+(V_0+\Delta V)|\sin l|" if m.settings_step == "tangent" else
               r"R^2=R_0^2+d^2\cos^2 b-2R_0 d\cos b\cos l,\; \Theta=\frac{R}{R_0}\left(\frac{v}{\sin l\cos b}+V_0\right)")
    prov = make_provenance(m.run, settings={**rs.model_dump(), **ms.model_dump()}, inputs=dict(pointings=ids), formula=formula, references=list(m.citations))
    c = res.constants
    st.rotation = dict(
        method=method, file_ids=ids, constants=dict(key=c.key, r0_kpc=c.r0_kpc, v0_kms=c.v0_kms, lsr_peculiar_kms=c.lsr_peculiar_kms),
        points=res.points, details=res.details, flags=[f.model_dump(mode="json") for f in res.flags], provenance=prov.model_dump(mode="json"))
    st.stale.discard("rotation")
    st.store.remember("rotation", dict(method=method, file_ids=ids))
    return st.rotation


def reference_curves() -> list[dict[str, Any]]:
    return [dict(key=c.key, label=c.label, constants=c.constants, valid_r_kpc=list(c.valid_r_kpc), citation=c.citation,
                 r_kpc=REFERENCE_R_KPC.tolist(), theta_kms=np.round(c.theta(REFERENCE_R_KPC), 2).tolist()) for c in REFERENCES.values()]
