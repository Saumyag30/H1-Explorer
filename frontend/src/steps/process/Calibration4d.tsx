import { useMemo } from "react";
import type { CalibrationView } from "../../api/types";
import { FlagList } from "../../components/FlagList";
import { Num } from "../../components/Num";
import { SettingsPanel } from "../../components/SettingsPanel";
import { PlotPanel } from "../../plots/PlotPanel";
import { useApp } from "../../store/app";
import { useProcess } from "../../store/process";
import { NotRun, useFetch, xTitle, xValues } from "./common";

export function Calibration4d() {
  const { view, patchSettings, busy } = useApp();
  const { runCalibration, running } = useProcess();
  const { data: c, message } = useFetch<CalibrationView>("/calibration");
  const x = useMemo(() => (c ? xValues(c.freqs_hz, c.freqs_hz[Math.floor(c.freqs_hz.length / 2)], "khz") : []), [c]);
  const loads = useMemo(() => (c ? [
    { type: "scatter", mode: "lines", x, y: c.hot_smooth, name: "hot (smoothed)", line: { color: "#f97316" } },
    { type: "scatter", mode: "lines", x, y: c.cold_raw, name: "cold (measured)", line: { color: "#3b82f6", width: 1 } },
    { type: "scatter", mode: "lines", x, y: c.cold_ref, name: "cold, local H I removed", line: { color: "#6ee7ff", dash: "dash" } },
  ] as any[] : []), [c, x]);
  const gain = useMemo(() => (c ? [{ type: "scatter", mode: "lines", x, y: c.gain, line: { color: "#34d399" } }] as any[] : []), [c, x]);
  const trx = useMemo(() => (c ? [{ type: "scatter", mode: "lines", x, y: c.t_rx, line: { color: "#a78bfa" }, name: "T_rx" }] as any[] : []), [c, x]);
  const run = <button className="primary" disabled={!!running || !!busy} onClick={() => runCalibration()}>Run calibration</button>;
  if (!c) return <div><div style={{ marginBottom: 12 }}>{run}</div><NotRun message={message} /></div>;
  const lay = (title: string) => ({ xaxis: { title: { text: xTitle("khz") }, gridcolor: "#26304a" }, yaxis: { title: { text: title }, gridcolor: "#26304a" } });
  return (
    <div>
      <div className="row" style={{ marginBottom: 12 }}>{run}{c.stale && <span className="pill warning">stale</span>}</div>
      <div className="grid2">
        <div>
          <div className="row">
            <div className="card"><div className="muted">median T_rx</div><b style={{ fontSize: 20 }}>{c.t_rx_median.toFixed(1)} K</b></div>
            <div className="card"><div className="muted">Y factor (P_hot / P_cold)</div><b style={{ fontSize: 20 }}>{c.y_factor.toFixed(3)}</b></div>
            <div className="card"><div className="muted">T_hot / T_cold used</div><b>{c.t_hot} K / {c.t_cold} K</b>{c.flags.some((f) => f.code === "LOAD_TEMPS_ASSUMED") && <span className="pill info" style={{ marginLeft: 6 }}>estimate</span>}</div>
          </div>
          <div className="card" style={{ marginTop: 12 }}><h3>Formulas</h3>
            <div className="mono" style={{ fontSize: 13 }}>G = (P_hot − P_cold) / (T_hot − T_cold)<br />T_rx = P_cold / G − T_cold<br />T = P_on / G − T_rx</div>
            <div className="muted" style={{ marginTop: 6 }}>T_rx here includes spillover, so it is not the receiver alone. The two load temperatures set the kelvin scale only, not velocities.</div></div>
          <div className="card" style={{ marginTop: 12 }}><h3>Sensitivity to the load temperatures (±10 %)</h3>
            {c.sensitivity ? (
              <table><thead><tr><th>Variant</th><th className="num">T_hot</th><th className="num">T_cold</th><th className="num">peak T (K)</th><th className="num">change (K)</th></tr></thead>
                <tbody>{c.sensitivity.map((r) => <tr key={r.label}><td>{r.label}</td><td className="num">{r.t_hot_k.toFixed(0)}</td><td className="num">{r.t_cold_k.toFixed(1)}</td><td className="num"><Num value={r.peak_k} digits={2} formula="Highest calibrated value of the first sky spectrum, no baseline removed" /></td><td className="num">{r.d_peak_k.toFixed(2)}</td></tr>)}</tbody></table>
            ) : <div className="muted">Needs a sky spectrum: run the spectra step for a sky file.</div>}</div>
          <div className="card" style={{ marginTop: 12 }}><h3>Settings</h3>
            {view?.settings_schemas.calibration && <SettingsPanel schema={view.settings_schemas.calibration} values={view.settings_effective.calibration} disabled={!!busy || !!running} onChange={(v) => patchSettings("calibration", v)} />}</div>
          <div className="card" style={{ marginTop: 12 }}><h3>Flags</h3><FlagList flags={c.flags} empty="No calibration flags." /></div>
        </div>
        <div>
          <div className="card"><h3>Hot and cold power</h3><PlotPanel height={240} data={loads} layout={lay("power (arbitrary)")} /></div>
          <div className="card" style={{ marginTop: 12 }}><h3>Gain G(f)</h3><PlotPanel height={200} data={gain} layout={lay("power per kelvin")} /></div>
          <div className="card" style={{ marginTop: 12 }}><h3>T_rx(f), median {c.t_rx_median.toFixed(1)} K</h3>
            <PlotPanel height={200} data={trx} layout={{ ...lay("K"), shapes: [{ type: "line", xref: "paper", yref: "y", x0: 0, x1: 1, y0: c.t_rx_median, y1: c.t_rx_median, line: { color: "#8b97b0", dash: "dot" } }] }} /></div>
        </div>
      </div>
    </div>
  );
}
