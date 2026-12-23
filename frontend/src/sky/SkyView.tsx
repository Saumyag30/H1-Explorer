import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import type { PointingResult } from "../api/types";
import { beamsFrom } from "./beams";
import { FlatMap } from "./FlatMap";
import { loadImageData, loadManifest, type SkyLayer, type SkyManifest } from "./textures";

const DomeView = lazy(() => import("./DomeView").then((m) => ({ default: m.DomeView })));

type Mode = "dome" | "flat";

/** Weights of the background layers: with both layers the slider crossfades (0 = optical only, 1 = H I only). */
export function layerWeights(layers: SkyLayer[], mix: number): { layer: SkyLayer; opacity: number }[] {
  const hi = layers.find((l) => l.id === "hi"), opt = layers.find((l) => l.id === "optical");
  if (hi && opt) return [{ layer: opt, opacity: 1 - mix }, { layer: hi, opacity: mix }].filter((x) => x.opacity > 0);
  return layers.map((layer) => ({ layer, opacity: 1 }));
}

export function SkyView({ results, selectedId, onSelect }: { results: PointingResult[]; selectedId: string | null; onSelect: (id: string | null) => void }) {
  const [mode, setMode] = useState<Mode>("dome");
  const [manifest, setManifest] = useState<SkyManifest | null>(null);
  const [show, setShow] = useState(true);
  const [mix, setMix] = useState(0.5);
  const [pixels, setPixels] = useState<Record<string, ImageData>>({});
  const beams = useMemo(() => beamsFrom(results), [results]);
  useEffect(() => { void loadManifest().then(setManifest); }, []);
  const layers = manifest?.layers ?? [];
  const weights = useMemo(() => (show ? layerWeights(layers, mix) : []), [layers, mix, show]);
  useEffect(() => {          // pixel data is only needed by the flat map
    if (mode !== "flat") return;
    for (const w of weights) if (!pixels[w.layer.id]) void loadImageData(w.layer).then((d) => setPixels((p) => ({ ...p, [w.layer.id]: d })));
  }, [mode, weights]);
  const flatImages = useMemo(() => weights.filter((w) => pixels[w.layer.id]).map((w) => ({ data: pixels[w.layer.id], opacity: w.opacity })), [weights, pixels]);
  const tab = (m: Mode, label: string) => <button className={mode === m ? "primary" : undefined} onClick={() => setMode(m)}>{label}</button>;
  const both = layers.length === 2;
  return (
    <div>
      <div className="row" style={{ marginBottom: 8 }}>
        {tab("dome", "Galactic sky")}{tab("flat", "Flat map")}
        <button disabled title="Planned: equatorial view">Equatorial</button>
        <button disabled title="Planned: local horizon view with the Sun and Moon">Local horizon</button>
        {layers.length > 0 && <label><input type="checkbox" checked={show} onChange={(e) => setShow(e.target.checked)} /> background image</label>}
        {both && show && <label>optical <input type="range" min={0} max={1} step={0.05} value={mix} onChange={(e) => setMix(Number(e.target.value))} aria-label="crossfade" /> H I</label>}
      </div>
      <div className="muted" style={{ fontSize: 12, marginBottom: 6 }}>
        Circles are the half-power beam (HPBW/2 radius).{" "}
        {layers.length === 0
          ? <>No Milky Way image is installed, so only the Galactic grid, plane and named directions are drawn. To add the H I map and the optical Milky Way, see <span className="mono">tools/build_sky_textures.py</span>.</>
          : <>Background: {layers.map((l) => l.label).join(" and ")}.</>}
      </div>
      <div style={{ position: "relative" }}>
        {mode === "dome"
          ? <Suspense fallback={<div className="muted">Loading sky...</div>}><DomeView beams={beams} selectedId={selectedId} onSelect={onSelect} layers={weights} /></Suspense>
          : <FlatMap beams={beams} selectedId={selectedId} onSelect={onSelect} images={flatImages} />}
        {weights.length > 0 && <div className="muted" style={{ position: "absolute", right: 8, bottom: 6, fontSize: 11, textAlign: "right", textShadow: "0 0 3px #000" }}>{weights.map((w) => w.layer.credit).join(" · ")}</div>}
      </div>
    </div>
  );
}
