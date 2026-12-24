"""Collects the results of the open session for core.export and core.methods. Holds no science."""

from __future__ import annotations

from importlib import resources
from pathlib import Path

from h1explorer.core.export import ExportData, file_name
from h1explorer.core.methods import MethodsInput, MethodsText, write_methods
from h1explorer.core.pointing import PointingSettings
from h1explorer.core.provenance import make_provenance
from h1explorer.core.rotation import METHODS
from h1explorer.core.spectra import dynamic_spectrum, robust_average
from h1explorer.server import processing as P
from h1explorer.server.deps import ApiError, State

RESULT_STEPS = ("pointing", "spectra", "calibration", "line", "rotation")


def stale_steps(st: State) -> list[str]:
    """Steps with results on show that no longer match the settings; an export of them would contradict its own methods text."""
    have = dict(pointing=st.pointing, spectra=st.spectra, calibration=st.calibration, line=st.line, rotation=st.rotation)
    return [k for k in RESULT_STEPS if k in st.stale and have[k]]


def exports_root(st: State) -> Path:
    return Path(st.store.session.workspace_dir) / "exports"


def _methods(st: State) -> MethodsText:
    ls = P.line_settings(st)
    ids = list(st.line)
    first = st.line[ids[0]]
    hot, cold = P.observation_ids(st)
    return write_methods(MethodsInput(
        session=st.store.session, profile=st.store.profile, pointing=dict(st.pointing), calibration=st.calibration.cal if st.calibration else None, hot_id=hot, cold_id=cold,
        line=dict(st.line), rotation=st.rotation,
        settings=dict(pointing=PointingSettings.model_validate(st.store.session.settings.get("pointing", {})), spectra=P.spectra_settings(st), calibration=P.calibration_settings(st), line=ls,
                      components=P.component_settings(st, ls, tuple(first["emission_vrange"])), rotation=P.rotation_settings(st), tangent=P.tangent_settings(st), outer=P.outer_settings(st))))


def methods_text(st: State) -> MethodsText:
    if not any(f in st.pointing for f in st.line):
        raise ApiError(409, "NO_LINE", "run the Spectra step first", step="export")
    return _methods(st)


def collect(st: State) -> ExportData:
    s = st.store.session
    ts = P.tangent_settings(st)
    ids = [f for f in st.line if f in st.pointing]
    edges = METHODS["tangent_erfc"].run([P.pointing_spectrum(st, f) for f in ids], P.rotation_settings(st).resolve(), ts) if ids else None
    names = {e.id: file_name(e.path) for e in s.files}
    spectra = {f: dict(fft=make_provenance(dynamic_spectrum, settings=e.settings, inputs=dict(file=f, name=names[f]), formula=r"P(f)=\langle|\mathrm{FFT}(w\,x)|^2\rangle/\sum w^2", references=["Welch1967"]).model_dump(mode="json"),
                       average=make_provenance(robust_average, settings=e.settings, inputs=dict(file=f)).model_dump(mode="json")) for f, e in st.spectra.items()}
    steps = dict(pointing={f: p.provenance for f, p in st.pointing.items()}, spectra=spectra, calibration=st.calibration.provenance if st.calibration else None,
                 line={f: dict(r["provenance"], components=r["component_settings"]) for f, r in st.line.items()}, rotation=st.rotation["provenance"] if st.rotation else None)
    image = Path(str(resources.files("h1explorer") / "web" / "sky" / "hi4pi.png"))
    return ExportData(session=s.model_copy(deep=True), pointing=dict(st.pointing), flagged_fraction={f: e.avg.flagged_fraction for f, e in st.spectra.items()},
                      calibration=st.calibration.cal if st.calibration else None, line=dict(st.line), rotation=st.rotation, edges=edges, tangent=ts,
                      methods=_methods(st) if ids else None, steps_provenance=steps, sky_image=image)
