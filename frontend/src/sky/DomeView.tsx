import { Html, Line } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { COLOURS, REGIONS, pickBeam, type Beam } from "./beams";
import { lb } from "../components/names";
import { useSky } from "../store/sky";
import { nearestTurn, viewShift, wrap360 } from "./camera";
import { angularSepDeg, galToThree, lbToGalVec, threeToGal, vecToLb } from "./projection";
import { layerUrl, lbToUV, type SkyLayer } from "./textures";

export const pt = (l: number, b: number, r = 1): [number, number, number] => {
  const v = galToThree(lbToGalVec(l, b));
  return [v[0] * r, v[1] * r, v[2] * r];
};
const range = (a: number, b: number, n: number) => Array.from({ length: n + 1 }, (_, i) => a + ((b - a) * i) / n);

function Grid() {
  const lines = useMemo(() => {
    const out: [number, number, number][][] = [];
    for (let l = 0; l < 360; l += 30) out.push(range(-90, 90, 90).map((b) => pt(l, b)));
    for (let b = -75; b <= 75; b += 15) out.push(range(0, 360, 180).map((l) => pt(l, b)));
    return out;
  }, []);
  return <>{lines.map((p, i) => <Line key={i} points={p} color="#cfe0ff" lineWidth={1} transparent opacity={0.13} />)}</>;
}

function Fan({ beam, colour, opacity }: { beam: Beam; colour: string; opacity: number }) {
  const geom = useMemo(() => {
    const g = new THREE.BufferGeometry();
    const c = pt(beam.l, beam.b, 0.998);
    const ring = beam.ringL.map((l, i) => pt(l, beam.ringB[i], 0.998));
    const pos = [...c, ...ring.flat()];
    const idx: number[] = [];
    for (let i = 0; i < ring.length; i++) idx.push(0, 1 + i, 1 + ((i + 1) % ring.length));
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    g.setIndex(idx);
    return g;
  }, [beam]);
  return <mesh geometry={geom}><meshBasicMaterial color={colour} transparent opacity={opacity} side={THREE.DoubleSide} depthWrite={false} /></mesh>;
}

function Beams({ beams, selectedId, onSelect }: { beams: Beam[]; selectedId: string | null; onSelect: (id: string) => void }) {
  return (
    <>
      {beams.map((b) => {
        const sel = b.id === selectedId;
        const colour = sel ? COLOURS.selected : b.role === "cold" ? COLOURS.cold : COLOURS.sky;
        const ring = [...b.ringL.map((l, i) => pt(l, b.ringB[i], 0.998))];
        if (ring.length) ring.push(ring[0]);
        return (
          <group key={b.id}>
            {ring.length > 0 && <Fan beam={b} colour={colour} opacity={sel ? 0.2 : 0.07} />}
            {ring.length > 0 && sel && <Line points={ring} color="#02040a" lineWidth={6} transparent opacity={0.5} depthTest={false} renderOrder={2} />}
            {ring.length > 0 && <Line points={ring} color={colour} lineWidth={sel ? 2.8 : 1.4} transparent opacity={sel ? 1 : 0.8} depthTest={false} renderOrder={sel ? 3 : 1} />}
            {b.trackL && <Line points={b.trackL.map((l, i) => pt(l, b.trackB![i], 0.997))} color={colour} lineWidth={1} dashed dashSize={0.01} gapSize={0.01} />}
            <Html key={String(sel)} position={pt(b.l, b.b, 0.99)} zIndexRange={sel ? [29, 20] : [19, 11]}>
              <button className={`beam ${b.role}${sel ? " on" : ""}`} aria-label={`Select ${b.label}`} aria-pressed={sel} onClick={() => onSelect(b.id)}><i /><span>{b.label}</span></button>
            </Html>
          </group>
        );
      })}
    </>
  );
}

/** Inside of the sky sphere carrying one texture. Vertices are built from (l, b) with the same pt() as the grid, so the image
 *  cannot be rotated or mirrored relative to the overlays; u follows textures.lbToUV. */
export function SkySphere({ layer, opacity }: { layer: SkyLayer; opacity: number }) {
  const invalidate = useThree((s) => s.invalidate);
  const tex = useMemo(() => {
    const t = new THREE.TextureLoader().load(layerUrl(layer.file), () => invalidate());
    t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
    return t;
  }, [layer.file]);
  useEffect(() => () => tex.dispose(), [tex]);
  const geom = useMemo(() => {
    const NL = 128, NB = 64, pos: number[] = [], uv: number[] = [], idx: number[] = [];
    for (let j = 0; j <= NB; j++) for (let i = 0; i <= NL; i++) {
      const l = -180 + (360 * i) / NL, b = -90 + (180 * j) / NB;
      pos.push(...pt(l, b, 1)); const t = lbToUV(l, b); uv.push(i === NL ? 0 : i === 0 ? 1 : t.u, t.v);
    }
    for (let j = 0; j < NB; j++) for (let i = 0; i < NL; i++) { const a = j * (NL + 1) + i, c = a + NL + 1; idx.push(a, c, a + 1, a + 1, c, c + 1); }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx);
    return g;
  }, []);
  return <mesh geometry={geom} renderOrder={-2} visible={opacity > 0}><meshBasicMaterial map={tex} transparent opacity={opacity} blending={THREE.AdditiveBlending} color="#ffffff" side={THREE.DoubleSide} depthWrite={false} /></mesh>;
}

const reduced = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

/** Camera: flies to the goal in the sky store, drag to look, wheel to zoom, click to select. Renders only while something moves. */
function Controls({ beams, onSelect, drift }: { beams: Beam[]; onSelect: (id: string | null) => void; drift: boolean }) {
  const { gl, camera, size, invalidate } = useThree();
  const goalSeq = useSky((s) => s.goal), insets = useSky((s) => s.insets);
  const start = useRef({ ...useSky.getState().readout });
  const cur = useRef({ ...start.current, x: 0, y: 0, first: true });
  const goal = useRef({ ...start.current });
  const drifting = useRef(drift); const sent = useRef(0);
  const beamsRef = useRef(beams); beamsRef.current = beams;
  const selectRef = useRef(onSelect); selectRef.current = onSelect;
  useEffect(() => { drifting.current = drift && !reduced(); invalidate(); }, [drift, invalidate]);
  useEffect(() => {
    if (goalSeq.seq === 0) return;
    goal.current = { l: nearestTurn(cur.current.l, goalSeq.l), b: goalSeq.b, fov: goalSeq.fov };
    invalidate();
  }, [goalSeq, invalidate]);
  useEffect(() => { invalidate(); }, [insets, size, beams, invalidate]);

  useFrame((_, rawDt) => {
    const dt = Math.min(rawDt, 0.05), c = cur.current, g = goal.current, cam = camera as THREE.PerspectiveCamera;
    if (drifting.current) g.l += dt * 0.7;
    const s = viewShift(insets);
    const k = c.first || reduced() ? 1 : 1 - Math.exp(-dt * 3.2);
    c.first = false;
    c.l += (g.l - c.l) * k; c.b += (g.b - c.b) * k; c.fov += (g.fov - c.fov) * k; c.x += (s.x - c.x) * k; c.y += (s.y - c.y) * k;
    const moving = Math.abs(g.l - c.l) + Math.abs(g.b - c.b) + Math.abs(g.fov - c.fov) > 0.01 || Math.abs(s.x - c.x) + Math.abs(s.y - c.y) > 0.5;
    cam.fov = c.fov;
    cam.setViewOffset(size.width, size.height, c.x, c.y, size.width, size.height);   // also updates the projection
    const t = galToThree(lbToGalVec(c.l, c.b));
    cam.up.set(0, 1, 0); cam.lookAt(t[0], t[1], t[2]); cam.updateMatrixWorld();
    const now = performance.now();
    if (now - sent.current > 120 || !moving) { sent.current = now; useSky.getState().set({ readout: { l: wrap360(c.l), b: c.b, fov: c.fov } }); }
    if (moving || drifting.current) invalidate();
  }, -1);

  useEffect(() => {
    const el = gl.domElement;
    let down: { x: number; y: number } | null = null, moved = 0;
    const snap = () => { const c = cur.current; goal.current = { l: c.l, b: c.b, fov: goal.current.fov }; drifting.current = false; };
    const onDown = (e: PointerEvent) => { down = { x: e.clientX, y: e.clientY }; moved = 0; snap(); el.setPointerCapture(e.pointerId); };
    const onMove = (e: PointerEvent) => {
      if (!down) return;
      const dx = e.clientX - down.x, dy = e.clientY - down.y, c = cur.current, g = goal.current;
      moved += Math.hypot(dx, dy); down = { x: e.clientX, y: e.clientY };
      const k = c.fov / size.height;
      // Dragging the sky right moves the view centre left, i.e. toward larger l (l grows leftwards).
      c.l += (dx * k) / Math.max(0.2, Math.cos((c.b * Math.PI) / 180)); c.b = Math.max(-89, Math.min(89, c.b + dy * k));
      g.l = c.l; g.b = c.b; invalidate();
    };
    const onUp = (e: PointerEvent) => {
      if (down && moved < 4) {
        const r = el.getBoundingClientRect();
        const ndc = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
        const ray = new THREE.Raycaster(); ray.setFromCamera(ndc, camera);
        const d = ray.ray.direction;
        const { l, b } = vecToLb(threeToGal([d.x, d.y, d.z]));
        const hit = pickBeam(beamsRef.current, l, b);
        useSky.getState().set({ landmark: null });
        if (hit) selectRef.current(hit);
      }
      down = null;
    };
    const onWheel = (e: WheelEvent) => { e.preventDefault(); goal.current.fov = Math.max(12, Math.min(110, goal.current.fov * Math.exp(e.deltaY * 0.001))); invalidate(); };
    el.addEventListener("pointerdown", onDown); el.addEventListener("pointermove", onMove); el.addEventListener("pointerup", onUp);
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => { el.removeEventListener("pointerdown", onDown); el.removeEventListener("pointermove", onMove); el.removeEventListener("pointerup", onUp); el.removeEventListener("wheel", onWheel); };
  }, [gl, camera, size.height, invalidate]);
  return null;
}

function Landmarks({ beams }: { beams: Beam[] }) {
  const { landmark, set, flyTo } = useSky();
  const near = (l: number, b: number) => beams.filter((x) => x.role === "sky").map((x) => ({ x, d: angularSepDeg(l, b, x.l, x.b) })).sort((p, q) => p.d - q.d)[0];
  return <>{REGIONS.map((r) => {
    const open = landmark === r.name, n = open ? near(r.l, r.b) : undefined;
    return (
      <Html key={r.name + open} position={pt(r.l, r.b, 0.99)} zIndexRange={open ? [40, 30] : [10, 0]}>
        <div className="landmark">
          <button aria-expanded={open} onClick={() => { set({ landmark: open ? null : r.name }); if (!open) flyTo(r.l, r.b); }}><i />{r.name}</button>
          {open && <div className="glass note"><b>{r.name}</b><span className="mono">{lb(r.l, r.b)}</span><p>{r.about}</p>
            {n && <p>Your nearest beam centre, {lb(n.x.l, n.x.b)}, is {n.d.toFixed(1)}° away{n.d <= n.x.radius ? ", so this lies inside the half-power beam" : ""}.</p>}
            {r.ref && <small>{r.ref}</small>}</div>}
        </div>
      </Html>);
  })}</>;
}

const LON = Array.from({ length: 12 }, (_, i) => i * 30);

export function DomeView({ beams, selectedId, onSelect, layers, allLayers, drift }: {
  beams: Beam[]; selectedId: string | null; onSelect: (id: string | null) => void; layers: { layer: SkyLayer; opacity: number }[]; allLayers: SkyLayer[]; drift: boolean;
}) {
  const { grid, labels, landmark } = useSky();
  const weight = (id: string) => layers.find((x) => x.layer.id === id)?.opacity ?? 0;
  return (
    <Canvas frameloop="demand" dpr={[1, 2]} camera={{ position: [0, 0, 0], near: 0.01, far: 10 }} gl={{ antialias: true }}>
      <Controls beams={beams} onSelect={onSelect} drift={drift && !landmark} />
      {allLayers.map((x) => <SkySphere key={x.id} layer={x} opacity={weight(x.id)} />)}
      {grid && <><Grid />
        <Line points={range(0, 360, 360).map((l) => pt(l, 0))} color={COLOURS.plane} lineWidth={1.2} transparent opacity={0.55} />
        {LON.map((l) => <Html key={l} position={pt(l, -1.2, 0.99)} zIndexRange={[4, 0]} style={{ pointerEvents: "none" }}><span className="lon">{l}°</span></Html>)}</>}
      {labels && <Landmarks beams={beams} />}
      <Beams beams={beams} selectedId={selectedId} onSelect={onSelect} />
    </Canvas>
  );
}
