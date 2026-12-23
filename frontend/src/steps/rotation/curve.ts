import type { ReferenceCurve, RotationDetail, RotationMethod, RotationPoint, RotationView } from "../../api/types";

const RAD = Math.PI / 180;
const wrap = (l: number) => ((l % 360) + 360) % 360;

export const covers = (m: RotationMethod, l: number) => m.valid_l.some(([a, b]) => wrap(l) > a && wrap(l) < b);
export const rangesText = (m: RotationMethod) => m.valid_l.map(([a, b]) => `${a}° to ${b}°`).join(" or ");
/** Distance from the l = 0 / 180 axis, so quadrant IV mirrors quadrant I (l = 310 counts as 50). */
export const recommended = (m: RotationMethod, l: number) => !m.recommended_l || (() => { const x = wrap(l) > 180 ? 360 - wrap(l) : wrap(l); return x >= m.recommended_l![0] && x <= m.recommended_l![1]; })();

/** Position seen from the north Galactic pole, kpc: Galactic centre at the origin, Sun at (0, -R0), l = 90 to the left. */
export const topDown = (l: number, dProjected: number, r0: number) => ({ x: -dProjected * Math.sin(l * RAD), y: -r0 + dProjected * Math.cos(l * RAD) });

/** Complementary error function, Numerical Recipes rational Chebyshev fit (relative error below 1.2e-7); for drawing only. */
export function erfc(x: number): number {
  const z = Math.abs(x), t = 1 / (1 + 0.5 * z);
  const r = t * Math.exp(-z * z - 1.26551223 + t * (1.00002368 + t * (0.37409196 + t * (0.09678418 + t * (-0.18628806 + t * (0.27886807 + t * (-1.13520398 + t * (1.48851587 + t * (-0.82215223 + t * 0.17087277)))))))));
  return x >= 0 ? r : 2 - r;
}
export const edgeModel = (v: number, d: RotationDetail) => { const f = d.fit!, s = d.sign ?? 1; return 0.5 * f.amp * erfc((s * (v - f.v0)) / (Math.SQRT2 * f.sigma)) + f.c; };

export const REF_COLOR: Record<string, string> = { clemens85: "#fbbf24", clemens85_10: "#fbbf24", eilers19: "#60a5fa", reid19: "#f472b6" };
export const CONSTANT_LABEL: Record<string, string> = { clemens85: "Clemens 1985", clemens85_10: "Clemens 1985, older scale", reid19: "Reid et al. 2019", eilers19: "Eilers et al. 2019", custom: "Custom" };

/** One published curve as Plotly traces: solid where its own data support it and its constants match, dashed elsewhere. */
export function curveTraces(c: ReferenceCurve, same: boolean): any[] {
  const inside = c.r_kpc.map((r) => r >= c.valid_r_kpc[0] && r <= c.valid_r_kpc[1]);
  const color = REF_COLOR[c.key];
  const base = { type: "scatter", mode: "lines", x: c.r_kpc, legendgroup: c.key, opacity: same ? 1 : 0.5, hovertemplate: `${c.label}<br>R %{x:.2f} kpc, Θ %{y:.0f} km/s<extra></extra>` };
  const out: any[] = [{ ...base, y: c.theta_kms.map((t, i) => (inside[i] ? t : null)), name: same ? c.label : `${c.label} (different constants)`, line: { color, width: same ? 3 : 1.5, dash: same ? "solid" : "dash" } }];
  if (!same && c.key === "clemens85_10") out[0].visible = "legendonly";      // an older distance scale: listed, drawn on request
  if (same && inside.includes(false)) out.push({ ...base, y: c.theta_kms.map((t, i) => (inside[i] ? null : t)), showlegend: false, line: { color, width: 1.5, dash: "dot" } });
  return out;
}

export const pointKey = (p: RotationPoint) => `${p.file_id}|${p.tracer}|${p.component}`;
export const tracerName = (p: RotationPoint) => (p.tracer === "maser" ? "maser parallax" : p.tracer === "stellar" ? "stellar distance" : p.method === "tangent_erfc" ? "fitted edge" : "threshold edge");

/** Axis ranges that hold every point with its error bars and R0, with some room for the curves. */
export function plotRange(points: RotationPoint[], r0: number): { x: [number, number]; y: [number, number] } {
  const lo = (f: (p: RotationPoint) => number, d: number) => Math.min(d, ...points.map(f)), hi = (f: (p: RotationPoint) => number, d: number) => Math.max(d, ...points.map(f));
  return { x: [Math.max(0, lo((p) => p.r_kpc - p.r_lo, r0) - 1), hi((p) => p.r_kpc + p.r_hi, r0) + 1], y: [lo((p) => p.theta_kms - p.theta_lo, 190) - 10, hi((p) => p.theta_kms + p.theta_hi, 260) + 10] };
}

/** Results table as CSV (spec 06 section 9). Full precision is not meaningful, so three decimals. */
export function toCsv(r: RotationView, name: (id: string) => string): string {
  const refs = Object.keys(r.points[0]?.diff ?? {});
  const n = (x: number | null) => (x === null ? "" : String(Number(x.toFixed(3))));
  const q = (s: string) => (/[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s);
  const head = ["file", "l_deg", "b_deg", "method", "distance_from", "objects", "v_kms", "v_err_kms", "sigma_kms", "R_kpc", "R_err_lo", "R_err_hi", "Theta_kms", "Theta_err_lo", "Theta_err_hi", "Theta_catalogue_kms", ...refs.map((k) => `Theta_minus_${k}`), "flags", "constants", "R0_kpc", "V0_kms", "lsr_peculiar_kms"];
  const rows = r.points.map((p) => [q(name(p.file_id)), n(p.l_deg), n(p.b_deg), p.method, p.tracer ?? "", q(p.objects.map((o) => o.name).join(" ")), n(p.v_kms), n(p.v_err_kms), n(p.sigma_kms), n(p.r_kpc), n(p.r_lo), n(p.r_hi), n(p.theta_kms), n(p.theta_lo), n(p.theta_hi), n(p.theta_cat_kms), ...refs.map((k) => n(p.diff[k])), p.flags.join(" "), p.constants, n(r.constants.r0_kpc), n(r.constants.v0_kms), n(r.constants.lsr_peculiar_kms)]);
  return [head, ...rows].map((x) => x.join(",")).join("\n");
}
