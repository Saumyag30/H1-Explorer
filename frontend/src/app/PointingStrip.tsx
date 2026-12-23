import { useEffect, useRef } from "react";
import { obsTitle, utcTime } from "../components/names";
import { useApp } from "../store/app";

/** The observations of this session in time order; one click flies the sky there and selects the file in every step. */
export function PointingStrip({ width }: { width: number }) {
  const { view, pointing, selectedId, select } = useApp();
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => { ref.current?.querySelector(".on")?.scrollIntoView?.({ block: "nearest", inline: "center" }); }, [selectedId, width]);
  const files = (view?.session.files ?? []).filter((f) => f.role !== "excluded").sort((a, b) => a.header.start_time.localeCompare(b.header.start_time));
  if (!files.length) return null;
  return (
    <div className="strip" ref={ref} role="group" aria-label="Observations in time order">
      {files.map((f) => (
        <button key={f.id} className={`glass chip ${f.role}${f.id === selectedId ? " on" : ""}`} aria-pressed={f.id === selectedId} onClick={() => select(f.id)}>
          <i /><b>{obsTitle(f, pointing.find((p) => p.file_id === f.id))}</b><small className="mono">{utcTime(f.header.start_time)}</small>
        </button>))}
    </div>
  );
}
