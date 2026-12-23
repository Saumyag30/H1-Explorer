import type { Flag } from "../api/types";
import { useApp } from "../store/app";

const ORDER = { error: 0, warning: 1, info: 2 } as const;

export function FlagList({ flags, empty = "No flags.", onShow }: { flags: Flag[]; empty?: string; onShow?: () => void }) {
  const select = useApp((s) => s.select);
  if (!flags.length) return <div className="muted">{empty}</div>;
  const sorted = [...flags].sort((a, b) => ORDER[a.level] - ORDER[b.level]);
  return (
    <ul className="flags">
      {sorted.map((f, i) => (
        <li key={i}>
          <span className={`pill ${f.level}`} title={f.code}>{f.level}</span>{" "}
          <span className="mono" style={{ fontSize: 12 }}>{f.code}</span>
          <div>
            {f.message}{" "}
            {f.target && <button className="link" onClick={() => { select(f.target); onShow?.(); }}>Show this recording</button>}
          </div>
        </li>
      ))}
    </ul>
  );
}
