import { useMemo } from "react";
import type { LineView, RotationDetail } from "../../api/types";
import { PlotPanel } from "../../plots/PlotPanel";
import { C_KMS, F0_HZ } from "../process/common";
import { edgeModel } from "./curve";

const ax = (t: string, extra = {}) => ({ title: { text: t }, gridcolor: "rgba(255,255,255,.09)", zeroline: false, ...extra });
const gauss = (v: number, a: number, v0: number, s: number) => a * Math.exp(-0.5 * ((v - v0) / s) ** 2);
const vline = (x: number, color: string, dash: string) => ({ type: "line", xref: "x", yref: "paper", x0: x, x1: x, y0: 0, y1: 1, line: { color, dash, width: 2 } });
const band = (x0: number, x1: number, fillcolor: string) => ({ type: "rect", xref: "x", yref: "paper", x0, x1, y0: 0, y1: 1, fillcolor, line: { width: 0 }, layer: "below" });

/** What the method did with one spectrum: the edge for the tangent methods, the matched components for the outer one. */
export function EdgeView({ line, detail, dcMaskKhz, fitted }: { line: LineView; detail: RotationDetail; dcMaskKhz: number; fitted: boolean }) {
  const plot = useMemo(() => {
    const dc = (dcMaskKhz * 1e3 * C_KMS) / F0_HZ;
    const data: any[] = [{ type: "scatter", mode: "lines", x: line.v, y: line.T_smooth, name: "your spectrum", line: { color: "#e6ebf5", width: 2 }, hovertemplate: "%{x:.1f} km/s, %{y:.2f} K<extra></extra>" }];
    const shapes: any[] = [band(line.v_dc - dc, line.v_dc + dc, "rgba(255,255,255,.1)")];
    let range: [number, number] = [line.emission_vrange[0], line.emission_vrange[1]];
    if (detail.objects) {
      const top = 1.08 * line.summary.peak_k;
      const vs = Array.from({ length: 500 }, (_, i) => range[0] + ((range[1] - range[0]) * i) / 499);
      line.components.forEach((c, i) => {
        const hit = detail.objects!.some((o) => o.component === i);
        data.push({ type: "scatter", mode: "lines", x: vs, y: vs.map((v) => gauss(v, c.amp, c.v, c.sig)), showlegend: i === 0, name: "components", line: { color: "#34d399", width: hit ? 3 : 1.5, dash: c.flags.length ? "dot" : "solid" }, hovertemplate: `component at ${c.v.toFixed(1)} km/s<extra></extra>` });
      });
      (["maser", "stellar"] as const).forEach((kind, k) => {
        const o = detail.objects!.filter((x) => x.kind === kind);
        if (o.length) data.push({ type: "scatter", mode: "markers", x: o.map((x) => x.v_cat_kms), y: o.map(() => top * (1.02 + 0.09 * k)), name: kind === "maser" ? "masers in the beam" : "stellar-distance objects", text: o.map((x) => `${x.name}, ${x.d_kpc.toFixed(1)} kpc${x.unused ? ` (not used: ${x.unused})` : ""}`),
          marker: { symbol: o.map((x) => (x.component === null ? "triangle-down-open" : "triangle-down")), size: 10, color: kind === "maser" ? "#7fe9ff" : "#ffe2b8" }, hovertemplate: "%{text}<br>catalogue velocity %{x:.0f} km/s<extra></extra>" });
      });
    } else {
      const e = detail.edge_threshold, s = detail.sign ?? 1;
      data.push({ type: "scatter", mode: "lines", x: [-400, 400], y: [detail.level_k!, detail.level_k!], name: "threshold", line: { color: "#a9b4ca", width: 1.5, dash: "dot" }, hoverinfo: "skip" });
      if (e != null) {
        range = s > 0 ? [e - 100, e + 60] : [e - 60, e + 100];
        data.push({ type: "scatter", mode: "markers", x: [e], y: [detail.level_k!], name: "threshold edge", marker: { size: 11, symbol: "diamond", color: fitted ? "rgba(0,0,0,0)" : "#7fe9ff", line: { color: "#7fe9ff", width: 2 } }, hovertemplate: "threshold edge %{x:.1f} km/s<extra></extra>" });
      }
      if (fitted && detail.fit && detail.window) {
        const [a, b] = detail.window, vs = Array.from({ length: 200 }, (_, i) => a + ((b - a) * i) / 199), f = detail.fit;
        data.push({ type: "scatter", mode: "lines", x: vs, y: vs.map((v) => edgeModel(v, detail)), name: "fitted edge", line: { color: "#7fe9ff", width: 3 }, hoverinfo: "skip" });
        shapes.push(band(f.v0 - f.v0_err, f.v0 + f.v0_err, "rgba(127,233,255,.3)"), vline(f.v0, "#7fe9ff", "solid"));
      }
    }
    return { data, layout: { xaxis: ax("v_LSR (km/s)", { range }), yaxis: ax("T (K)"), shapes, margin: { l: 50, r: 12, t: 48, b: 44 } } as any };
  }, [line, detail, dcMaskKhz, fitted]);
  return <PlotPanel height={320} data={plot.data} layout={plot.layout} />;
}
