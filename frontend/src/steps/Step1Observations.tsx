import { useMemo, useState } from "react";
import type { Data } from "plotly.js-cartesian-dist-min";
import type { FileEntry, PointingResult, Role } from "../api/types";
import { FlagList } from "../components/FlagList";
import { fileName, obsTitle, utcTime } from "../components/names";
import { FolderPicker } from "../components/FolderPicker";
import { Popup } from "../components/Popup";
import { PlotPanel } from "../plots/PlotPanel";
import { useApp } from "../store/app";

const ROLES: Role[] = ["sky", "hot", "cold", "excluded", "unknown"];
const ROLE_COLOUR: Record<string, string> = { sky: "#e6ebf5", hot: "#f97316", cold: "#3b82f6", excluded: "#8b97b0", unknown: "#fbbf24" };
const receiver = (f: FileEntry) => `${(f.header.center_freq / 1e6).toFixed(4)} MHz centre, ${(f.header.sample_rate / 1e6).toFixed(3)} MS/s, ${f.header.bits} bit`;

export function Step1Observations() {
  const { view, selectedId, select, patchFile, busy, pointing, setStep, relink } = useApp();
  const [finding, setFinding] = useState(false);
  const [flagsFor, setFlagsFor] = useState<FileEntry | null>(null);
  const files = useMemo(() => [...(view?.session.files ?? [])].sort((a, b) => a.header.start_time.localeCompare(b.header.start_time)), [view]);
  const sel = view?.session.settings.observations;
  const chosen = useMemo(() => new Set<string>([sel?.hot_id, sel?.cold_id].filter(Boolean)), [sel]);

  const timeline = useMemo<Data[]>(() => ["sky", "hot", "cold", "excluded", "unknown"].map((role) => {
    const f = files.filter((x) => x.role === role);
    return {
      type: "scatter", mode: "markers", name: role, x: f.map((x) => x.header.start_time), y: f.map(() => role),
      customdata: f.map((x) => x.id), marker: { color: ROLE_COLOUR[role], size: f.map((x) => (x.id === selectedId ? 16 : 11)), symbol: f.map((x) => (chosen.has(x.id) ? "diamond" : "circle")) },
      text: f.map((x) => `${obsTitle(x, pointing.find((p) => p.file_id === x.id))}<br>${x.header.duration_s.toFixed(0)} s`), hoverinfo: "x+text",
    } as Data;
  }).filter((t: any) => t.x.length), [files, chosen, selectedId, pointing]);

  if (!view) return null;
  const nCount = (r: Role) => files.filter((f) => f.role === r).length;
  const setups = new Set(files.map(receiver));
  const day = files[0]?.header.start_time.slice(0, 10);

  return (
    <>
      <header className="head"><div><h2>Recordings</h2>
        <p>{day}: {nCount("sky")} sky, {nCount("hot")} hot, {nCount("cold")} cold{nCount("excluded") ? `, ${nCount("excluded")} left out` : ""}{nCount("unknown") ? `, ${nCount("unknown")} unknown` : ""}.
          {setups.size === 1 && files[0] ? ` All at ${receiver(files[0])}.` : ""}</p></div>
        <button className="primary" onClick={() => setStep("pointing")}>See them on the sky</button></header>
      {view.missing_files.length > 0 && <div className="stale" role="alert"><span>{view.missing_files.length === files.length ? "The recordings are" : `${view.missing_files.length} recordings are`} no longer where this session left them. If you moved them, show me the folder.</span><button disabled={!!busy} onClick={() => setFinding(true)}>Find them</button></div>}
      {finding && <FolderPicker start="" onClose={() => setFinding(false)} onPick={(l) => { setFinding(false); void relink(l.path); }} />}
      <section>
        <PlotPanel data={timeline} height={190} layout={{ margin: { l: 70, r: 16, t: 8, b: 36 }, xaxis: { type: "date", title: { text: "UTC" }, gridcolor: "rgba(255,255,255,.09)" }, yaxis: { gridcolor: "rgba(255,255,255,.09)", categoryorder: "array", categoryarray: ["unknown", "excluded", "cold", "hot", "sky"] }, showlegend: false }}
          onPointClick={(id) => typeof id === "string" && select(id)} />
        <p className="muted small">Diamonds are the hot and cold recordings used for calibration: the ones nearest in time to the middle of the sky recordings.</p>
      </section>
      <ul className="recs">{files.map((f) => <Rec key={f.id} f={f} p={pointing.find((p) => p.file_id === f.id)} selected={f.id === selectedId} chosen={chosen.has(f.id)} showSetup={setups.size > 1}
        onSelect={() => select(f.id)} onPatch={(b) => patchFile(f.id, b)} onFlags={() => setFlagsFor(f)} disabled={!!busy} />)}</ul>
      {(sel?.flags ?? []).length > 0 && <section><h3>Calibration selection</h3><FlagList flags={sel!.flags} /></section>}
      {flagsFor && <Popup title={obsTitle(flagsFor, pointing.find((p) => p.file_id === flagsFor.id))} width={560} onClose={() => setFlagsFor(null)}><p className="path">{fileName(flagsFor.path)}</p><FlagList flags={flagsFor.flags} /></Popup>}
    </>
  );
}

function Rec({ f, p, selected, chosen, showSetup, onSelect, onPatch, onFlags, disabled }: { f: FileEntry; p?: PointingResult; selected: boolean; chosen: boolean; showSetup: boolean; onSelect: () => void; onPatch: (b: Record<string, unknown>) => void; onFlags: () => void; disabled: boolean }) {
  const name = fileName(f.path);
  const cls = (k: string) => (k in f.user_overrides ? "changed" : undefined);
  const levels = f.flags.map((x) => x.level);
  const worst = levels.includes("error") ? "error" : levels.includes("warning") ? "warning" : "info";
  const angle = (k: "alt_deg" | "az_deg", label: string) => (
    <label className="angle">{label}<input type="number" step="any" defaultValue={f[k] ?? ""} key={`${k}${f[k]}`} className={cls(k)} disabled={disabled} aria-label={`${label} of ${name}`}
      onBlur={(e) => e.target.value !== "" && Number(e.target.value) !== f[k] && onPatch({ [k]: Number(e.target.value) })} /></label>);
  return (
    <li className={`${f.role}${selected ? " on" : ""}`} onClick={onSelect}>
      <i className="dot" />
      <div className="what"><b>{obsTitle(f, p)}</b>{chosen && <span className="pill">used for calibration</span>}
        {f.header.crc_ok === false && <span className="pill error">header checksum failed</span>}
        <span className="muted">{utcTime(f.header.start_time)} UTC, {f.header.duration_s.toFixed(1)} s{showSetup ? `, ${receiver(f)}` : ""}</span>
        <small className="path">{name}</small></div>
      <div className="edit" onClick={(e) => e.stopPropagation()}>
        {angle("alt_deg", "Alt")}{angle("az_deg", "Az")}
        <select value={f.role} disabled={disabled} className={cls("role")} aria-label={`role of ${name}`} onChange={(e) => onPatch({ role: e.target.value })}>{ROLES.map((r) => <option key={r}>{r}</option>)}</select>
        {f.flags.length > 0 ? <button className={`pill ${worst}`} onClick={onFlags}>{f.flags.length} {f.flags.length > 1 ? "flags" : "flag"}</button> : <span />}
      </div>
    </li>
  );
}
