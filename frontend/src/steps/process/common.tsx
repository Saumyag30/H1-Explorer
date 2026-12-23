import { useEffect, useState } from "react";
import { ApiFailure, get } from "../../api/client";
import { obsTitle, utcTime } from "../../components/names";
import { useApp } from "../../store/app";
import { useProcess } from "../../store/process";

export const C_KMS = 299792.458;
export const F0_HZ = 1420.405751768e6;

export function useFetch<T>(path: string | null): { data: T | null; message: string | null } {
  const version = useProcess((s) => s.version);
  const [state, setState] = useState<{ data: T | null; message: string | null }>({ data: null, message: null });
  useEffect(() => {
    if (!path) { setState({ data: null, message: null }); return; }
    let live = true;
    get<T>(path).then((d) => live && setState({ data: d, message: null }))
      .catch((e) => live && setState({ data: null, message: e instanceof ApiFailure ? e.body.message : String(e) }));
    return () => { live = false; };
  }, [path, version]);
  return state;
}

export const dB = (a: (number | null)[]) => a.map((x) => (x && x > 0 ? 10 * Math.log10(x) : null));

export type XAxis = "mhz" | "khz" | "kms";
export function xValues(freqsHz: number[], center: number, axis: XAxis): number[] {
  if (axis === "mhz") return freqsHz.map((f) => f / 1e6);
  if (axis === "khz") return freqsHz.map((f) => (f - center) / 1e3);
  return freqsHz.map((f) => (C_KMS * (F0_HZ - f)) / F0_HZ);                   // topocentric radio velocity
}
export const xTitle = (a: XAxis) => (a === "mhz" ? "frequency (MHz)" : a === "khz" ? "offset from centre (kHz)" : "topocentric velocity (km/s)");

export function useSelectedFile(roles: string[]): { id: string | null; files: { id: string; name: string; role: string; time: string }[]; set: (id: string) => void } {
  const { view, selectedId, select, pointing } = useApp();
  const files = (view?.session.files ?? []).filter((f) => roles.includes(f.role)).map((f) => ({ id: f.id, name: obsTitle(f, pointing.find((p) => p.file_id === f.id)), time: utcTime(f.header.start_time), role: f.role }));
  const id = files.find((f) => f.id === selectedId)?.id ?? files[0]?.id ?? null;
  return { id, files, set: select };
}

export function FilePicker({ files, id, set }: { files: { id: string; name: string; role: string; time: string }[]; id: string | null; set: (id: string) => void }) {
  return (
    <select value={id ?? ""} onChange={(e) => set(e.target.value)} aria-label="file">
      {files.map((f) => <option key={f.id} value={f.id}>{f.name} ({f.time})</option>)}
    </select>
  );
}

export const NotRun = ({ message }: { message: string | null }) => <div className="empty"><b>Nothing here yet</b><p>Press Run everything, or run the stages one at a time.{message ? ` The server says: ${message}.` : ""}</p></div>;
