import { useEffect, useMemo } from "react";
import type { PointingResult } from "../api/types";
import { FlagList } from "../components/FlagList";
import { Num } from "../components/Num";
import { SettingsPanel } from "../components/SettingsPanel";
import { StepHeader } from "../components/StepHeader";
import { SkyView } from "../sky/SkyView";
import { useApp } from "../store/app";

export function Step2Pointing() {
  const { view, pointing, pointingStale, selectedId, select, runPointing, patchSettings, busy } = useApp();
  useEffect(() => { if (view && !pointing.length && !busy) void runPointing(); }, [view]);   // pointing is cheap: run on entry
  const files = new Map((view?.session.files ?? []).map((f) => [f.id, f]));
  const sel = pointing.find((p) => p.file_id === selectedId) ?? pointing[0];
  const sorted = useMemo(() => [...pointing].sort((a, b) => a.time_mid.localeCompare(b.time_mid)), [pointing]);
  if (!view) return <div className="muted">Create or open a session first.</div>;

  return (
    <div>
      <StepHeader title="Pointing" purpose="From horn angles to the sky.">
        {pointingStale && <span className="pill warning">stale</span>}
        <button className="primary" disabled={!!busy} onClick={() => runPointing()}>Run</button>
      </StepHeader>
      <div className="grid2">
        <div>{sel ? <Calculation r={sel} name={files.get(sel.file_id)?.path.split(/[\\/]/).pop() ?? ""} site={view.session.profile.site} sorted={sorted} select={select} /> : <div className="muted">No pointings yet. Press Run.</div>}</div>
        <SkyView results={pointing} selectedId={sel?.file_id ?? null} onSelect={(id) => id && select(id)} />
      </div>
      <div className="card" style={{ marginTop: 16, overflow: "auto" }}>
        <table>
          <thead><tr><th>File</th><th>Role</th><th className="num">Alt</th><th className="num">Az</th><th className="num">RA</th><th className="num">Dec</th><th className="num">l</th><th className="num">b</th><th className="num">LSR (km/s)</th><th>Flags</th></tr></thead>
          <tbody>{sorted.map((p) => (
            <tr key={p.file_id} className={p.file_id === sel?.file_id ? "sel" : undefined} onClick={() => select(p.file_id)}>
              <td>{files.get(p.file_id)?.path.split(/[\\/]/).pop()}</td><td>{p.role}</td>
              <td className="num">{p.alt_deg.toFixed(1)}</td><td className="num">{p.az_deg.toFixed(1)}</td>
              <td className="num mono">{p.summary.ra_hms}</td><td className="num mono">{p.summary.dec_dms}</td>
              <td className="num">{p.summary.l_deg.toFixed(2)}</td><td className="num">{p.summary.b_deg.toFixed(2)}</td>
              <td className="num">{p.lsr.total_kms.toFixed(2)}</td><td>{p.flags.length || ""}</td></tr>))}</tbody>
        </table>
      </div>
      {view.settings_schemas.pointing && (
        <div className="card" style={{ marginTop: 16 }}><h3>Settings</h3>
          <SettingsPanel schema={view.settings_schemas.pointing} values={view.session.settings.pointing ?? {}} disabled={!!busy} onChange={(v) => patchSettings("pointing", v)} />
        </div>)}
    </div>
  );
}

function Calculation({ r, name, site, sorted, select }: { r: PointingResult; name: string; site: { lat_deg: number; lon_deg: number; height_m: number }; sorted: PointingResult[]; select: (id: string) => void }) {
  const s = r.summary;
  const i = sorted.findIndex((p) => p.file_id === r.file_id);
  return (
    <div className="card">
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h3 style={{ margin: 0 }}>{name}</h3>
        <span className="row"><button disabled={i <= 0} onClick={() => select(sorted[i - 1].file_id)}>◀</button><button disabled={i >= sorted.length - 1} onClick={() => select(sorted[i + 1].file_id)}>▶</button></span>
      </div>
      <table className="calc" style={{ marginTop: 8 }}><tbody>
        <tr><th>1. Horn</th><td>alt <Num value={r.alt_deg} unit="deg" digits={1} formula="Altitude used (after the elevation > 90 rule and any pointing offset)" /> az <Num value={r.az_deg} unit="deg" digits={1} formula="Azimuth from geographic north through east" /></td></tr>
        <tr><th>Site</th><td className="mono">{site.lat_deg.toFixed(5)}° N, {site.lon_deg.toFixed(5)}° E, {site.height_m} m</td></tr>
        <tr><th>Mid time (UTC)</th><td className="mono">{r.time_mid.replace("T", " ").replace("Z", "")}</td></tr>
        <tr><th>2. Sidereal time</th><td><Num value={s.lst_hours} unit="h" digits={3} formula="Apparent local sidereal time at the site" /> hour angle <Num value={s.hour_angle_deg} unit="deg" digits={1} formula="LST − RA (ICRS RA, approximate)" /> airmass <Num value={s.airmass} digits={2} formula="1 / sin(altitude), plane-parallel" /></td></tr>
        <tr><th>3. RA, Dec</th><td className="mono">{s.ra_hms}  {s.dec_dms}</td></tr>
        <tr><th>4. Galactic</th><td>l <Num value={s.l_deg} unit="deg" formula="Galactic longitude from ICRS" /> b <Num value={s.b_deg} unit="deg" formula="Galactic latitude from ICRS" /></td></tr>
        <tr><th>5. LSR correction</th><td><Num value={r.lsr.barycentric_kms} digits={2} formula="Earth rotation + orbit (astropy barycentric correction)" /> + <Num value={r.lsr.solar_kms} digits={2} formula={r.lsr.frame === "lsrk" ? "20 km/s toward the B1900 (18h, +30) apex, projected on the line of sight" : "Schoenrich et al. (2010) solar motion projected on the line of sight"} /> = <b className="mono">{r.lsr.total_kms.toFixed(2)} km/s</b> ({r.lsr.frame.toUpperCase()})</td></tr>
        <tr><th>6. Tangent method</th><td>{r.tangent.usable ? <>possible, R_t = <Num value={r.tangent.r_tangent_kpc} unit="kpc" formula="R0 |sin l|" /></> : "not possible at this l (needs 0 < l < 90 or 270 < l < 360)"}</td></tr>
        <tr><th>Sun / Moon</th><td className="muted">{(["sun", "moon"] as const).map((k) => `${k} ${r.bodies[k].separation_deg?.toFixed(0)}° away (alt ${r.bodies[k].alt_deg.toFixed(0)}°)`).join(" · ")}</td></tr>
      </tbody></table>
      <h3 style={{ marginTop: 12 }}>Flags</h3><FlagList flags={r.flags} empty="No flags for this pointing." />
    </div>
  );
}
