import { useMemo, useState } from "react";
import type { LineView } from "../../api/types";
import { FlagList } from "../../components/FlagList";
import { Num } from "../../components/Num";
import { SettingsPanel } from "../../components/SettingsPanel";
import { PlotPanel } from "../../plots/PlotPanel";
import { useApp } from "../../store/app";
import { useProcess } from "../../store/process";
import { FilePicker, NotRun, useFetch, useSelectedFile } from "./common";

const gauss = (v: number, a: number, v0: number, s: number) => a * Math.exp(-0.5 * ((v - v0) / s) ** 2);

export function Line4e() {
  const sel = useSelectedFile(["sky"]);
  const { view, patchSettings, busy } = useApp();
  const { runLine, running } = useProcess();
  const [smoothed, setSmoothed] = useState(true);
  const [showComps, setShowComps] = useState(true);
  const { data: r, message } = useFetch<LineView>(sel.id ? `/line/${sel.id}` : null);
  const data = useMemo(() => {
    if (!r) return [] as any[];
    const out: any[] = [
      { type: "scatter", mode: "lines", x: r.v, y: r.T_cal, name: "calibrated T", line: { color: "#8b97b0", width: 1 } },
      { type: "scatter", mode: "lines", x: r.v, y: r.baseline, name: "baseline fit", line: { color: "#a78bfa", width: 2 } },
      { type: "scatter", mode: "lines", x: r.v, y: smoothed ? r.T_smooth : r.T_line, name: smoothed ? "T_line (smoothed)" : "T_line", line: { color: "#6ee7ff", width: 3 } },
    ];
    if (showComps && r.components.length) {
      const vs = r.v.map((x) => x ?? NaN);
      out.push({ type: "scatter", mode: "lines", x: r.v, y: vs.map((v) => r.components.reduce((s, c) => s + gauss(v, c.amp, c.v, c.sig), 0)), name: "Gaussian fit", line: { color: "#34d399", dash: "dash" } });
    }
    return out;
  }, [r, smoothed, showComps]);
  const shapes = useMemo(() => (r ? [
    ...r.windows.map(([a, b]) => ({ type: "rect", xref: "x", yref: "paper", x0: a, x1: b, y0: 0, y1: 1, fillcolor: "rgba(167,139,250,0.15)", line: { width: 0 } })),
    { type: "line", xref: "x", yref: "paper", x0: r.v_dc, x1: r.v_dc, y0: 0, y1: 1, line: { color: "#fbbf24", dash: "dot" } },
  ] : []) as any[], [r]);
  const resid = useMemo(() => {
    if (!r) return [] as any[];
    const idx = r.base_mask.map((m, i) => (m ? i : -1)).filter((i) => i >= 0);
    return [{ type: "scatter", mode: "markers", x: idx.map((i) => r.v[i]), y: idx.map((i) => r.T_line[i]), marker: { size: 3, color: "#a78bfa" } }] as any[];
  }, [r]);
  const run = <button className="primary" disabled={!!running || !!busy} onClick={() => runLine()}>Run line extraction</button>;
  if (!r) return <div><div className="row" style={{ marginBottom: 12 }}><FilePicker {...sel} />{run}</div><NotRun message={message} /></div>;
  const ax = (t: string) => ({ title: { text: t }, gridcolor: "#26304a" });
  return (
    <div>
      <div className="row" style={{ marginBottom: 12 }}><FilePicker {...sel} />{run}{r.stale && <span className="pill warning">stale</span>}
        <label><input type="checkbox" checked={smoothed} onChange={(e) => setSmoothed(e.target.checked)} /> smoothed</label>
        <label><input type="checkbox" checked={showComps} onChange={(e) => setShowComps(e.target.checked)} /> components</label></div>
      <div className="grid2">
        <div>
          <div className="row">
            <div className="card"><div className="muted">l</div><b>{r.l_deg.toFixed(1)}°</b></div>
            <div className="card"><div className="muted">rms (smoothed)</div><b>{r.rms_k.toFixed(2)} K</b></div>
            <div className="card"><div className="muted">peak</div><b>{r.summary.peak_k.toFixed(1)} K at {r.summary.v_peak_kms.toFixed(1)} km/s</b></div>
          </div>
          <div className="card" style={{ marginTop: 12 }}><h3>Integrated line</h3>
            <div>∫T dv = <Num value={r.summary.integral_k_kms} unit="K km/s" digits={1} formula="Sum of T over usable channels in the emission range times the channel width" /></div>
            <div>N_H = <Num value={r.summary.n_h_cm2} unit="cm⁻²" digits={2} formula="1.823e18 x integral T dv" /></div>
            <div className="muted">{r.summary.assumption}; a lower limit if the gas is not optically thin.</div></div>
          <div className="card" style={{ marginTop: 12 }}><h3>Baseline</h3>
            <div>Windows (v_LSR): <span className="mono">{r.windows.map(([a, b]) => `${a.toFixed(0)}..${b.toFixed(0)}`).join(", ") || "none"}</span> ({r.baseline_width_kms.toFixed(0)} km/s). Emission range <span className="mono">{r.emission_vrange[0]}..{r.emission_vrange[1]}</span> km/s{!r.emission_verified && <span className="pill warning" style={{ marginLeft: 6 }}>unverified default</span>}.</div>
            <div style={{ marginTop: 6 }}>{view?.settings_schemas.line && <SettingsPanel schema={view.settings_schemas.line} values={view.settings_effective.line} disabled={!!busy || !!running} onChange={(v) => patchSettings("line", v)} />}</div></div>
          <div className="card" style={{ marginTop: 12 }}><h3>Gaussian components</h3>
            {r.components.length === 0 ? <div className="muted">None found above the detection threshold.</div> : (
              <table><thead><tr><th className="num">v (km/s)</th><th className="num">± fit</th><th className="num">σ</th><th className="num">T (K)</th><th className="num">recorded</th></tr></thead>
                <tbody>{r.components.map((c, i) => <tr key={i}><td className="num">{c.v.toFixed(1)}</td><td className="num">{c.v_err.toFixed(1)}</td><td className="num">{c.sig.toFixed(1)}</td><td className="num">{c.amp.toFixed(1)}</td><td className="num">{(100 * c.coverage).toFixed(0)} %{c.flags.length ? " ⚑" : ""}</td></tr>)}</tbody></table>)}
            <div className="muted">Greedy fit, model chosen by BIC (Haud 2000 approach). Flagged components are drawn hollow later and left out of summaries.</div></div>
          <div className="card" style={{ marginTop: 12 }}><h3>Flags</h3><FlagList flags={r.flags} empty="No line flags." /></div>
        </div>
        <div>
          <div className="card"><h3>Spectrum at l = {r.l_deg.toFixed(1)}°</h3>
            <PlotPanel height={340} data={data} layout={{ xaxis: ax("v_LSR (km/s)"), yaxis: ax("T (K)"), shapes }} />
            <div className="muted">Purple bands: baseline windows. Dotted amber line: the DC channel. Gaps are masked channels.</div></div>
          <div className="card" style={{ marginTop: 12 }}><h3>Baseline residuals (unsmoothed, rms {r.rms_unsmoothed_k.toFixed(2)} K)</h3>
            <PlotPanel height={180} data={resid} layout={{ xaxis: ax("v_LSR (km/s)"), yaxis: ax("T − baseline (K)") }} /></div>
        </div>
      </div>
    </div>
  );
}
