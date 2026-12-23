import { useMemo, useState, type ReactNode } from "react";
import type { PointingResult } from "../api/types";
import { FlagList } from "../components/FlagList";
import { Icon } from "../components/Icon";
import { fileName, lb, obsTitle } from "../components/names";
import { Num } from "../components/Num";
import { Popup } from "../components/Popup";
import { SettingsPanel } from "../components/SettingsPanel";
import { useApp } from "../store/app";

export function Step2Pointing() {
  const { view, pointing, pointingStale, selectedId, select, runPointing, patchSettings, busy } = useApp();
  const [pop, setPop] = useState<"table" | "settings" | "how" | null>(null);
  const files = new Map((view?.session.files ?? []).map((f) => [f.id, f]));
  const sel = pointing.find((p) => p.file_id === selectedId) ?? pointing[0];
  const sorted = useMemo(() => [...pointing].sort((a, b) => a.time_mid.localeCompare(b.time_mid)), [pointing]);
  if (!view) return null;
  const i = sorted.findIndex((p) => p.file_id === sel?.file_id);
  const file = sel && files.get(sel.file_id);
  return (
    <>
      <header className="head"><div><h2>{sel ? lb(sel.summary.l_deg, sel.summary.b_deg) : "Sky"}</h2>
        <p>{file ? (file.role === "cold" ? "The cold sky used for calibration." : "Where the horn pointed, step by step.") : "No pointing has been computed yet."}</p></div></header>
      <div className="actions">
        <button className="icon" disabled={i <= 0} onClick={() => select(sorted[i - 1].file_id)} aria-label="Previous pointing"><Icon name="left" /></button>
        <button className="icon" disabled={i < 0 || i >= sorted.length - 1} onClick={() => select(sorted[i + 1].file_id)} aria-label="Next pointing"><Icon name="right" /></button>
        <span className="gap" />
        <button onClick={() => setPop("table")} disabled={!sorted.length}><Icon name="table" size={18} />All</button>
        <button onClick={() => setPop("settings")}><Icon name="sliders" size={18} />Settings</button>
      </div>
      {(pointingStale || !sel) && <div className="stale"><span>{sel ? "Something changed since this was computed." : "Compute where each recording points."}</span><button className="primary" disabled={!!busy} onClick={() => runPointing()}>Compute</button></div>}
      {sel && <Calculation r={sel} site={view.session.profile.site} />}
      {sel && <section><h3>Flags</h3><FlagList flags={sel.flags} empty="No flags for this pointing." /></section>}
      {file && <section><h3>File</h3><p className="path">{fileName(file.path)}</p>{sel.provenance && <button onClick={() => setPop("how")}><Icon name="sigma" size={18} />How this was computed</button>}</section>}

      {pop === "settings" && view.settings_schemas.pointing && <Popup title="Pointing settings" width={600} onClose={() => setPop(null)}>
        <SettingsPanel schema={view.settings_schemas.pointing} values={view.session.settings.pointing ?? {}} disabled={!!busy} onChange={(v) => patchSettings("pointing", v)} /></Popup>}
      {pop === "how" && sel && <Popup title="How this was computed" width={640} onClose={() => setPop(null)}><dl className="prov">
        <dt>Function</dt><dd className="mono">{sel.provenance.function}</dd><dt>App version</dt><dd>{sel.provenance.version}</dd><dt>Formula</dt><dd>{sel.provenance.formula}</dd>
        <dt>Settings</dt><dd className="mono">{JSON.stringify(sel.provenance.settings)}</dd><dt>Inputs</dt><dd className="mono">{JSON.stringify(sel.provenance.inputs)}</dd>
        <dt>References</dt><dd>{(sel.provenance.references ?? []).join(", ")}</dd></dl></Popup>}
      {pop === "table" && <Popup title="All pointings" width={1060} onClose={() => setPop(null)}><div className="scroll"><table>
        <thead><tr><th>Observation</th><th className="num">Alt</th><th className="num">Az</th><th className="num">RA</th><th className="num">Dec</th><th className="num">l</th><th className="num">b</th><th className="num">LSR (km/s)</th><th className="num">Flags</th></tr></thead>
        <tbody>{sorted.map((p) => { const f = files.get(p.file_id); return (
          <tr key={p.file_id} className={p.file_id === sel?.file_id ? "sel" : undefined} title={f && fileName(f.path)} onClick={() => { select(p.file_id); setPop(null); }}>
            <td>{f ? obsTitle(f, p) : p.file_id}</td><td className="num">{p.alt_deg.toFixed(1)}</td><td className="num">{p.az_deg.toFixed(1)}</td>
            <td className="num mono">{p.summary.ra_hms}</td><td className="num mono">{p.summary.dec_dms}</td>
            <td className="num">{p.summary.l_deg.toFixed(2)}</td><td className="num">{p.summary.b_deg.toFixed(2)}</td>
            <td className="num">{p.lsr.total_kms.toFixed(2)}</td><td className="num">{p.flags.length || ""}</td></tr>); })}</tbody></table></div></Popup>}
    </>
  );
}

const Stage = ({ name, children, note }: { name: string; children: ReactNode; note?: ReactNode }) => <li><h4>{name}</h4><div>{children}</div>{note && <small>{note}</small>}</li>;

function Calculation({ r, site }: { r: PointingResult; site: { lat_deg: number; lon_deg: number; height_m: number } }) {
  const s = r.summary;
  return (
    <ol className="chain">
      <Stage name="Horn" note={`${site.lat_deg.toFixed(5)}° N, ${site.lon_deg.toFixed(5)}° E, ${site.height_m} m`}>
        alt <Num value={r.alt_deg} unit="°" digits={1} formula="Altitude used (after the elevation > 90 rule and any pointing offset)" />, az <Num value={r.az_deg} unit="°" digits={1} formula="Azimuth from geographic north through east" /></Stage>
      <Stage name="Time" note={<>hour angle <Num value={s.hour_angle_deg} unit="°" digits={1} formula="LST − RA (ICRS RA, approximate)" />, airmass <Num value={s.airmass} digits={2} formula="1 / sin(altitude), plane-parallel" /></>}>
        <span className="mono">{r.time_mid.replace("T", " ").replace("Z", "").slice(0, 19)}</span> UTC<br />sidereal <Num value={s.lst_hours} unit="h" digits={3} formula="Apparent local sidereal time at the site" /></Stage>
      <Stage name="Equatorial"><span className="mono">{s.ra_hms}</span> <span className="mono">{s.dec_dms}</span></Stage>
      <Stage name="Galactic">l <Num value={s.l_deg} unit="°" formula="Galactic longitude from ICRS" />, b <Num value={s.b_deg} unit="°" formula="Galactic latitude from ICRS" /></Stage>
      <Stage name="Velocity correction" note={<>Earth <Num value={r.lsr.barycentric_kms} digits={2} formula="Earth rotation + orbit (astropy barycentric correction)" /> + Sun <Num value={r.lsr.solar_kms} digits={2} formula={r.lsr.frame === "lsrk" ? "20 km/s toward the B1900 (18h, +30) apex, projected on the line of sight" : "Schoenrich et al. (2010) solar motion projected on the line of sight"} />, frame {r.lsr.frame.toUpperCase()}</>}>
        <b className="mono">{r.lsr.total_kms.toFixed(2)} km/s</b></Stage>
      <Stage name="Tangent point" note={r.tangent.usable ? undefined : "The tangent method needs l between 0° and 90°, or 270° and 360°."}>
        {r.tangent.usable ? <>R = <Num value={r.tangent.r_tangent_kpc} unit="kpc" formula="R0 |sin l|" /> from the Galactic centre</> : "None in this direction"}</Stage>
      <Stage name="Sun and Moon">{(["sun", "moon"] as const).map((k) => `${k === "sun" ? "Sun" : "Moon"} ${r.bodies[k].separation_deg?.toFixed(0)}° away`).join(", ")}</Stage>
    </ol>
  );
}
