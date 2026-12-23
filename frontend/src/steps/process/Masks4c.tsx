import { useMemo } from "react";
import type { Diagnostic, SpectraAverage } from "../../api/types";
import { FlagList } from "../../components/FlagList";
import { obsTitle } from "../../components/names";
import { PlotPanel } from "../../plots/PlotPanel";
import { useApp } from "../../store/app";
import { dB, NotRun, useFetch, useSelectedFile, xTitle, xValues } from "./common";
import { maskShapes } from "./Spectra4a";

export function Masks4c() {
  const sel = useSelectedFile(["sky"]);
  const { view, patchSettings, busy, pointing } = useApp();
  const { data: d, message } = useFetch<Diagnostic>("/diagnostic");
  const hot = useFetch<SpectraAverage>(d ? `/spectra/${d.hot_id}/average` : null).data;
  const cold = useFetch<SpectraAverage>(d ? `/spectra/${d.cold_id}/average` : null).data;
  const sky = useFetch<SpectraAverage>(sel.id && d ? `/spectra/${sel.id}/average` : null).data;
  const raw = useMemo(() => {
    const out: any[] = [];
    for (const [a, name, colour] of [[hot, "hot", "#f97316"], [cold, "cold", "#3b82f6"], [sky, "sky", "#e6ebf5"]] as const) {
      if (a) out.push({ type: "scatter", mode: "lines", x: xValues(a.freqs_hz, a.center_freq, "khz"), y: dB(a.power), name, line: { color: colour, width: 1 } });
    }
    return out;
  }, [hot, cold, sky]);
  const shapes = useMemo(() => (hot ? maskShapes(xValues(hot.freqs_hz, hot.center_freq, "khz"), hot.masks.usable) : []), [hot]);
  const ratio = useMemo(() => (d ? [{ type: "scatter", mode: "lines", x: d.offset_khz, y: d.ratio, line: { color: "#6ee7ff", width: 1 }, name: "cold / smoothed hot" }] as any[] : []), [d]);
  if (!d) return <NotRun message={message} />;
  const title = (id: string, name: string) => { const f = view?.session.files.find((x) => x.id === id); return f ? obsTitle(f, pointing.find((p) => p.file_id === id)) : name; };
  const spurs = (view?.settings_effective.spectra.spurs_khz ?? []) as [number, number][];
  const apply = (s: [number, number]) => patchSettings("spectra", { spurs_khz: [...spurs, s] });
  return (
    <div>
      <div className="grid2">
        <div>
          <div className="card"><h3>What the ratio shows</h3>
            <table className="calc"><tbody>
              <tr><th>Step across the DC</th><td className="mono">{d.step === null ? "n/a" : `${(100 * d.step).toFixed(2)} %`}</td></tr>
              <tr><th>Ripple</th><td className="mono">{d.ripple.amplitude === null ? "none measured" : `${(100 * d.ripple.amplitude).toFixed(2)} % at ${d.ripple.period_khz?.toFixed(1)} kHz period`}</td></tr>
              <tr><th>Masks in use</th><td>edge, DC {view?.settings_effective.spectra.dc_mode === "mask" ? `±${view.settings_effective.spectra.dc_mask_khz} kHz` : "(filled)"}, {spurs.length} spur range(s)</td></tr>
            </tbody></table></div>
          <div className="card"><h3>Suggested spur ranges</h3>
            {d.suggested_spurs_khz.length === 0 ? <div className="muted">None found.</div> : (
              <table><tbody>{d.suggested_spurs_khz.map((s, i) => (
                <tr key={i}><td className="mono">{s[0].toFixed(0)} to {s[1].toFixed(0)} kHz</td>
                  <td><button disabled={!!busy} onClick={() => apply(s)}>Apply</button></td></tr>))}</tbody></table>)}
            <div className="muted">Suggestions are never applied automatically. A strong ripple can also produce small false suggestions at its peaks.</div></div>
          <div className="card"><h3>Flags</h3><FlagList flags={d.flags} empty="No instrument flags." /></div>
        </div>
        <div>
          <div className="card"><h3>Raw spectra (hot, cold, sky)</h3>
            <PlotPanel height={260} data={raw} layout={{ xaxis: { title: { text: xTitle("khz") }, gridcolor: "rgba(255,255,255,.09)" }, yaxis: { title: { text: "power (dB, arbitrary)" }, gridcolor: "rgba(255,255,255,.09)" }, shapes }} /></div>
          <div className="card"><h3>Cold / smoothed hot</h3>
            <PlotPanel height={260} data={ratio} layout={{ xaxis: { title: { text: xTitle("khz") }, gridcolor: "rgba(255,255,255,.09)" }, yaxis: { title: { text: "ratio" }, gridcolor: "rgba(255,255,255,.09)" } }} /></div>
        </div>
      </div>
      <div className="card" style={{ marginTop: 12, overflow: "auto" }}><h3>Where the DC and spurs fall in v_LSR, per sky file</h3>
        <table><thead><tr><th>File</th><th className="num">l (deg)</th><th className="num">DC (km/s)</th><th>DC inside expected emission?</th><th>Spur velocities (km/s)</th></tr></thead>
          <tbody>{d.dc_table.map((r) => (
            <tr key={r.id}><td title={r.name}>{title(r.id, r.name)}</td><td className="num">{r.l_deg.toFixed(1)}</td><td className="num">{r.v_dc_lsr_kms.toFixed(1)}</td>
              <td>{r.dc_in_emission ? <span className="pill warning">yes</span> : "no"}</td>
              <td className="mono">{r.spurs.map((s) => `${s.v_lsr_kms[0].toFixed(0)}..${s.v_lsr_kms[1].toFixed(0)}`).join(", ")}</td></tr>))}</tbody></table></div>
    </div>
  );
}
