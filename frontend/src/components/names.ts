import type { FileEntry, PointingResult } from "../api/types";

export const fileName = (path: string) => path.split(/[\\/]/).pop() ?? path;
const minus = (s: string) => s.replace("-", "\u2212");
export const lb = (l: number, b: number, d = 1) => `l ${l.toFixed(d)}°, b ${minus(b.toFixed(d))}°`;

/** Short name of an observation: what it is and where it points. The file name is shown separately, in full. */
export function obsTitle(f: Pick<FileEntry, "role" | "alt_deg" | "az_deg">, p?: PointingResult): string {
  if (f.role === "hot") return "Hot load";
  if (f.role === "cold") return "Cold sky";
  if (p) return lb(p.summary.l_deg, p.summary.b_deg);
  if (f.alt_deg !== null && f.az_deg !== null) return `alt ${f.alt_deg}°, az ${f.az_deg}°`;
  return f.role === "excluded" ? "Excluded file" : "Unknown pointing";
}

export const utcTime = (iso: string) => iso.replace("T", " ").replace("Z", "").slice(11, 19);
export const obsSub = (f: FileEntry) => `${f.alt_deg !== null ? `alt ${f.alt_deg}° az ${f.az_deg}°, ` : ""}${utcTime(f.header.start_time)} UTC`;
