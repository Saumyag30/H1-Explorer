import { useEffect, useMemo, useState } from "react";
import { getBuffer } from "../../api/client";
import type { SpectraAverage } from "../../api/types";
import { FlagList } from "../../components/FlagList";
import { LessonLink } from "../../components/LessonLink";
import { SettingsPanel } from "../../components/SettingsPanel";
import { PlotPanel } from "../../plots/PlotPanel";
import { useApp } from "../../store/app";
import { useProcess } from "../../store/process";
import { dB, FilePicker, NotRun, useFetch, useSelectedFile, xTitle, xValues, type XAxis } from "./common";

export function maskShapes(x: number[], ok: boolean[], colour = "rgba(248,113,113,0.18)") {
  const shapes: any[] = [];
  let start: number | null = null;
  for (let i = 0; i <= ok.length; i++) {
    const bad = i < ok.length && !ok[i];
    if (bad && start === null) start = i;
    if (!bad && start !== null) {
      shapes.push({ type: "rect", xref: "x", yref: "paper", x0: x[start], x1: x[i - 1], y0: 0, y1: 1, fillcolor: colour, line: { width: 0 } });
      start = null;
    }
  }
  return shapes;
}

export function Spectra4a() {
  const sel = useSelectedFile(["sky", "hot", "cold"]);
  const [axis, setAxis] = useState<XAxis>("khz");
  const { view, patchSettings, busy } = useApp();
  const { runSpectra, running } = useProcess();
  const version = useProcess((s) => s.version);
  const { data: avg, message } = useFetch<SpectraAverage>(sel.id ? `/spectra/${sel.id}/average` : null);
  const [wf, setWf] = useState<{ z: number[][]; x: number[]; y: number[]; kept: boolean[] } | null>(null);
  useEffect(() => {
    if (!sel.id || !avg) { setWf(null); return; }
    let live = true;
    getBuffer(`/spectra/${sel.id}/waterfall`).then(({ buf, headers }) => {
      const [nr, nc] = headers.get("X-Shape")!.split(",").map(Number);
      const [f0, f1] = headers.get("X-Freq-Range-Hz")!.split(",").map(Number);
      const [t0, t1] = headers.get("X-Time-Range-S")!.split(",").map(Number);
      const a = new Float32Array(buf);
      const z: number[][] = [];
      for (let r = 0; r < nr; r++) z.push(Array.from(a.subarray(r * nc, (r + 1) * nc), (p) => (p > 0 ? 10 * Math.log10(p) : NaN)));
      const fs = Array.from({ length: nc }, (_, i) => f0 + ((f1 - f0) * i) / (nc - 1));
      const ts = Array.from({ length: nr }, (_, i) => t0 + ((t1 - t0) * i) / Math.max(nr - 1, 1));
      const kept = (headers.get("X-Rows-Kept") ?? "").split("").map((c) => c === "1");
      if (live) setWf({ z, x: xValues(fs, avg.center_freq, axis), y: ts, kept });
    }).catch(() => live && setWf(null));
    return () => { live = false; };
  }, [sel.id, version, axis, avg?.center_freq]);

  const x = useMemo(() => (avg ? xValues(avg.freqs_hz, avg.center_freq, axis) : []), [avg, axis]);
  const nfft = avg?.freqs_hz.length ?? 0;
  const chanKhz = avg ? avg.sample_rate / nfft / 1e3 : 0;
  const wfData = useMemo(() => {
    if (!wf) return [];
    const dropped = wf.kept.map((k, i) => (k ? -1 : i)).filter((i) => i >= 0);
    return [
      { type: "heatmap", x: wf.x, y: wf.y, z: wf.z, colorscale: "Viridis", colorbar: { title: "dB" } },
      { type: "scatter", mode: "markers", x: dropped.map(() => wf.x[axis === "kms" ? wf.x.length - 1 : 0]), y: dropped.map((i) => wf.y[i]), marker: { color: "#f87171", size: 6, symbol: "x" }, name: "dropped (RFI)" },
    ] as any[];
  }, [wf, axis]);
  const avgData = useMemo(() => (avg ? [{ type: "scatter", mode: "lines", x, y: dB(avg.power), line: { color: "#e6ebf5", width: 1 }, name: "average" }] as any[] : []), [avg, x]);
  const avgLayout = useMemo(() => ({ xaxis: { title: { text: xTitle(axis) }, gridcolor: "rgba(255,255,255,.09)", autorange: axis === "kms" ? ("reversed" as const) : true }, yaxis: { title: { text: "power (dB, arbitrary)" }, gridcolor: "rgba(255,255,255,.09)" }, shapes: avg ? maskShapes(x, avg.masks.usable) : [] }), [avg, x, axis]);

  if (!view) return null;
  return (
    <div>
      <div className="bar">
        <FilePicker {...sel} />
        <label>x axis <select value={axis} onChange={(e) => setAxis(e.target.value as XAxis)}><option value="khz">kHz offset</option><option value="mhz">MHz</option><option value="kms">km/s (topocentric)</option></select></label>
        <button disabled={!!running || !!busy} onClick={() => runSpectra()}>Run FFT on all files</button>
        <button disabled={!!running || !!busy || !sel.id} onClick={() => sel.id && runSpectra([sel.id])}>This file only</button>
        {avg && <span className="muted">{avg.cache_hit ? "from cache" : "computed"}</span>}
      </div>
      {!avg ? <NotRun message={message} /> : (
        <div className="grid2">
          <div>
            <div className="card"><h3>What an FFT does</h3><LessonLink chapter="receiver">Watch it in the lesson</LessonLink>
              <div className="muted">{avg.settings.nfft} IQ samples are multiplied by a {avg.settings.window} window, Fourier transformed, and |FFT|² gives one row of the waterfall. Rows of {avg.settings.chunk_s} s are averaged with {Math.round(100 * avg.settings.overlap)} % overlap (Welch).</div>
              <div style={{ marginTop: 8 }}>Channel width <b className="mono">{chanKhz.toFixed(3)} kHz = {(chanKhz * 1e3 * 299792.458 / 1420405751.768).toFixed(3)} km/s</b> ({(avg.sample_rate / 1e6).toFixed(2)} MS/s / {nfft}).</div>
            </div>
            <div className="card"><h3>Settings</h3>
              {view.settings_schemas.spectra && <SettingsPanel schema={view.settings_schemas.spectra} values={view.settings_effective.spectra} disabled={!!busy || !!running} onChange={(v) => patchSettings("spectra", v)} />}
              <div className="muted">Changing a setting marks spectra and everything after it stale; nothing reruns until you press Run.</div>
            </div>
            <div className="card"><h3>Flags</h3><FlagList flags={avg.flags} empty="No RFI flags for this file." /></div>
          </div>
          <div>
            <div className="card"><h3>Waterfall (time vs frequency)</h3>
              <PlotPanel height={300} data={wfData} layout={{ xaxis: { title: { text: xTitle(axis) }, gridcolor: "rgba(255,255,255,.09)", autorange: axis === "kms" ? "reversed" : true }, yaxis: { title: { text: "time (s)" }, gridcolor: "rgba(255,255,255,.09)", autorange: "reversed" } }} /></div>
            <div className="card"><h3>Time-averaged spectrum</h3>
              <PlotPanel height={280} data={avgData} layout={avgLayout} />
              <div className="muted">Shaded red: channels excluded by the edge, DC or spur masks.</div></div>
          </div>
        </div>
      )}
    </div>
  );
}
