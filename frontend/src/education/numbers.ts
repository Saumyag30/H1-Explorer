import { useEffect, useState } from "react";
import { get } from "../api/client";
import { useApp } from "../store/app";
import { useProcess } from "../store/process";

/** Answer of GET /api/learn/numbers. */
export interface LearnPointing {
  file_id: string; l_deg: number; b_deg: number; barycentric_kms: number; solar_kms: number; total_kms: number;
  center_freq_hz: number; sample_rate_hz: number; v_dc_kms: number;
  v_peak_kms: number | null; peak_k: number | null; integral_k_kms: number | null; n_h_cm2: number | null;
}
export interface CurvePoint { l_deg: number; r_kpc: number; theta_kms: number; theta_lo: number; theta_hi: number }
export interface LearnAnswer {
  session: boolean;
  constants: { key: string; r0_kpc: number; v0_kms: number } | null;
  receiver: { nfft: number; edge_fraction: number; dc_mask_khz: number; t_hot_k: number; t_cold_k: number; t_rx_k: number | null } | null;
  pointings: LearnPointing[];
  rotation: { method: string; constants: { r0_kpc: number; v0_kms: number }; points: CurvePoint[] } | null;
}

/** What a scene gets. Each group says whether it comes from the open session (`own`) or is an example. */
export interface Numbers {
  pointing: LearnPointing & { own: boolean };
  line: { own: boolean; v_peak_kms: number; integral_k_kms: number; n_h_cm2: number };
  receiver: { own: boolean; nfft: number; edge_fraction: number; t_hot_k: number; t_cold_k: number; t_rx_k: number; ownTrx: boolean };
  galaxy: { own: boolean; r0: number; v0: number };
  curve: { own: boolean; r0: number; v0: number; points: CurvePoint[] };
  longitudes: number[];                  // of the open session; empty without one
}

const R0 = 8.122, V0 = 229;              // eilers2019; used when no session chooses the constants
const RAD = Math.PI / 180;
/** Example values, always labelled "example" on screen. The three velocities are what core/lsr.py gives for l = 50, b = 0,
 *  2026-10-24 12:45 UTC at the default profile's site; the rotation points are placed on the Eilers et al. line. */
export const EXAMPLE: Numbers = {
  pointing: { own: false, file_id: "", l_deg: 50, b_deg: 0, barycentric_kms: -23.89, solar_kms: 18.34, total_kms: -5.56, center_freq_hz: 1420e6, sample_rate_hz: 2.4e6, v_dc_kms: 80.08, v_peak_kms: null, peak_k: null, integral_k_kms: null, n_h_cm2: null },
  line: { own: false, v_peak_kms: 10, integral_k_kms: 3000, n_h_cm2: 1.823e18 * 3000 },
  receiver: { own: false, nfft: 2048, edge_fraction: 0.11, t_hot_k: 270, t_cold_k: 15, t_rx_k: 100, ownTrx: false },
  galaxy: { own: false, r0: R0, v0: V0 },
  curve: { own: false, r0: R0, v0: V0, points: [40, 45, 50, 55, 60, 65, 70, 75, 80].map((l) => { const r = R0 * Math.sin(l * RAD); return { l_deg: l, r_kpc: r, theta_kms: 229 - 1.7 * (r - 8.122), theta_lo: 0, theta_hi: 0 }; }) },
  longitudes: [],
};

export function resolve(a: LearnAnswer | null, selectedId: string | null): Numbers {
  if (!a?.session) return EXAMPLE;
  const p = a.pointings.find((x) => x.file_id === selectedId) ?? a.pointings[0];
  const lined = p && p.v_peak_kms !== null && p.integral_k_kms !== null && p.n_h_cm2 !== null;
  return {
    pointing: p ? { ...p, own: true } : EXAMPLE.pointing,
    line: lined ? { own: true, v_peak_kms: p.v_peak_kms!, integral_k_kms: p.integral_k_kms!, n_h_cm2: p.n_h_cm2! } : EXAMPLE.line,
    receiver: a.receiver ? { ...a.receiver, own: true, t_rx_k: a.receiver.t_rx_k ?? EXAMPLE.receiver.t_rx_k, ownTrx: a.receiver.t_rx_k !== null } : EXAMPLE.receiver,
    galaxy: a.constants ? { own: true, r0: a.constants.r0_kpc, v0: a.constants.v0_kms } : EXAMPLE.galaxy,
    curve: a.rotation?.points.length ? { own: true, r0: a.rotation.constants.r0_kpc, v0: a.rotation.constants.v0_kms, points: a.rotation.points } : EXAMPLE.curve,
    longitudes: a.pointings.map((x) => x.l_deg),
  };
}

export function useNumbers(): Numbers {
  const { view, pointing, selectedId } = useApp();
  const version = useProcess((s) => s.version);
  const [answer, setAnswer] = useState<LearnAnswer | null>(null);
  useEffect(() => {
    let live = true;
    get<LearnAnswer>("/learn/numbers").then((a) => live && setAnswer(a)).catch(() => live && setAnswer(null));
    return () => { live = false; };
  }, [view, pointing, version]);
  return resolve(answer, selectedId);
}

export const signed = (x: number, d = 1) => { const s = Math.abs(x).toFixed(d); return Number(s) === 0 ? s : `${x < 0 ? "\u2212" : "+"}${s}`; };
/** 1.234e21 as text parts for "1.23 × 10^21". */
export const sci = (x: number, d = 1) => { const e = Math.floor(Math.log10(x)); return { m: (x / 10 ** e).toFixed(d), e }; };
