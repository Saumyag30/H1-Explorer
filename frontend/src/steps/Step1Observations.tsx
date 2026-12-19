import { useMemo } from "react";
import type { Data } from "plotly.js-cartesian-dist-min";
import type { FileEntry, Role } from "../api/types";
import { FlagList } from "../components/FlagList";
import { StepHeader } from "../components/StepHeader";
import { PlotPanel } from "../plots/PlotPanel";
import { useApp } from "../store/app";

const ROLES: Role[] = ["sky", "hot", "cold", "excluded", "unknown"];
const ROLE_COLOUR: Record<string, string> = { sky: "#e6ebf5", hot: "#f97316", cold: "#3b82f6", excluded: "#8b97b0", unknown: "#fbbf24" };

export function Step1Observations() {
  const { view, selectedId, select, patchFile, busy } = useApp();
  const files = [...(view?.session.files ?? [])].sort((a, b) => a.header.start_time.localeCompare(b.header.start_time));
  const sel = view?.session.settings.observations;
  const chosen = new Set<string>([sel?.hot_id, sel?.cold_id].filter(Boolean));

  const timeline = useMemo<Data[]>(() => ["sky", "hot", "cold", "excluded", "unknown"].map((role) => {
    const f = files.filter((x) => x.role === role);
    return {
      type: "scatter", mode: "markers", name: role, x: f.map((x) => x.header.start_time), y: f.map(() => role),
      customdata: f.map((x) => x.id), marker: { color: ROLE_COLOUR[role], size: 11, symbol: f.map((x) => (chosen.has(x.id) ? "diamond" : "circle")) },
      text: f.map((x) => `${x.path.split(/[\\/]/).pop()}<br>${x.header.duration_s.toFixed(0)} s`), hoverinfo: "x+text",
    } as Data;
  }), [files, sel]);

  if (!view) return <div className="muted">Create or open a session first.</div>;
  const hdr = files[0]?.header;
  const nCount = (r: Role) => files.filter((f) => f.role === r).length;
  const sessionFlags = [...(sel?.flags ?? []), ...files.flatMap((f) => f.flags)];
  const times = files.map((f) => f.header.start_time).sort();

  return (
    <div>
      <StepHeader title="Observations" purpose="Check every file before processing." />
      <div className="row" style={{ marginBottom: 12 }}>
        <span className="pill">{nCount("sky")} sky</span><span className="pill">{nCount("hot")} hot</span>
        <span className="pill">{nCount("cold")} cold</span><span className="pill">{nCount("excluded")} excluded</span>
        {nCount("unknown") > 0 && <span className="pill warning">{nCount("unknown")} unknown</span>}
        {times.length > 0 && <span className="muted">UTC {times[0].replace("T", " ").slice(0, 19)} to {times[times.length - 1].replace("T", " ").slice(11, 19)}</span>}
        {hdr && <span className="muted">fc {(hdr.center_freq / 1e6).toFixed(4)} MHz · {(hdr.sample_rate / 1e6).toFixed(3)} MS/s · {hdr.bits}-bit</span>}
      </div>
      <div className="card" style={{ marginBottom: 12 }}>
        <PlotPanel data={timeline} height={200} layout={{ xaxis: { type: "date", gridcolor: "#26304a" }, yaxis: { gridcolor: "#26304a", categoryorder: "array", categoryarray: ["unknown", "excluded", "cold", "hot", "sky"] }, showlegend: false }}
          onPointClick={(id) => typeof id === "string" && select(id)} />
        <div className="muted" style={{ fontSize: 12 }}>Diamonds mark the hot and cold files chosen for calibration (nearest in time to the middle of the sky files).</div>
      </div>
      <div className="card" style={{ overflow: "auto" }}>
        <table>
          <thead><tr><th>Use</th><th>Role</th><th>File</th><th className="num">Alt</th><th className="num">Az</th><th>UTC start</th><th className="num">Dur (s)</th><th className="num">fc (MHz)</th><th className="num">Rate (MS/s)</th><th>Bits</th><th>CRC</th><th>Flags</th></tr></thead>
          <tbody>{files.map((f) => <Row key={f.id} f={f} selected={f.id === selectedId} chosen={chosen.has(f.id)} onSelect={() => select(f.id)}
            onPatch={(b) => patchFile(f.id, b)} disabled={!!busy} />)}</tbody>
        </table>
      </div>
      <div className="card" style={{ marginTop: 12 }}><h3>Flags</h3><FlagList flags={sessionFlags} empty="No flags for this session." /></div>
    </div>
  );
}

function Row({ f, selected, chosen, onSelect, onPatch, disabled }: { f: FileEntry; selected: boolean; chosen: boolean; onSelect: () => void; onPatch: (b: Record<string, unknown>) => void; disabled: boolean }) {
  const name = f.path.split(/[\\/]/).pop() ?? f.path;
  const overridden = (k: string) => k in f.user_overrides;
  const levels = f.flags.map((x) => x.level);
  const worst = levels.includes("error") ? "error" : levels.includes("warning") ? "warning" : levels.length ? "info" : "ok";
  return (
    <tr className={selected ? "sel" : undefined} onClick={onSelect}>
      <td><input type="checkbox" aria-label={`use ${name}`} checked={f.role !== "excluded"} disabled={disabled} onChange={(e) => onPatch({ role: e.target.checked ? (f.name_fields.role as string ?? "sky") : "excluded" })} /></td>
      <td><select value={f.role} disabled={disabled} className={overridden("role") ? "changed" : undefined} onChange={(e) => onPatch({ role: e.target.value })}>{ROLES.map((r) => <option key={r}>{r}</option>)}</select>{chosen && " ◆"}</td>
      <td title={f.path} style={{ maxWidth: 260, overflow: "hidden", textOverflow: "ellipsis" }}>{name}</td>
      <td className="num"><input type="number" style={{ width: 70 }} defaultValue={f.alt_deg ?? ""} key={`a${f.alt_deg}`} className={overridden("alt_deg") ? "changed" : undefined} disabled={disabled}
        onBlur={(e) => e.target.value !== "" && Number(e.target.value) !== f.alt_deg && onPatch({ alt_deg: Number(e.target.value) })} aria-label="alt" /></td>
      <td className="num"><input type="number" style={{ width: 70 }} defaultValue={f.az_deg ?? ""} key={`z${f.az_deg}`} className={overridden("az_deg") ? "changed" : undefined} disabled={disabled}
        onBlur={(e) => e.target.value !== "" && Number(e.target.value) !== f.az_deg && onPatch({ az_deg: Number(e.target.value) })} aria-label="az" /></td>
      <td className="mono">{f.header.start_time.replace("T", " ").replace("Z", "")}</td>
      <td className="num">{f.header.duration_s.toFixed(1)}</td>
      <td className="num">{(f.header.center_freq / 1e6).toFixed(4)}</td>
      <td className="num">{(f.header.sample_rate / 1e6).toFixed(3)}</td>
      <td>{f.header.bits}</td>
      <td>{f.header.crc_ok === false ? <span className="pill error">bad</span> : "ok"}</td>
      <td>{f.flags.length > 0 && <span className={`pill ${worst}`} title={f.flags.map((x) => x.code).join(", ")}>{f.flags.length}</span>}</td>
    </tr>
  );
}
