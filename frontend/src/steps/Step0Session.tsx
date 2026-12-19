import { useEffect, useState } from "react";
import { get } from "../api/client";
import type { FsList } from "../api/types";
import { StepHeader } from "../components/StepHeader";
import { useApp } from "../store/app";

interface ProfileInfo { key: string; name: string }
interface ConstantInfo { key: string; r0_kpc: number; v0_kms: number; source: string }

export function Step0Session() {
  const { newSession, openSession, busy, error, view } = useApp();
  const [dir, setDir] = useState("");
  const [listing, setListing] = useState<FsList | null>(null);
  const [profiles, setProfiles] = useState<ProfileInfo[]>([]);
  const [consts, setConsts] = useState<ConstantInfo[]>([]);
  const [profile, setProfile] = useState("horn_rsp1b_patiala");
  const [constants, setConstants] = useState("clemens85");
  const [prefix, setPrefix] = useState("");
  const [name, setName] = useState("");
  const [workspace, setWorkspace] = useState("");
  const [sessionPath, setSessionPath] = useState("");

  useEffect(() => {
    get<ProfileInfo[]>("/profiles").then(setProfiles).catch(() => undefined);
    get<{ constants: ConstantInfo[] }>("/health").then((h) => setConsts(h.constants)).catch(() => undefined);
  }, []);
  const note = consts.find((c) => c.key === constants);
  const browse = (p: string) => get<FsList>(`/fs/list?path=${encodeURIComponent(p)}`).then((l) => { setListing(l); setDir(l.path); }).catch(() => undefined);
  const prefixes = Array.from(new Set((listing?.files ?? []).map((f) => f.name.split("_")[0]))).sort();

  return (
    <div>
      <StepHeader title="Session" purpose="Choose your data folder and instrument." />
      <div className="grid2">
        <div className="card">
          <h3>New session</h3>
          <div className="field"><label>Data folder</label>
            <div className="row"><input style={{ flex: 1 }} value={dir} onChange={(e) => setDir(e.target.value)} aria-label="Data folder" placeholder="D:\RadioAstronomy Observations\Observation3" />
              <button onClick={() => browse(dir)}>Browse</button></div>
            <div className="help">Files are only read, never written. {listing && `${listing.files.length} IQ files here.`}</div></div>
          {listing && (
            <div className="card" style={{ maxHeight: 180, overflow: "auto", marginBottom: 8 }}>
              {listing.parent && <div><button style={{ padding: "0 6px" }} onClick={() => browse(listing.parent!)}>..</button></div>}
              {listing.dirs.map((d) => <div key={d.path}><a href="#" onClick={(e) => { e.preventDefault(); browse(d.path); }}>{d.name}</a></div>)}
            </div>
          )}
          <div className="field"><label>Session prefix</label>
            <select value={prefix} onChange={(e) => setPrefix(e.target.value)} aria-label="Session prefix">
              <option value="">All files</option>{prefixes.map((p) => <option key={p}>{p}</option>)}</select>
            <div className="help">Files with another prefix are excluded from this session.</div></div>
          <div className="field"><label>Instrument profile</label>
            <select value={profile} onChange={(e) => setProfile(e.target.value)}>{profiles.map((p) => <option key={p.key} value={p.key}>{p.name}</option>)}</select></div>
          <div className="field"><label>Galactic constants</label>
            <select value={constants} onChange={(e) => setConstants(e.target.value)}>{consts.map((c) => <option key={c.key} value={c.key}>{c.key}</option>)}</select>
            <div className="help">{note && `R0 ${note.r0_kpc} kpc, V0 ${note.v0_kms} km/s (${note.source})`}. Compare points only with a curve that uses the same constants.</div></div>
          <div className="field"><label>Session name</label><input value={name} onChange={(e) => setName(e.target.value)} placeholder="default: prefix and date" /></div>
          <div className="field"><label>Workspace folder</label><input value={workspace} onChange={(e) => setWorkspace(e.target.value)} placeholder="default: Documents\H1Explorer\sessions\<name>" />
            <div className="help">Holds session.json, cache and exports.</div></div>
          <button className="primary" disabled={!dir || !!busy} onClick={() => newSession({ data_dir: dir, profile, constants, prefix: prefix || null, name: name || null, workspace_dir: workspace || null })}>Create session</button>
        </div>
        <div>
          <div className="card" style={{ marginBottom: 16 }}>
            <h3>Open session</h3>
            <div className="row"><input style={{ flex: 1 }} value={sessionPath} onChange={(e) => setSessionPath(e.target.value)} aria-label="session.json path" placeholder="...\H1Explorer\sessions\<name>\session.json" />
              <button disabled={!sessionPath || !!busy} onClick={() => openSession(sessionPath)}>Open</button></div>
          </div>
          {view && <div className="card"><h3>Current session</h3>
            <div className="mono" style={{ fontSize: 12 }}>{view.session.workspace_dir}</div>
            <div className="muted">{view.session.files.length} files · constants {view.session.settings.session?.constants}</div></div>}
          {error && <div className="card" style={{ borderColor: "var(--error)", marginTop: 16 }}><b>{error.message}</b>{error.detail && <pre className="err">{error.detail}</pre>}</div>}
        </div>
      </div>
    </div>
  );
}
