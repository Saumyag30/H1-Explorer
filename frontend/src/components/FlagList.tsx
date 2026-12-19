import type { Flag } from "../api/types";
import { useApp } from "../store/app";

const ORDER = { error: 0, warning: 1, info: 2 } as const;

export function FlagList({ flags, empty = "No flags." }: { flags: Flag[]; empty?: string }) {
  const select = useApp((s) => s.select);
  if (!flags.length) return <div className="muted">{empty}</div>;
  const sorted = [...flags].sort((a, b) => ORDER[a.level] - ORDER[b.level]);
  return (
    <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
      {sorted.map((f, i) => (
        <li key={i} style={{ marginBottom: 8 }}>
          <span className={`pill ${f.level}`} title={f.code}>{f.level}</span>{" "}
          <span className="mono" style={{ fontSize: 12 }}>{f.code}</span>
          <div>
            {f.message}{" "}
            {f.target && <button style={{ padding: "0 6px", fontSize: 12 }} onClick={() => select(f.target)}>show file</button>}
          </div>
        </li>
      ))}
    </ul>
  );
}
