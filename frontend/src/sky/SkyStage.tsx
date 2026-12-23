import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { useApp } from "../store/app";
import { useSky } from "../store/sky";
import { beamsFrom } from "./beams";
import { FlatMap } from "./FlatMap";
import { layerWeights, loadImageData, loadManifest, type SkyManifest } from "./textures";

const DomeView = lazy(() => import("./DomeView").then((m) => ({ default: m.DomeView })));

/** The sky behind every step: fills the page, carries the beams of the open session and stays mounted between steps. */
export function SkyStage({ drift }: { drift: boolean }) {
  const { pointing, selectedId, select } = useApp();
  const { mode, mix, image, insets } = useSky();
  const [manifest, setManifest] = useState<SkyManifest | null | undefined>(undefined);
  const [pixels, setPixels] = useState<Record<string, ImageData>>({});
  const [win, setWin] = useState({ w: window.innerWidth, h: window.innerHeight });
  const beams = useMemo(() => beamsFrom(pointing), [pointing]);
  useEffect(() => { void loadManifest().then(setManifest); }, []);
  useEffect(() => {
    const f = () => setWin({ w: window.innerWidth, h: window.innerHeight });
    window.addEventListener("resize", f); return () => window.removeEventListener("resize", f);
  }, []);
  const layers = useMemo(() => manifest?.layers ?? [], [manifest]);
  const weights = useMemo(() => (image ? layerWeights(layers, mix) : []), [layers, mix, image]);
  useEffect(() => {          // pixel data is only needed by the flat map
    if (mode !== "flat") return;
    for (const w of weights) if (!pixels[w.layer.id]) void loadImageData(w.layer).then((d) => setPixels((p) => ({ ...p, [w.layer.id]: d })));
  }, [mode, weights]);
  const flat = useMemo(() => weights.filter((w) => pixels[w.layer.id]).map((w) => ({ data: pixels[w.layer.id], opacity: w.opacity })), [weights, pixels]);
  const free = { w: win.w - insets.left - insets.right - 32, h: win.h - insets.top - insets.bottom - 32 };
  const width = Math.max(320, Math.min(free.w, free.h * 2));
  return (
    <div className="stage">
      {mode === "dome"
        ? <Suspense fallback={null}><DomeView beams={beams} selectedId={selectedId} onSelect={select} layers={weights} allLayers={layers} drift={drift} /></Suspense>
        : <div className="flat" style={{ left: insets.left + 16 + (free.w - width) / 2, top: insets.top + 16 + (free.h - width / 2) / 2, width }}>
            <FlatMap beams={beams} selectedId={selectedId} onSelect={select} images={flat} width={width} /></div>}
      {manifest === null && <p className="nosky">The sky images are missing, so only the Galactic grid is drawn. In the project folder run <code>git restore frontend/public/sky</code>, then build again.</p>}
      {weights.length > 0 && <p className="credit">{weights.map((w) => w.layer.credit).join(" | ")}</p>}
    </div>
  );
}
