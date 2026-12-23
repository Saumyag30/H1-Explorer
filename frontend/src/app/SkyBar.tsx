import { Icon } from "../components/Icon";
import { lb } from "../components/names";
import { useApp } from "../store/app";
import { HOME_VIEW, useSky } from "../store/sky";

/** Floating sky controls: which sky (visible light or 21 cm), grid, labels, projection, and where the view is centred. */
export function SkyBar() {
  const { mix, grid, labels, mode, image, readout, set, flyTo } = useSky();
  const { pointing, selectedId } = useApp();
  const sel = pointing.find((p) => p.file_id === selectedId);
  const toggle = (on: boolean, icon: string, label: string, f: () => void) => <button className={`icon${on ? " on" : ""}`} aria-pressed={on} title={label} aria-label={label} onClick={f}><Icon name={icon} /></button>;
  return (
    <div className="skybar glass">
      <div className="blend">
        <button className={mix === 0 ? "on" : undefined} onClick={() => set({ mix: 0, image: true })}>Visible light</button>
        <input type="range" min={0} max={1} step={0.02} value={mix} disabled={!image} onChange={(e) => set({ mix: Number(e.target.value) })} aria-label="crossfade" style={{ ["--p" as string]: `${mix * 100}%` }} />
        <button className={mix === 1 ? "on" : undefined} onClick={() => set({ mix: 1, image: true })}>Hydrogen, 21 cm</button>
      </div>
      <div className="tools">
        {toggle(grid, "grid", "Galactic grid", () => set({ grid: !grid }))}
        {toggle(labels, "tag", "Landmarks", () => set({ labels: !labels, landmark: null }))}
        {toggle(mode === "flat", "map", "Whole sky as a flat map", () => set({ mode: mode === "flat" ? "dome" : "flat" }))}
        <button className="icon" title="Fly to the selected pointing" aria-label="Fly to the selected pointing" disabled={!sel || mode === "flat"} onClick={() => sel && flyTo(sel.summary.l_deg, sel.summary.b_deg, 55)}><Icon name="target" /></button>
        <button className="icon" title="Fly to the Galactic centre" aria-label="Fly to the Galactic centre" disabled={mode === "flat"} onClick={() => flyTo(HOME_VIEW.l, HOME_VIEW.b, HOME_VIEW.fov)}><Icon name="rotation" /></button>
      </div>
      {mode === "dome" && <span className="readout mono" title="Centre of the view, and its height in degrees">{lb(readout.l, readout.b, 0)}, field {readout.fov.toFixed(0)}°</span>}
    </div>
  );
}
