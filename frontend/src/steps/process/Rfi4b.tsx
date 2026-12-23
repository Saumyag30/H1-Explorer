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
  return (
    <div>
      <div className="bar"><FilePicker {...sel} />
        <span className="pill info">{dropped} of {a.rfi.rows_kept.length} chunks dropped</span>
        <span className="pill info">{(100 * a.rfi.flagged_fraction).toFixed(2)} % of cells not used</span></div>
      <div className="even">
        <div className="card"><h3>Cells clipped per time chunk</h3>
          <PlotPanel height={240} data={rowData} layout={{ xaxis: { title: { text: "time since file start (s)" }, gridcolor: "rgba(255,255,255,.09)" }, yaxis: { title: { text: "% of cells clipped" }, gridcolor: "rgba(255,255,255,.09)" }, bargap: 0.1 }} />
          <div className="muted">Red bars are chunks removed whole ({a.settings.rfi_row_reject ? `more than ${a.settings.rfi_nsigma} robust sigma from the median band power` : "row rejection is off"}).</div></div>
        <div className="card"><h3>Cells clipped per channel</h3>
          <PlotPanel height={240} data={chData} layout={{ xaxis: { title: { text: xTitle(mode) }, gridcolor: "rgba(255,255,255,.09)" }, yaxis: { title: { text: "% of kept chunks clipped" }, gridcolor: "rgba(255,255,255,.09)" } }} />
          <div className="muted">Single (chunk, channel) cells more than {a.settings.rfi_nsigma} robust sigma from that channel's median are left out of the average. Settings are on the FFT tab.</div></div>
      </div>
    </div>
  );
}
