import { useCallback, useEffect, useState } from "react";
import { ApiFailure, finish, get, post } from "../../api/client";
import type { ExportOptions, JobEvent } from "../../api/types";
import { Icon } from "../../components/Icon";
import { Popup } from "../../components/Popup";
import { useApp } from "../../store/app";
import { useProcess } from "../../store/process";
import { Markdown } from "./markdown";

const GROUPS: [string, string[]][] = [["Tables", ["summary", "rotation_points", "outer_objects"]], ["Figures, as PNG and SVG", ["sky_map", "calibration", "spectra", "rotation_curve"]], ["How it was made", ["methods", "session", "provenance"]]];
const TITLE: Record<string, string> = {
  summary: "Pointings", rotation_points: "Rotation curve points", outer_objects: "Catalogue objects", sky_map: "Sky map", calibration: "Calibration", spectra: "Spectra",
  rotation_curve: "Rotation curve", methods: "Methods and references", session: "Session", provenance: "Provenance" };
const text = (e: unknown) => (e instanceof ApiFailure ? e.body.message : "The local server did not answer. Check that the h1explorer window is still open.");
const size = (n: number) => (n >= 1e9 ? `${(n / 1e9).toFixed(1)} GB` : n >= 1e6 ? `${Math.round(n / 1e6)} MB` : "less than 1 MB");

export function Step6Export() {
  const { view, setStep, busy } = useApp();
  const { runAll, running, version } = useProcess();
  const [opt, setOpt] = useState<ExportOptions | null>(null);
  const [off, setOff] = useState<Record<string, boolean>>({});
  const [done, setDone] = useState<{ folder: string; files: string[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [working, setWorking] = useState<string | null>(null);
  const [methods, setMethods] = useState<string | null>(null);
  const [copied, setCopied] = useState("");
  const [cache, setCache] = useState<number | null>(null);

  const load = useCallback(async () => {
    try { setOpt(await get<ExportOptions>("/export")); setCache((await get<{ size_bytes: number }>("/cache")).size_bytes); } catch (e) { setError(text(e)); }
  }, []);
  useEffect(() => { void load(); }, [version, view?.stale.join(",")]);

  const doing = async (label: string, fn: () => Promise<void>) => {
    setWorking(label); setError(null);
    try { await fn(); } catch (e) { setError(text(e)); } finally { setWorking(null); }
  };
  /** Bring every result up to date, ending with the rotation curve as it was last run. */
  const again = () => doing("Running", async () => {
    const saved = (await get<{ session: { results_index?: { rotation?: object } } }>("/session")).session.results_index?.rotation;
    if (!opt || opt.stale.length !== 1 || opt.stale[0] !== "rotation") await runAll();
    if (saved && !useProcess.getState().error) await post("/rotation/run", saved);
    await load();
  });

  const head = <header className="head"><div><h2>Export</h2><p>Your tables, figures and a methods text, together in one new folder.</p></div></header>;
  if (!view || !opt) return <>{head}<div className="empty"><p>{error ?? "Checking what is ready"}</p></div></>;
  const wait = !!working || !!busy || !!running;
  const ready = opt.outputs.filter((o) => !o.missing), chosen = ready.filter((o) => !off[o.key]).map((o) => o.key);
  const noLines = !!opt.outputs.find((o) => o.key === "summary")?.missing, noCurve = !!opt.outputs.find((o) => o.key === "rotation_curve")?.missing;
  const run = () => doing("Exporting", async () => { setDone(null); setDone(await finish(await post<JobEvent>("/export", { outputs: chosen }))); });

  return <>
    {head}
    {noLines ? <div className="stale"><span>There are no spectra to export yet.</span><button disabled={wait} onClick={again}>{working || running ? "Running" : "Run every stage"}</button></div>
      : opt.stale.length > 0 ? <div className="stale"><span>Settings changed after these results were made. Run them again, so that the files and the methods text agree.</span><button disabled={wait} onClick={again}>{working || running ? "Running" : "Run again"}</button></div>
      : noCurve && <div className="stale"><span>There is no rotation curve yet. You can export the rest without it.</span><button onClick={() => setStep("rotation")}>Go to Rotation</button></div>}
    {error && <div className="stale" role="alert">{error}</div>}
    <div className="outputs">{GROUPS.map(([name, keys]) => <fieldset key={name}><legend>{name}</legend>
      {keys.map((k) => { const o = opt.outputs.find((x) => x.key === k)!; return (
        <div key={k} className={o.missing ? "off" : undefined}>
          <label><input type="checkbox" checked={!o.missing && !off[k]} disabled={!!o.missing || wait} onChange={(e) => setOff({ ...off, [k]: !e.target.checked })} />
            <span><b>{TITLE[k]}</b><small>{o.missing ? `${o.missing}.` : `${o.about}.`}</small></span></label>
          {k === "methods" && !o.missing && <button className="link" onClick={() => { setCopied(""); void get<{ markdown: string }>("/export/methods").then((m) => setMethods(m.markdown)).catch((e) => setError(text(e))); }}>Read it</button>}
        </div>); })}</fieldset>)}</div>
    {cache !== null && cache > 0 && <section><h3>Disk space</h3><p className="muted">This session keeps {size(cache)} of computed spectra, so that it reopens quickly. Clearing them is safe: they are computed again from your recordings when needed.</p>
      <p><button disabled={wait} onClick={() => doing("Clearing", async () => { await post("/cache/clear"); await load(); })}>Clear computed spectra</button></p></section>}
    <div className="go">
      {done && <div className="card saved" role="status"><div><b>Saved {done.files.length} files</b><p className="path">{done.folder}</p></div>
      <button className="primary" onClick={() => doing("Opening", async () => { await post("/export/open", { folder: done.folder }); })}><Icon name="folder" />Open folder</button></div>}
      <button className="primary big" disabled={wait || !chosen.length || opt.stale.length > 0} onClick={run}>{working === "Exporting" ? "Exporting" : "Export"}</button>
      <p className="muted small">Goes into a new folder in <span className="path">{opt.folder}</span></p></div>
    {methods && <Popup title="Methods text" width={940} onClose={() => setMethods(null)} footer={<><span className="muted" style={{ flex: 1 }}>{copied}</span>
      <button onClick={() => navigator.clipboard.writeText(methods).then(() => setCopied("Copied"), () => setCopied("Your browser blocked the clipboard"))}>Copy</button></>}><Markdown text={methods} /></Popup>}
  </>;
}
