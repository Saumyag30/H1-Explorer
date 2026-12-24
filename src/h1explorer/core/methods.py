"""The methods text of an export (spec 07 section 5): what was done, with every setting and where its value comes from.

The text only states what the session holds. Where a value has no published source it says whose choice it was: the
instrument profile (with the note kept there), the app's default, or the observer.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePath, PureWindowsPath
from typing import Any

from pydantic import BaseModel

from h1explorer import __version__
from h1explorer.core.calibration import Calibration, CalibrationSettings
from h1explorer.core.citations import CITATIONS, CONSTANTS_CITATION
from h1explorer.core.components import ComponentSettings
from h1explorer.core.constants import C_KMS, F0_HZ, GALACTIC_CONSTANT_SOURCES
from h1explorer.core.demo import is_demo
from h1explorer.core.io.profile import InstrumentProfile
from h1explorer.core.line import LineSettings
from h1explorer.core.models import Session
from h1explorer.core.pointing import PointingResult, PointingSettings
from h1explorer.core.rotation import METHODS, OuterSettings, RotationSettings, TangentSettings
from h1explorer.core.rotation.tangent import MAX_ABS_B_DEG
from h1explorer.core.spectra import SpectraSettings


@dataclass
class MethodsText:
    markdown: str
    citations: list[str] = field(default_factory=list)      # keys, in order of first use


@dataclass
class MethodsInput:
    session: Session
    profile: InstrumentProfile
    pointing: dict[str, PointingResult]
    calibration: Calibration | None
    hot_id: str | None
    cold_id: str | None
    line: dict[str, dict[str, Any]]
    rotation: dict[str, Any] | None
    settings: dict[str, BaseModel]          # effective settings by group: pointing, spectra, calibration, line, rotation, tangent, outer


MODELS: dict[str, tuple[str, type[BaseModel]]] = {
    "pointing": ("Pointing", PointingSettings), "spectra": ("Spectra", SpectraSettings), "calibration": ("Calibration", CalibrationSettings),
    "line": ("Baseline and smoothing", LineSettings), "components": ("Gaussian components", ComponentSettings),
    "rotation": ("Constants", RotationSettings), "tangent": ("Tangent point", TangentSettings), "outer": ("Outer Galaxy", OuterSettings)}

# Settings whose default comes from the instrument profile: (group, name) -> (table, field) there.
FROM_PROFILE = {
    ("pointing", "pointing_offset_alt_deg"): ("antenna", "pointing_offset_alt_deg"), ("pointing", "pointing_offset_az_deg"): ("antenna", "pointing_offset_az_deg"),
    ("spectra", "edge_fraction"): ("receiver", "edge_fraction"), ("spectra", "dc_mask_khz"): ("receiver", "dc_mask_khz"), ("spectra", "spurs_khz"): ("receiver", "spurs_khz"),
    ("calibration", "t_hot_k"): ("calibration", "t_hot_k"), ("calibration", "t_cold_k"): ("calibration", "t_cold_k"),
    ("tangent", "pointing_error_deg"): ("antenna", "pointing_error_deg")}


def _show(v: Any) -> str:
    if v is None:
        return "not set"
    if v == [] or v == ():
        return "none"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, (list, tuple)):
        return "; ".join(_show(x) for x in v) if isinstance(v[0], (list, tuple)) else " to ".join(_show(x) for x in v)
    return f"{v:g}" if isinstance(v, float) else str(v)


def _name(path: str) -> str:
    return PureWindowsPath(path).name if "\\" in path else PurePath(path).name


def _span(values: list[float], unit: str, digits: int = 1) -> str:
    lo, hi = min(values), max(values)
    return f"{lo:.{digits}f} {unit}" if round(lo, digits) == round(hi, digits) else f"{lo:.{digits}f} to {hi:.{digits}f} {unit}"


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}" + ("" if n == 1 else "s")


class _Text:
    def __init__(self) -> None:
        self.keys: list[str] = []

    def cite(self, *keys: str) -> str:
        for k in keys:
            if k not in self.keys:
                self.keys.append(k)
        return "(" + "; ".join(CITATIONS[k].short for k in keys) + ")"


def _setting_rows(i: MethodsInput, group: str) -> list[str]:
    model = MODELS[group][1]
    values = i.settings[group].model_dump(mode="json")
    given = i.session.settings.get(group, {})
    out = []
    for name, f in model.model_fields.items():
        value, default = values[name], f.get_default(call_default_factory=True)
        default = list(map(list, default)) if isinstance(default, list) else list(default) if isinstance(default, tuple) else default
        note = f.description or ""
        if group == "calibration" and name in ("hot_file", "cold_file"):
            fid = i.hot_id if name == "hot_file" else i.cold_id
            shown = next((_name(e.path) for e in i.session.files if e.id == fid), "none")
            source = "Chosen by the observer." if value else "Chosen by the app."
        else:
            shown = _show(value)
            where = FROM_PROFILE.get((group, name))
            if where:
                table = getattr(i.profile, where[0])
                base = getattr(table, where[1])
                base = [list(x) for x in base] if isinstance(base, list) else base
                shown = _show(base if value is None else value)
                if value is None or value == base:
                    said = i.profile.sources.get(".".join(where))
                    source = "Instrument profile" + (f": {said}" if said else ".")
                else:
                    source = f"Set by the observer; the instrument profile has {_show(base)}."
            elif value == default:
                source = "App default."
            elif name in given and given[name] is not None and not (group == "rotation" and name == "constants"):
                source = f"Set by the observer; the app default is {_show(default)}."
            elif group == "components":
                source = "Follows the emission range and the smoothing."
            else:
                source = "Chosen for this session."
        out.append("| " + " | ".join(str(x).replace("|", "\\|").replace("\n", " ") for x in (f.title or name, shown, source, note)) + " |")
    return out


def write_methods(i: MethodsInput) -> MethodsText:
    t = _Text()
    s, prof = i.session, i.profile
    ps, ss, cs, ls, cc, rs, ts, os_ = (i.settings[k] for k in MODELS)
    files = {e.id: e for e in s.files}
    ids = [e.id for e in s.files if e.id in i.line and e.id in i.pointing]
    used = [files[f] for f in ids]
    P: list[str] = []
    para = lambda *x: P.append(" ".join(y for y in x if y))
    P.append(f"# Methods: {s.settings['session']['name']}")
    para(f"Written by H1 Explorer {__version__} from the settings of this session. Check it before you publish it.")

    if is_demo(s):
        para("**These recordings are computer-generated demo data, not observations.**")

    # observations
    P.append("## Observations")
    h = [e.header for e in used]
    rates = sorted({x.sample_rate for x in h})
    centres = sorted({x.center_freq for x in h})
    first, last = min(x.start_time for x in h), max(x.start_time for x in h)
    when = f"on {first[:10]}" if first[:10] == last[:10] else f"from {first[:10]} to {last[:10]}"
    a = prof.antenna
    para(f"We recorded {_count(len(used), 'pointing')} {when} (UTC) with a {a.kind} of {a.hpbw_deg:g}° half-power beam width at latitude {prof.site.lat_deg:.4f}°, longitude {prof.site.lon_deg:.4f}°, height {prof.site.height_m:g} m.",
         f"Each recording holds {_span([x.duration_s for x in h], 's')} of {'/'.join(map(str, sorted({x.bits for x in h})))}-bit complex samples at {', '.join(f'{r / 1e6:g}' for r in rates)} MS/s,",
         f"centred on {', '.join(f'{c / 1e6:.4f}' for c in centres)} MHz ({prof.receiver.mode} receiver).",
         f"The pointings cover l = {_span([i.pointing[f].summary['l_deg'] for f in ids], 'deg')} and b = {_span([i.pointing[f].summary['b_deg'] for f in ids], 'deg')}.")

    # pointing
    P.append("## Pointing and velocities")
    off = [getattr(ps, k) if getattr(ps, k) is not None else getattr(a, k) for k in ("pointing_offset_alt_deg", "pointing_offset_az_deg")]
    para(f"Altitude and azimuth were converted to ICRS and Galactic coordinates at the middle of each recording with astropy {t.cite('astropy')}, without refraction.",
         f"A pointing offset of {off[0]:g}° in altitude and {off[1]:g}° in azimuth was added." if any(off) else "No pointing offset was applied.",
         f"Velocities use the radio definition, v = c (f0 − f) / f0, with f0 = {F0_HZ / 1e6:.9f} MHz,",
         ("and refer to the kinematic local standard of rest, in which the Sun moves at 20 km/s toward RA 18h, Dec +30° (B1900)."
          if ps.lsr_frame == "lsrk" else f"and refer to the dynamical local standard of rest with the solar motion of {CITATIONS['Schoenrich2010'].short} {t.cite('Schoenrich2010')}."))

    # spectra
    P.append("## Spectra")
    dv = rates[0] / ss.nfft / F0_HZ * C_KMS
    para(f"Each recording was cut into rows of {ss.chunk_s:g} s. Every row is a Welch average {t.cite('Welch1967')} of {ss.nfft}-point spectra with a {ss.window} window and {100 * ss.overlap:g} % overlap" + (", after removing the row's mean sample." if ss.remove_chunk_mean else "."),
         f"The channel width is {rates[0] / ss.nfft / 1e3:.2f} kHz, or {dv:.2f} km/s.")
    rej = [x for x, on in ((f"rows whose median power is more than {ss.rfi_nsigma:g} robust standard deviations from the median row were dropped", ss.rfi_row_reject),
                           (f"single cells more than {ss.rfi_nsigma:g} robust standard deviations from their channel's median were left out", ss.rfi_cell_clip)) if on]
    para("Against interference, " + " and ".join(rej) + ", before averaging in time." if rej else "No interference rejection was applied before averaging in time.",
         f"We removed {100 * ss.edge_fraction:g} % of the band at each edge,",
         (f"masked ±{ss.dc_mask_khz:g} kHz around the centre frequency" if ss.dc_mode == "mask" else f"interpolated across ±{ss.dc_mask_khz:g} kHz around the centre frequency"),
         f"and masked the offsets {_show(ss.spurs_khz)} kHz." if ss.spurs_khz else "and masked no other channels.",
         f"Only {ss.time_range_s[0]:g} to {ss.time_range_s[1]:g} s of each recording were used." if ss.time_range_s else "")

    # calibration
    P.append("## Calibration")
    c = i.calibration
    cold = i.pointing.get(i.cold_id or "")
    para(f"The temperature scale comes from a hot load ({prof.calibration.hot_method}, {cs.t_hot_k:g} K) and a cold field ({prof.calibration.cold_method}, {cs.t_cold_k:g} K" + (f", at l = {cold.summary['l_deg']:.1f}°, b = {cold.summary['b_deg']:.1f}°" if cold else "") + "):",
         "G = (P_hot − P_cold) / (T_hot − T_cold), T_rx = P_cold / G − T_cold and T = P / G − T_rx.",
         "Both load temperatures were measured." if cs.load_temps_measured else "**Both load temperatures are estimates, not measurements, so the temperature scale carries their error.**")
    para(f"The load spectra were smoothed with a Savitzky-Golay filter {t.cite('SavitzkyGolay1964')} of order {cs.gain_smoothing_order} over {cs.gain_smoothing_khz:g} kHz.",
         (f"The cold field's own hydrogen, |v_LSR| < {cs.cold_hi_mask_kms:g} km/s, was replaced by a polynomial of order {cs.cold_hi_interp_order} fitted to the {cs.cold_hi_pad_kms:g} km/s on either side." if cs.remove_cold_hi else "Hydrogen in the cold field was not removed."),
         f"The median receiver temperature, with spillover, is {c.t_rx_median:.0f} K, and the median ratio of hot to cold power is {c.y_factor:.2f}." if c else "")

    # line
    P.append("## Hydrogen line")
    ranges: dict[tuple, list[str]] = {}
    for f in ids:
        ranges.setdefault((*i.line[f]["emission_vrange"], i.line[f]["emission_verified"]), []).append(f)
    em = "; ".join(f"{lo:g} to {hi:g} km/s ({_count(len(q), 'pointing')})" for (lo, hi, _), q in ranges.items())
    if ls.baseline_mode == "manual":
        base = f"in the windows {_show(ls.manual_windows_kms)} km/s"
    else:
        base = f"to the usable channels outside the emission range, {em}" + (", on the same side of the centre frequency as the emission where one side is clean" if ls.baseline_same_side_of_dc else "") + f", and at least {ls.base_dc_gap_kms:g} km/s from the masked centre"
    para(f"A polynomial of order {ls.baseline_order} was fitted {base}, and subtracted.",
         f"The baselines cover {_span([i.line[f]['baseline_width_kms'] for f in ids], 'km/s', 0)}.",
         "The emission range used for l = 180° to 360° is a default that has not been checked against data." if any(not k[2] for k in ranges) else "",
         f"The spectra were then averaged over {ls.smooth_channels} channels. Their noise on the baseline is {_span([i.line[f]['rms_k'] for f in ids], 'K', 2)}." if ls.smooth_channels > 1 else f"The spectra were not smoothed. Their noise on the baseline is {_span([i.line[f]['rms_k'] for f in ids], 'K', 2)}.")
    para(f"Up to {cc.max_components} Gaussian components were fitted to each line, adding one while the residual peak exceeded {cc.min_peak_sigma:g} times the noise, with standard deviations between {cc.sigma_bounds_kms[0]:g} and {cc.sigma_bounds_kms[1]:g} km/s.")

    # rotation
    P.append("## Rotation curve")
    groups = ["pointing", "spectra", "calibration", "line", "components"]
    if i.rotation is None:
        para("No rotation curve was computed in this session.")
    else:
        r = i.rotation
        m, k = METHODS[r["method"]], r["constants"]
        groups += ["rotation", m.settings_step]
        src = GALACTIC_CONSTANT_SOURCES.get(k["key"])
        para(f"We used R0 = {k['r0_kpc']:g} kpc and V0 = {k['v0_kms']:g} km/s" + (f" {t.cite(CONSTANTS_CITATION[k['key']])}; the set is {src}." if src else ", chosen by the observer."),
             f"A peculiar motion of the local standard of rest of {k['lsr_peculiar_kms']:g} km/s was added to V0." if k["lsr_peculiar_kms"] and m.settings_step == "tangent" else "")
        n = f"The method gave {_count(len(r['points']), 'point')} from {_count(len(r['file_ids']), 'selected pointing')}; {_count(sum(p['flagged'] for p in r['points']), 'point')} with a warning."
        if m.settings_step == "tangent":
            search = (f"scanning from high velocity inward for {ts.min_run} channels in a row above" if ts.edge_search == "from_high_velocity" else f"walking outward from the strongest peak until {ts.min_run} channels in a row fall below")
            para(f"For 0° < l < 90° and 270° < l < 360° with |b| < {MAX_ABS_B_DEG:g}°, the terminal velocity V_t gives R = R0 |sin l| and Θ = |V_t| + V0 |sin l|, for gas on circular orbits.",
                 f"We found the edge of the line by {search} {ts.threshold_sigma:g} times the noise {t.cite('Clemens1985')}.",
                 (f"V_t is the centre of an error function fitted from {ts.fit_below_kms:g} km/s below to {ts.fit_above_kms:g} km/s above that edge {t.cite('McClureGriffiths2016')}." if r["method"] == "tangent_erfc"
                  else f"V_t is that edge{f', less {ts.dispersion_kms:g} km/s for velocity dispersion' if ts.dispersion_kms else ''}. It reads high when the edge is wide."))
            para(f"The errors combine the fit error{f', {ts.v_sys_err_kms:g} km/s of systematic error' if ts.v_sys_err_kms else ''} and a pointing error of {ts.pointing_error_deg or 0:g}° in l.",
                 f"No correction was made for the {a.hpbw_deg:g}° beam, which blends gas from different longitudes.", n)
        else:
            cats = [x for x, on in ((f"maser parallaxes {t.cite('Xu2023')}" if os_.use_masers else "", os_.use_masers), (f"stellar distances {t.cite('Russeil2003')}" if os_.use_stellar else "", os_.use_stellar)) if on]
            para(f"Outside the solar circle the distance has to come from elsewhere {t.cite('Fich1989')}. We took it from published {' and '.join(cats) or 'catalogues (none selected)'} of star-forming regions within {os_.beam_half_deg:g}° of each pointing,",
                 f"and the velocity from the Gaussian component nearest to the object's own velocity, if within {os_.match_kms:g} km/s.",
                 f"Objects slower than {os_.min_abs_vcat_kms:g} km/s were skipped, because local gas has the same velocity in every direction.")
            para("Then R² = R0² + d² cos² b − 2 R0 d cos b cos l and Θ = (R / R0) (v / (sin l cos b) + V0), for circular orbits.",
                 f"Medians and 16th to 84th percentiles come from {os_.n_mc} Monte Carlo draws per object (seed {os_.seed}) of the distance and the velocity, with {os_.v_random_kms:g} km/s of random cloud motion added in quadrature.", n)
        para(f"The published curves shown for comparison {t.cite('Clemens1985', 'Eilers2019', 'Reid2019')} are not part of the measurement. The last one has the form of the universal rotation curve {t.cite('Persic1996')}.",
             "A curve is only directly comparable with points that use the same R0 and V0.")
    para(f"The computations used NumPy, SciPy and Astropy {t.cite('numpy', 'scipy', 'astropy')}.")

    P.append("## Settings")
    para("\"App default\" means the value the app starts with; `docs/spec` in the source code explains each one.")
    for g in groups:
        P.append(f"### {MODELS[g][0]}")
        P.append("\n".join(["| Setting | Value | Where it comes from | What it does |", "| --- | --- | --- | --- |", *_setting_rows(i, g)]))
    P.append("## Acknowledgements")
    if "Russeil2003" in t.keys:
        para("This research has made use of the VizieR catalogue access tool, CDS, Strasbourg, France (DOI: 10.26093/cds/vizier).")
    para("If you publish the sky map: its background is from the HI4PI survey (HI4PI Collaboration 2016, A&A 594, A116).",
         "The Parkes Radio Telescope is part of the Australia Telescope National Facility, managed by CSIRO. The EBHIS data are from the 100-m telescope of the MPIfR at Effelsberg, funded by the DFG under grants KE757/7-1 to 7-3.")
    P.append("## References")
    P.append("\n".join(f"- {CITATIONS[k].full}" for k in t.keys))
    return MethodsText("\n\n".join(P) + "\n", t.keys)


__all__ = ["MethodsInput", "MethodsText", "write_methods"]
