"""Numbers for the 21 cm lesson (spec 12): what the open session has measured so far. Computes nothing new.

Without a session, or before a step has run, the entry is null or empty and the lesson shows a labelled example instead."""

from __future__ import annotations

from fastapi import APIRouter, Request

from h1explorer.core.constants import GALACTIC_CONSTANTS
from h1explorer.server import processing as P
from h1explorer.server.deps import State, state

router = APIRouter(prefix="/learn")


def _pointing(st: State, fid: str) -> dict:
    p, e, line = st.pointing[fid], st.store.file(fid), st.line.get(fid)
    s = line["summary"] if line else {}
    return dict(file_id=fid, l_deg=p.summary["l_deg"], b_deg=p.summary["b_deg"],
                barycentric_kms=p.lsr["barycentric_kms"], solar_kms=p.lsr["solar_kms"], total_kms=p.lsr["total_kms"],
                center_freq_hz=e.header.center_freq, sample_rate_hz=e.header.sample_rate,
                v_dc_kms=P.v_of_dc(e.header.center_freq, p.lsr["total_kms"]),
                v_peak_kms=s.get("v_peak_kms"), peak_k=s.get("peak_k"), integral_k_kms=s.get("integral_k_kms"), n_h_cm2=s.get("n_h_cm2"))


@router.get("/numbers")
def numbers(request: Request):
    st = state(request)
    if st.store.session is None:
        return dict(session=False, constants=None, receiver=None, pointings=[], rotation=None)
    r0, v0 = GALACTIC_CONSTANTS[st.store.constants_key]
    s, c = P.spectra_settings(st), P.calibration_settings(st)
    receiver = dict(nfft=s.nfft, edge_fraction=s.edge_fraction, dc_mask_khz=s.dc_mask_khz, t_hot_k=c.t_hot_k, t_cold_k=c.t_cold_k,
                    t_rx_k=st.calibration.cal.t_rx_median if st.calibration else None)
    rot = st.rotation and dict(
        method=st.rotation["method"], constants=st.rotation["constants"],
        points=[{k: p[k] for k in ("l_deg", "r_kpc", "theta_kms", "theta_lo", "theta_hi")} for p in st.rotation["points"]])
    return dict(session=True, constants=dict(key=st.store.constants_key, r0_kpc=r0, v0_kms=v0), receiver=receiver,
                pointings=[_pointing(st, f) for f, p in st.pointing.items() if p.role == "sky"], rotation=rot)
