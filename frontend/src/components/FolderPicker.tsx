import { useCallback, useEffect, useState } from "react";
import { ApiFailure, get } from "../api/client";
import type { FsList } from "../api/types";
import { Icon } from "./Icon";
import { Popup } from "./Popup";

interface Place { name: string; path: string; kind: "home" | "folder" | "drive" }
const size = (n: number) => (n >= 1e9 ? `${(n / 1e9).toFixed(2)} GB` : n >= 1e6 ? `${(n / 1e6).toFixed(0)} MB` : `${Math.ceil(n / 1e3)} kB`);

/** Folder picker. The browser cannot hand a web page a folder's real path, so the local server lists folders instead. */
export function FolderPicker({ start, onPick, onClose }: { start: string; onPick: (l: FsList) => void; onClose: () => void }) {
  const [places, setPlaces] = useState<Place[]>([]);
  const [list, setList] = useState<FsList | null>(null);
  const [typed, setTyped] = useState(start);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const go = useCallback(async (path: string) => {
    setLoading(true); setError(null);
    try {
      const l = await get<FsList>(`/fs/list?path=${encodeURIComponent(path)}`);
      setList(l); setTyped(l.path);
    } catch (e) {
      setError(e instanceof ApiFailure ? e.body.message : "The local server did not answer. Check that the h1explorer window is still open.");
    } finally { setLoading(false); }
  }, []);
  useEffect(() => {
    void get<Place[]>("/fs/places").then((p) => { setPlaces(p); return go(start || p[0]?.path || ""); }).catch(() => go(start));
  }, []);

  const n = list?.files.length ?? 0;
  return (
    <Popup title="Choose your data folder" onClose={onClose} width={860} footer={<>
      <span className="muted" style={{ flex: 1 }}>{n ? `${n} recording${n > 1 ? "s" : ""} in this folder` : "No .sdriq recordings in this folder yet"}</span>
      <button onClick={onClose}>Cancel</button>
      <button className="primary" disabled={!list?.path || !n} onClick={() => list && onPick(list)}>Use this folder</button></>}>
      <form className="pathbar" onSubmit={(e) => { e.preventDefault(); void go(typed); }}>
        <button type="button" className="icon" aria-label="Up one folder" disabled={!list || list.parent === null} onClick={() => go(list!.parent!)}><Icon name="up" /></button>
        <input value={typed} onChange={(e) => setTyped(e.target.value)} aria-label="Folder path" placeholder="Paste a folder path and press Enter" spellCheck={false} />
        <button type="submit">Go</button>
      </form>
      {error && <p className="problem" role="alert">{error}</p>}
      <div className="browser">
        <ul className="places">{places.map((p) => <li key={p.path}><button className={list?.path === p.path ? "on" : undefined} onClick={() => go(p.path)}><Icon name={p.kind} size={18} />{p.name}</button></li>)}</ul>
        <ul className="entries" aria-busy={loading}>
          {list?.dirs.map((d) => <li key={d.path}><button onClick={() => go(d.path)}><Icon name="folder" size={18} /><span>{d.name}</span></button></li>)}
          {list?.files.map((f) => <li key={f.path} className="rec"><Icon name="process" size={18} /><span>{f.name}</span><small>{size(f.size)}</small></li>)}
          {list && !list.dirs.length && !n && <li className="muted" style={{ padding: 12 }}>This folder has no subfolders and no recordings.</li>}
        </ul>
      </div>
    </Popup>
  );
}
