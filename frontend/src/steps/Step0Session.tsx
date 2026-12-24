import { useEffect, useState } from "react";
import { get } from "../api/client";
import type { FsList } from "../api/types";
import { FolderPicker } from "../components/FolderPicker";
import { Icon } from "../components/Icon";
import { useApp } from "../store/app";

interface ProfileInfo { key: string; name: string }
interface ConstantInfo { key: string; r0_kpc: number; v0_kms: number; source: string }
interface Recent { path: string; name: string; data_dir: string; n_files: number; modified: number }

export function Step0Session() {
  const { newSession, openSession, tryDemo, busy, view, setStep } = useApp();
  const [listing, setListing] = useState<FsList | null>(null);
  const [picking, setPicking] = useState(false);
  const [profiles, setProfiles] = useState<ProfileInfo[]>([]);
  const [consts, setConsts] = useState<ConstantInfo[]>([]);
  const [demo, setDemo] = useState<{ folder: string; files: number; size_bytes: number } | null>(null);
  const [recent, setRecent] = useState<Recent[]>([]);
  const [profile, setProfile] = useState("horn_rsp1b_patiala");
  const [constants, setConstants] = useState("clemens85");
  const [prefix, setPrefix] = useState("");
  const [name, setName] = useState("");
  const [workspace, setWorkspace] = useState("");
  const [sessionPath, setSessionPath] = useState("");

  useEffect(() => {
    get<ProfileInfo[]>("/profiles").then(setProfiles).catch(() => undefined);
    get<{ constants: ConstantInfo[]; data_dir: string | null }>("/health").then((h) => {
      setConsts(h.constants);
      if (h.data_dir) void get<FsList>(`/fs/list?path=${encodeURIComponent(h.data_dir)}`).then((l) => l.files.length && setListing(l));     // started with --data
    }).catch(() => undefined);
    get<{ folder: string; files: number; size_bytes: number }>("/demo").then(setDemo).catch(() => undefined);
    get<Recent[]>("/session/recent").then(setRecent).catch(() => undefined);
  }, []);
  const note = consts.find((c) => c.key === constants);
  const count = (p: string) => listing!.files.filter((f) => f.name.split("_")[0] === p).length;
  const prefixes = Array.from(new Set((listing?.files ?? []).map((f) => f.name.split("_")[0]))).sort();
  const dir = listing?.path ?? "";

  return (
    <>
      <div className="hero">
        <h1>H1 Explorer</h1>
        <p>Point a horn at the Milky Way, and follow its hydrogen from raw recording to rotation curve.</p>
      </div>
      <section className="glass start">
        {!listing ? <>
          <button className="primary big" onClick={() => setPicking(true)}><Icon name="folder" />Choose data folder</button>
          {view && <button className="big" onClick={() => setStep("files")}>Continue with {view.session.settings.session?.name}</button>}
          {recent.length > 0 && <div className="recent"><h3>Recent sessions</h3>
            <ul>{recent.slice(0, 4).map((r) => <li key={r.path}><button disabled={!!busy} onClick={() => openSession(r.path)}><b>{r.name}</b>
              <small>{r.n_files} recordings, {new Date(r.modified * 1000).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })}</small></button></li>)}</ul></div>}
          {demo && <div className="demo"><button className="big" disabled={!!busy} onClick={() => void tryDemo()}>Try demo data</button>
            <p className="help">No recordings yet? This makes {demo.files} artificial ones with known answers, {Math.round(demo.size_bytes / 1e6)} MB, in <span className="path">{demo.folder}</span></p></div>}
          <details><summary>Open a session file</summary>
            <form className="pathbar" onSubmit={(e) => { e.preventDefault(); void openSession(sessionPath.trim().replace(/^"|"$/g, "")); }}>
              <input value={sessionPath} onChange={(e) => setSessionPath(e.target.value)} aria-label="session.json path" placeholder="Path to session.json" />
              <button disabled={!sessionPath || !!busy}>Open</button></form></details>
        </> : <>
          <div className="chosen"><Icon name="folder" /><div><b>{listing.files.length} recordings</b><small className="path">{dir}</small></div><button onClick={() => setPicking(true)}>Change</button></div>
          {prefixes.length > 1 && <div className="field"><label htmlFor="pfx">Which observing run</label>
            <select id="pfx" value={prefix} onChange={(e) => setPrefix(e.target.value)} aria-label="Session prefix">
              <option value="">All recordings</option>{prefixes.map((p) => <option key={p} value={p}>{p} ({count(p)})</option>)}</select>
            <div className="help">Taken from the start of each file name. Other files are left out of the session.</div></div>}
          <div className="field"><label htmlFor="kst">Galactic constants</label>
            <select id="kst" value={constants} onChange={(e) => setConstants(e.target.value)}>{consts.map((c) => <option key={c.key} value={c.key}>{c.key}</option>)}</select>
            <div className="help">{note && `R0 ${note.r0_kpc} kpc, V0 ${note.v0_kms} km/s (${note.source}). `}Compare your points only with a curve that uses the same constants.</div></div>
          <details><summary>Instrument, name and save location</summary>
            <div className="field"><label htmlFor="prf">Instrument</label><select id="prf" value={profile} onChange={(e) => setProfile(e.target.value)}>{profiles.map((p) => <option key={p.key} value={p.key}>{p.name}</option>)}</select></div>
            <div className="field"><label htmlFor="snm">Session name</label><input id="snm" value={name} onChange={(e) => setName(e.target.value)} placeholder="Run and date" /></div>
            <div className="field"><label htmlFor="wsp">Save in</label><input id="wsp" value={workspace} onChange={(e) => setWorkspace(e.target.value)} aria-label="Workspace folder" placeholder="Documents\H1Explorer\sessions" />
              <div className="help">Holds the session file, cache and exports. Your recordings are only read, never changed.</div></div></details>
          <button className="primary big" disabled={!!busy} onClick={() => newSession({ data_dir: dir, profile, constants, prefix: prefix || null, name: name || null, workspace_dir: workspace || null })}>Create session</button>
        </>}
      </section>
      {picking && <FolderPicker start={dir} onClose={() => setPicking(false)} onPick={(l) => { setListing(l); setPrefix(""); setPicking(false); }} />}
    </>
  );
}
