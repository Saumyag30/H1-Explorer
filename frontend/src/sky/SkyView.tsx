import { lazy, Suspense, useMemo, useState } from "react";
import type { PointingResult } from "../api/types";
import { beamsFrom } from "./beams";
import { FlatMap } from "./FlatMap";

const DomeView = lazy(() => import("./DomeView").then((m) => ({ default: m.DomeView })));

type Mode = "dome" | "flat";

export function SkyView({ results, selectedId, onSelect }: { results: PointingResult[]; selectedId: string | null; onSelect: (id: string | null) => void }) {
  const [mode, setMode] = useState<Mode>("dome");
  const beams = useMemo(() => beamsFrom(results), [results]);
  const tab = (m: Mode, label: string) => <button className={mode === m ? "primary" : undefined} onClick={() => setMode(m)}>{label}</button>;
  return (
    <div>
      <div className="row" style={{ marginBottom: 8 }}>
        {tab("dome", "Galactic sky")}{tab("flat", "Flat map")}
        <button disabled title="Planned: equatorial view">Equatorial</button>
        <button disabled title="Planned: local horizon view with the Sun and Moon">Local horizon</button>
      </div>
      <div className="muted" style={{ fontSize: 12, marginBottom: 6 }}>
        Circles are the half-power beam (HPBW/2 radius). The Milky Way image layer is not bundled yet; only the Galactic grid, plane and named directions are drawn.
      </div>
      {mode === "dome"
        ? <Suspense fallback={<div className="muted">Loading sky...</div>}><DomeView beams={beams} selectedId={selectedId} onSelect={onSelect} /></Suspense>
        : <FlatMap beams={beams} selectedId={selectedId} onSelect={onSelect} />}
    </div>
  );
}
