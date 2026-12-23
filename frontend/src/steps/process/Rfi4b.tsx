import { useMemo, useState } from "react";
import type { SpectraAverage } from "../../api/types";
import { PlotPanel } from "../../plots/PlotPanel";
import { FilePicker, NotRun, useFetch, useSelectedFile, xTitle, xValues } from "./common";

export function Rfi4b() {
  const sel = useSelectedFile(["sky", "hot", "cold"]);
  const [mode] = useState<"khz">("khz");
  const { data: a, message } = useFetch<SpectraAverage>(sel.id ? `/spectra/${sel.id}/average` : null);
  const rowData = useMemo(() => (a ? [{
    type: "bar", x: a.times_s, y: a.rfi.clipped_per_row.map((v) => 100 * v), marker: { color: a.rfi.rows_kept.map((k) => (k ? "#60a5fa" : "#f87171")) },
  }] as any[] : []), [a]);
  const chData = useMemo(() => (a ? [{ type: "scatter", mode: "lines", x: xValues(a.freqs_hz, a.center_freq, mode), y: a.rfi.clipped_per_channel.map((v) => 100 * v), line: { color: "#fbbf24", width: 1 } }] as any[] : []), [a, mode]);
  if (!a) return <div><FilePicker {...sel} /><NotRun message={message} /></div>;
  const dropped = a.rfi.rows_kept.filter((k) => !k).length;
  const n = a.rfi.rows_kept.length, used = 100 * (1 - a.rfi.flagged_fraction), k = a.settings.rfi_nsigma;
  return (
    <div>
      <div className="bar"><FilePicker {...sel} />
        </div>
      <div className="explain">
        <p><b>{used.toFixed(2)} % of this recording is used.</b> {dropped === 0 ? "No time slice was removed" : `${dropped} of ${n} time slices were removed`}, and {(100 * a.rfi.flagged_fraction).toFixed(2)} % of the data was left out in total.</p>
        <p>The recording is cut into {n} time slices of {a.settings.chunk_s} s, and each slice becomes one spectrum. Hydrogen stays the same from slice to slice, but a phone, a radar or a switch comes and goes. So anything that suddenly jumps is treated as interference and kept out of the average:</p>
        <ul><li><b>Slice removed:</b> the overall power level of a slice jumps, so that slice is not used at all.</li>
          <li><b>Single value skipped:</b> one frequency jumps in one slice, so only that value is skipped and the rest of the slice is kept.</li></ul>
        <p>Interference that is always on does not jump, so this step cannot catch it. The Masks tab deals with that.</p>
      </div>
      <div className="even">
        <div className="card"><h3>When: values skipped in each time slice</h3>
          <PlotPanel height={240} data={rowData} layout={{ xaxis: { title: { text: "time since file start (s)" }, gridcolor: "rgba(255,255,255,.09)" }, yaxis: { title: { text: "% of values skipped" }, gridcolor: "rgba(255,255,255,.09)" }, bargap: 0.1 }} />
          <div className="muted">A red bar at 100 % is a slice removed whole{a.settings.rfi_row_reject ? `: its overall power level is ${k} robust sigma or more from the median slice` : " (switched off in the settings)"}.</div></div>
        <div className="card"><h3>Where: slices skipped at each frequency</h3>
          <PlotPanel height={240} data={chData} layout={{ xaxis: { title: { text: xTitle(mode) }, gridcolor: "rgba(255,255,255,.09)" }, yaxis: { title: { text: "% of slices skipped" }, gridcolor: "rgba(255,255,255,.09)" } }} />
          <div className="muted">{a.settings.rfi_cell_clip ? `A value is skipped when it is ${k} robust sigma or more from the median of its own frequency.` : "Skipping single values is switched off in the settings."} One skipped slice is {(100 / Math.max(1, n - dropped)).toFixed(1)} %. A tall, isolated spike marks a frequency with repeated interference. The settings are on the FFT tab.</div></div>
      </div>
    </div>
  );
}
