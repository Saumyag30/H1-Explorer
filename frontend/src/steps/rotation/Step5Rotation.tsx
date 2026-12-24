import { useCallback, useEffect, useMemo, useState } from "react";
import type { LineView, RotationPoint } from "../../api/types";
import { FlagList } from "../../components/FlagList";
import { LessonLink } from "../../components/LessonLink";
import { Icon } from "../../components/Icon";
import { fileName, lb } from "../../components/names";
import { Popup } from "../../components/Popup";
import { SettingsPanel } from "../../components/SettingsPanel";
import { PlotPanel } from "../../plots/PlotPanel";
import { useApp } from "../../store/app";
import { useProcess } from "../../store/process";
import { useRotation } from "../../store/rotation";
import { CONSTANT_LABEL, covers, curveTraces, plotRange, pointKey, rangesText, recommended, toCsv, tracerName } from "./curve";
import { EdgeView } from "./EdgeView";
import { Geometry } from "./Geometry";

const pm = (lo: number, hi: number, d: number): string => (Math.max(lo, hi) < 0.5 * 10 ** -d ? `± <${(10 ** -d).toFixed(d)}` : Math.abs(lo - hi) < 0.6 * 10 ** -d ? `± ${((lo + hi) / 2).toFixed(d)}` : `+${hi.toFixed(d)} / \u2212${lo.toFixed(d)}`);
const signed = (x: number) => Math.abs(x) < 0.5 ? "0" : `${x < 0 ? "\u2212" : "+"}${Math.abs(x).toFixed(0)}`;

function Spark({ line }: { line: LineView }) {
  const d = useMemo(() => {
    const [a, b] = line.emission_vrange, top = Math.max(line.summary.peak_k, 1e-6);
    let path = "", pen = false;
    for (let i = 0; i < line.v.length; i += 6) {
      const v = line.v[i], t = line.T_smooth[i];
      if (v === null || t === null || v < a || v > b) { pen = false; continue; }
      path += `${pen ? "L" : "M"}${((90 * (v - a)) / (b - a)).toFixed(1)} ${(23 - 21 * Math.max(t / top, -0.05)).toFixed(1)}`; pen = true;
    }
    return path;
  }, [line]);
  return <svg className="spark" viewBox="0 0 90 26" aria-hidden="true"><path d={d} /></svg>;
}

export function Step5Rotation() {
  const { view, pointing, selectedId, select, patchSettings, busy, setStep } = useApp();
  const { version, running, runAll } = useProcess();
  const R = useRotation();
  const { methods, curves, method, lines, result, left } = R;
  const [popup, setPopup] = useState<"settings" | "table" | null>(null);
  const [showCat, setShowCat] = useState(false);
  const [showObjects, setShowObjects] = useState(false);
  const [resid, setResid] = useState(false);
  const [copied, setCopied] = useState("");

  const sky = useMemo(() => (view?.session.files ?? []).filter((f) => f.role === "sky"), [view?.session.files]);
  const skyKey = sky.map((f) => f.id).join(",");
  useEffect(() => { void R.load(skyKey ? skyKey.split(",") : []); }, [skyKey, version]);

  const rows = useMemo(() => pointing.filter((p) => lines[p.file_id]).map((p) => ({ id: p.file_id, l: p.summary.l_deg, b: p.summary.b_deg })).sort((a, b) => a.l - b.l), [pointing, lines]);
  const m = methods.find((x) => x.key === method) ?? null;
  const eff = view?.settings_effective;
  const inner = Boolean(m?.key === "outer_tracers" && eff?.outer.allow_inner);
  const here = view?.session.workspace_dir ?? null;
  useEffect(() => {      // another session: go on with the method and pointings it was last run with
    if (!here || R.session === here || !methods.length || !rows.length) return;
    const saved = view?.session.results_index?.rotation, sm = methods.find((x) => x.key === saved?.method);
    R.adopt(here, sm?.key ?? null, sm ? rows.filter((r) => covers(sm, r.l) && !saved!.file_ids.includes(r.id)).map((r) => r.id) : []);
  }, [here, R.session, methods, rows]);
  useEffect(() => {      // first visit, or a session the last method cannot use: take the method that covers most pointings
    if (R.session !== here || !methods.length || !rows.length || (m && (rows.some((r) => covers(m, r.l)) || inner))) return;
    const n = (k: (typeof methods)[number]) => rows.filter((r) => covers(k, r.l)).length;
    R.setMethod([...methods].sort((a, b) => n(b) - n(a))[0].key);
  }, [methods, rows, m, inner, R.session, here]);

  const usable = useCallback((l: number) => Boolean(m && (covers(m, l) || inner)), [m, inner]);
  const ids = rows.filter((r) => usable(r.l) && !left[r.id]).map((r) => r.id);
  const settingsKey = JSON.stringify([eff?.rotation, m && eff?.[m.settings_step]]);
  useEffect(() => { if (R.loaded && R.session === here) void R.run(ids); }, [R.loaded, R.session, here, lines, method, ids.join(","), settingsKey]);

  const c = result?.constants, r0 = c?.r0_kpc ?? 8.5;
  const same = curves.find((k) => k.constants === c?.key);
  const names = useMemo(() => Object.fromEntries((view?.session.files ?? []).map((f) => [f.id, fileName(f.path)])), [view?.session.files]);
  const plot = useMemo(() => {
    if (!result || !c) return null;
    const data: any[] = curves.flatMap((k) => curveTraces(k, k.constants === c.key));
    const err = (lo: number[], hi: number[], color: string) => ({ type: "data", symmetric: false, array: hi, arrayminus: lo, color, thickness: 1.2, width: 3 });
    const hover = (p: RotationPoint) => `${lb(p.l_deg, p.b_deg)}, ${tracerName(p)}<br>R ${p.r_kpc.toFixed(2)} kpc, Θ ${p.theta_kms.toFixed(0)} km/s${p.flags.length ? `<br>${p.flags.join("<br>")}` : ""}`;
    if (showObjects) { const o = result.points.flatMap((p) => p.objects.map((x) => ({ ...x, id: p.file_id }))); data.push({ type: "scatter", mode: "markers", x: o.map((x) => x.r_kpc), y: o.map((x) => x.theta_kms), text: o.map((x) => x.name), customdata: o.map((x) => x.id), name: "single objects", marker: { size: 5, color: "rgba(127,233,255,.45)" }, hovertemplate: "%{text}<extra></extra>" }); }
    if (showCat) data.push({ type: "scatter", mode: "markers", x: result.points.map((p) => p.r_kpc), y: result.points.map((p) => p.theta_cat_kms), customdata: result.points.map((p) => p.file_id), name: "same objects, catalogue velocity", marker: { size: 10, symbol: "diamond-open", color: "#a9b4ca" }, hovertemplate: "catalogue velocity: Θ %{y:.0f} km/s<extra></extra>" });
    const kinds = m?.key === "outer_tracers" ? (["maser", "stellar"] as const) : ([null] as const);
    for (const kind of kinds) for (const flagged of [false, true]) {
      const p = result.points.filter((x) => x.tracer === kind && x.flagged === flagged);
      if (!p.length) continue;
      const color = kind === "stellar" ? "#ffe2b8" : "#7fe9ff", shape = kind === "stellar" ? "square" : "circle";
      const base = kind === "maser" ? "you, maser distances" : kind === "stellar" ? "you, stellar distances" : "your points";
      data.push({ type: "scatter", mode: "markers", x: p.map((x) => x.r_kpc), y: p.map((x) => x.theta_kms), text: p.map(hover), customdata: p.map((x) => x.file_id), name: flagged ? `${base}, flagged` : base,
        error_x: err(p.map((x) => x.r_lo), p.map((x) => x.r_hi), color), error_y: err(p.map((x) => x.theta_lo), p.map((x) => x.theta_hi), color),
        marker: { size: p.map((x) => (x.file_id === selectedId ? 17 : 11)), symbol: flagged ? `${shape}-open` : shape, color, line: { width: 2, color } }, hovertemplate: "%{text}<extra></extra>" });
    }
    const range = plotRange(result.points, c.r0_kpc);
    const shapes: any[] = [{ type: "line", xref: "x", yref: "paper", x0: c.r0_kpc, x1: c.r0_kpc, y0: 0, y1: 1, line: { color: "#ffe2b8", width: 1, dash: "dot" } }];
    const notes: any[] = [{ x: c.r0_kpc, y: 0, xref: "x", yref: "paper", text: "Sun, R0", showarrow: false, xanchor: "left", yanchor: "bottom", xshift: 5, font: { color: "#ffe2b8", size: 12 } }];
    if (m?.recommended_l) {
      const [a, b] = m.recommended_l.map((l) => c.r0_kpc * Math.sin((l * Math.PI) / 180));
      shapes.unshift({ type: "rect", xref: "x", yref: "paper", x0: a, x1: b, y0: 0, y1: 1, fillcolor: "rgba(127,233,255,.06)", line: { width: 0 }, layer: "below" });
      notes.push({ x: b, y: 1, xref: "x", yref: "paper", text: `most reliable, l ${m.recommended_l.join("° to ")}°`, showarrow: false, xanchor: "right", yanchor: "top", xshift: -5, font: { color: "#a9b4ca", size: 12 } });
    }
    const axis = (t: string, r: number[]) => ({ title: { text: t }, gridcolor: "rgba(255,255,255,.09)", zeroline: false, range: r });
    return { data, x: range.x, layout: { xaxis: axis("distance from the Galactic centre, R (kpc)", range.x), yaxis: axis("rotation speed, Θ (km/s)", range.y), shapes, annotations: notes, margin: { l: 58, r: 14, t: 66, b: 52 }, legend: { orientation: "h", x: 0, y: 1.01, yanchor: "bottom", font: { size: 12 }, itemsizing: "constant" } } as any };
  }, [result, curves, showCat, showObjects, selectedId, m]);
  const residual = useMemo(() => {
    if (!result || !same || !plot) return null;
    const p = result.points.filter((x) => x.diff[same.key] !== null);
    return { data: [{ type: "scatter", mode: "markers", x: p.map((x) => x.r_kpc), y: p.map((x) => x.diff[same.key]), customdata: p.map((x) => x.file_id), text: p.map((x) => lb(x.l_deg, x.b_deg)), error_y: { type: "data", symmetric: false, array: p.map((x) => x.theta_hi), arrayminus: p.map((x) => x.theta_lo), color: "#7fe9ff", thickness: 1.2, width: 3 },
      marker: { size: 10, color: "#7fe9ff", symbol: p.map((x) => (x.flagged ? "circle-open" : "circle")), line: { width: 2 } }, hovertemplate: "%{text}: %{y:+.0f} km/s<extra></extra>" }] as any[],
      layout: { xaxis: { gridcolor: "rgba(255,255,255,.09)", range: plot.x, title: { text: "R (kpc)" } }, yaxis: { gridcolor: "rgba(255,255,255,.09)", zerolinecolor: "#fbbf24", title: { text: "km/s" } }, showlegend: false, margin: { l: 58, r: 14, t: 10, b: 44 } } as any };
  }, [result, same, plot]);
  const pick = useCallback((id: unknown) => { if (typeof id === "string") select(id); }, [select]);

  if (!view || !eff) return null;
  const head = (extra?: JSX.Element) => <header className="head"><div><h2>Rotation curve</h2><p>From your hydrogen lines to how fast the Milky Way turns.</p></div>{extra}</header>;
  if (!R.loaded && !rows.length) return <>{head()}<div className="empty"><p>Loading your spectra</p></div></>;
  if (!rows.length || !m) return <>{head()}<div className="empty"><b>No hydrogen lines yet</b><p>The curve needs calibrated lines from the Spectra step.{R.error ? ` The server says: ${R.error}.` : ""}</p>
    <p><button className="primary" disabled={!!running || !!busy} onClick={() => runAll()}>{running ? "Running" : "Run every stage"}</button></p></div></>;

  const sel = rows.find((r) => r.id === selectedId) ?? rows.find((r) => ids.includes(r.id)) ?? rows[0];
  const detail = result?.details[sel.id];
  const mine = (result?.points ?? []).filter((p) => p.file_id === sel.id);
  const good = result?.points.filter((p) => !p.flagged && same && p.diff[same.key] !== null).map((p) => p.diff[same!.key]!).sort((a, b) => a - b) ?? [];
  const median = good.length ? (good[(good.length - 1) >> 1] + good[good.length >> 1]) / 2 : null;
  const flagged = result?.points.filter((p) => p.flagged).length ?? 0;
  const ks = eff.rotation, off = !!busy || !!running;
  const copy = async () => { try { await navigator.clipboard.writeText(toCsv(result!, (id) => names[id])); setCopied("Copied"); } catch { setCopied("Your browser blocked the clipboard"); } };
  const table = result && <div className="scroll"><table>
    <thead><tr><th>Pointing</th><th>From</th><th className="num">v (km/s)</th><th className="num">R (kpc)</th><th className="num">Θ (km/s)</th>{same && <th className="num">Θ − {same.label}</th>}<th>Flags</th></tr></thead>
    <tbody>{result.points.map((p) => <tr key={pointKey(p)} title="Show this pointing" className={p.file_id === sel.id ? "sel" : undefined} onClick={() => select(p.file_id)}>
      <td>{lb(p.l_deg, p.b_deg)}</td><td>{tracerName(p)}{p.objects.length ? ` (${p.objects.length})` : ""}</td><td className="num">{p.v_kms.toFixed(1)}{p.v_err_kms > 0 ? ` ± ${p.v_err_kms.toFixed(1)}` : ""}</td>
      <td className="num">{p.r_kpc.toFixed(2)} {pm(p.r_lo, p.r_hi, 2)}</td><td className="num">{p.theta_kms.toFixed(0)} {pm(p.theta_lo, p.theta_hi, 0)}</td>{same && <td className="num">{p.diff[same.key] === null ? "" : signed(p.diff[same.key]!)}</td>}
      <td className="codes">{p.flags.join(", ").replace(/_/g, " ").toLowerCase()}</td></tr>)}</tbody></table></div>;

  return (
    <div aria-busy={R.busy}>
      {head(<button className="primary" disabled={!result?.points.length} onClick={() => setStep("export")}>Export</button>)}
      <div className="methods" role="radiogroup" aria-label="Method">
        {methods.map((x) => { const n = rows.filter((r) => covers(x, r.l)).length; return (
          <button key={x.key} role="radio" aria-checked={x.key === m.key} className={x.key === m.key ? "on" : undefined} disabled={!n && !(x.key === "outer_tracers" && eff.outer.allow_inner)} onClick={() => R.setMethod(x.key)}>
            <b>{x.title}</b><span>{x.summary}</span>
            <small>{n ? `Fits ${n} of your ${rows.length} pointings.` : "None of your pointings fit."} Needs l {rangesText(x)}.</small></button>); })}
      </div>
      <div className="bar">
        <label>R0 and V0 <select aria-label="R0 and V0" disabled={off} value={ks.constants} onChange={(e) => patchSettings("rotation", { constants: e.target.value })}>
          {[...Object.entries(view.constants), ["custom", [ks.custom_r0_kpc, ks.custom_v0_kms]] as const].map(([k, [r, v]]) => <option key={k} value={k}>{CONSTANT_LABEL[k] ?? k}: {r} kpc, {v} km/s</option>)}</select></label>
        <button disabled={off} onClick={() => setPopup("settings")}><Icon name="sliders" />Settings</button>
        <button disabled={!result?.points.length} onClick={() => { setCopied(""); setPopup("table"); }}><Icon name="table" />Results</button>
        <label><input type="checkbox" checked={resid} disabled={!same} onChange={(e) => setResid(e.target.checked)} /> difference</label>
        {m.key === "outer_tracers" && <><label><input type="checkbox" checked={showCat} onChange={(e) => setShowCat(e.target.checked)} /> catalogue velocities</label><label><input type="checkbox" checked={showObjects} onChange={(e) => setShowObjects(e.target.checked)} /> single objects</label></>}
      </div>
      {view.stale.includes("line") && <div className="stale"><span>Settings of an earlier step changed, so these lines are out of date.</span><button disabled={off} onClick={() => runAll()}>{running ? "Running" : "Run again"}</button></div>}
      {R.error && <div className="stale" role="alert">{R.error}</div>}
      <div className="curve">
        <div>
          {plot && <PlotPanel height={430} data={plot.data} layout={plot.layout} onPointClick={pick} />}
          {resid && residual && <><h3>Your points minus {same!.label}</h3><PlotPanel height={190} data={residual.data} layout={residual.layout} onPointClick={pick} /></>}
          <p className="muted">{!result?.points.length ? "No point yet: tick at least one pointing that this method fits." : <>
            {median !== null ? `Your ${good.length} unflagged point${good.length > 1 ? "s" : ""} differ from ${same!.label} by ${signed(median)} km/s (median). ` : same ? "Every point carries a flag, so no average is given. " : "No published curve uses these constants, so none is directly comparable. "}
            {flagged > 0 && `Hollow symbols (${flagged}) are flagged. `}Click a point to inspect it.</>}</p>
        </div>
        <div>
          <div className="picks"><h3>Pointings</h3>{m.recommended_l && <button className="link" onClick={() => R.toggle(rows.filter((r) => !recommended(m, r.l)).map((r) => r.id), rows.some((r) => usable(r.l) && !recommended(m, r.l) && left[r.id]))}>
            {rows.some((r) => usable(r.l) && !recommended(m, r.l) && left[r.id]) ? "Use all" : `Only l ${m.recommended_l.join("° to ")}°`}</button>}</div>
          <ul className="pick">{rows.map((r) => { const ok = usable(r.l); return (
            <li key={r.id} className={`${r.id === sel.id ? "on" : ""} ${ok ? "" : "off"}`}>
              <input type="checkbox" aria-label={`Use ${lb(r.l, r.b)}`} disabled={!ok} checked={ok && !left[r.id]} onChange={(e) => R.toggle([r.id], e.target.checked)} />
              <button onClick={() => select(r.id)} title={names[r.id]}><span>{lb(r.l, r.b)}<small>{!ok ? "outside this method's range" : m.recommended_l && !recommended(m, r.l) ? "less reliable longitude" : ""}</small></span><Spark line={lines[r.id]} /></button></li>); })}</ul>
        </div>
      </div>
      <section className="curve">
        <div><h3>What happened at {lb(sel.l, sel.b)}</h3>
          {!detail ? <p className="muted">This pointing is not in the run.</p> : detail.skipped ? <p className="muted">Not used: {detail.skipped}.</p> : <>
            <EdgeView line={lines[sel.id]} detail={detail} dcMaskKhz={eff.spectra.dc_mask_khz} fitted={m.key === "tangent_erfc"} />
            <p className="muted">{detail.objects ? "Each triangle is a catalogue object in your beam, at its published velocity. A filled one matches a component of your line, so its distance is used."
              : m.key === "tangent_erfc" ? "The solid vertical line is the terminal velocity: the fastest gas along this line of sight, which sits at the tangent point." : "The diamond is where your line falls below the noise threshold. It reads higher than the true terminal velocity."} The pale band is the receiver's centre spike, which is masked.</p></>}</div>
        <div><h3>Where that gas is</h3><LessonLink chapter="galaxy">How the tangent point works</LessonLink><Geometry l={sel.l} r0={r0} beam={view.session.profile.antenna?.hpbw_deg ?? 20} points={mine} detail={detail} tangent={m.settings_step === "tangent"} />
          {mine.map((p) => <p key={pointKey(p)} className="mono small">R {p.r_kpc.toFixed(2)} kpc, Θ {p.theta_kms.toFixed(0)} km/s{p.tracer ? ` (${tracerName(p)})` : ""}</p>)}</div>
      </section>
      <section><h3>Flags for this method</h3><FlagList flags={result?.flags ?? []} empty="Nothing to check." /></section>
      <section><h3>Sources</h3><ul className="sources">{[...m.references, ...curves.map((k) => k.citation)].map((s) => <li key={s}>{s}</li>)}</ul></section>
      {popup === "table" && result && <Popup title="Results" width={1040} onClose={() => setPopup(null)} footer={<><button className="primary" onClick={copy}>Copy as CSV</button><span className="muted" role="status">{copied}</span></>}>{table}</Popup>}
      {popup === "settings" && <Popup title="Rotation settings" onClose={() => setPopup(null)}>
        <h3>R0, V0 and the LSR</h3>
        <SettingsPanel schema={{ properties: Object.fromEntries(Object.entries(view.settings_schemas.rotation.properties ?? {}).filter(([k]) => k !== "constants" && (ks.constants === "custom" || !k.startsWith("custom")))) }} values={ks} disabled={off} onChange={(v) => patchSettings("rotation", v)} />
        <h3>{m.title}</h3>
        {Object.entries(m.presets).map(([name, v]) => <p key={name} className="bar"><button disabled={off} onClick={() => patchSettings(m.settings_step, v)}>Use {name}</button></p>)}
        <SettingsPanel schema={view.settings_schemas[m.settings_step]} values={eff[m.settings_step]} disabled={off} onChange={(v) => patchSettings(m.settings_step, v)} />
      </Popup>}
    </div>
  );
}
