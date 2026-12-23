import { Html, Line } from "@react-three/drei";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { COLOURS, REGIONS, pickBeam, type Beam } from "./beams";
import { galToThree, lbToGalVec, threeToGal, vecToLb } from "./projection";
import { layerUrl, lbToUV, type SkyLayer } from "./textures";

const pt = (l: number, b: number, r = 1): [number, number, number] => {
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
  return <>{lines.map((p, i) => <Line key={i} points={p} color={COLOURS.grid} lineWidth={1} />)}</>;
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

function Beams({ beams, selectedId }: { beams: Beam[]; selectedId: string | null }) {
  return (
    <>
      {beams.map((b) => {
        const sel = b.id === selectedId;
        const colour = sel ? COLOURS.selected : b.role === "cold" ? COLOURS.cold : COLOURS.sky;
        const ring = [...b.ringL.map((l, i) => pt(l, b.ringB[i], 0.998))];
        if (ring.length) ring.push(ring[0]);
        return (
          <group key={b.id}>
            {b.ringL.length > 0 && <Fan beam={b} colour={colour} opacity={sel ? 0.35 : 0.2} />}
            {ring.length > 0 && <Line points={ring} color={colour} lineWidth={sel ? 3 : 1.5} />}
            {b.trackL && <Line points={b.trackL.map((l, i) => pt(l, b.trackB![i], 0.997))} color={colour} lineWidth={1} dashed dashSize={0.01} gapSize={0.01} />}
            {sel && (   // one label only: the table lists the rest, and overlapping labels are unreadable
              <Html position={pt(b.l, b.b, 0.998)} center style={{ pointerEvents: "none", color: colour, fontSize: 12, whiteSpace: "nowrap", textShadow: "0 0 3px #000", transform: "translateY(-22px)" }}>
                <div>{b.label}</div>
              </Html>)}
          </group>
        );
      })}
    </>
  );
}

/** Inside of the sky sphere carrying one texture. Vertices are built from (l, b) with the same pt() as the grid, so the image
 *  cannot be rotated or mirrored relative to the overlays; u follows textures.lbToUV. */
function SkySphere({ layer, opacity }: { layer: SkyLayer; opacity: number }) {
  const tex = useMemo(() => {
    const t = new THREE.TextureLoader().load(layerUrl(layer.file));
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
  return <mesh geometry={geom} renderOrder={-2}><meshBasicMaterial map={tex} transparent opacity={opacity} color="#d8d8d8" side={THREE.DoubleSide} depthWrite={false} /></mesh>;
}

interface Cam { l: number; b: number; fov: number }

/** Camera, drag-to-look, wheel-to-zoom and click-to-select, all on the canvas element. */
function Controls({ cam, setCam, beams, onSelect }: { cam: Cam; setCam: (f: (c: Cam) => Cam) => void; beams: Beam[]; onSelect: (id: string | null) => void }) {
  const { gl, camera, size } = useThree();
  const camRef = useRef(cam); camRef.current = cam;
  const beamsRef = useRef(beams); beamsRef.current = beams;
  useFrame(() => {
    const c = camera as THREE.PerspectiveCamera;
    c.fov = cam.fov; c.updateProjectionMatrix();
    const t = galToThree(lbToGalVec(cam.l, cam.b));
    c.up.set(0, 1, 0); c.lookAt(t[0], t[1], t[2]);
  });
  useEffect(() => {
    const el = gl.domElement;
    let down: { x: number; y: number } | null = null, moved = 0;
    const onDown = (e: PointerEvent) => { down = { x: e.clientX, y: e.clientY }; moved = 0; el.setPointerCapture(e.pointerId); };
    const onMove = (e: PointerEvent) => {
      if (!down) return;
      const dx = e.clientX - down.x, dy = e.clientY - down.y;
      moved += Math.hypot(dx, dy); down = { x: e.clientX, y: e.clientY };
      const k = camRef.current.fov / size.height;
      // Dragging the sky right moves the view centre left, i.e. toward larger l (l grows leftwards).
      setCam((c) => ({ ...c, l: (((c.l + dx * k) % 360) + 360) % 360, b: Math.max(-89, Math.min(89, c.b + dy * k)) }));
    };
    const onUp = (e: PointerEvent) => {
      if (down && moved < 4) {
        const r = el.getBoundingClientRect();
        const ndc = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
        const ray = new THREE.Raycaster(); ray.setFromCamera(ndc, camera);
        const d = ray.ray.direction;
        const { l, b } = vecToLb(threeToGal([d.x, d.y, d.z]));
        onSelect(pickBeam(beamsRef.current, l, b));
      }
      down = null;
    };
    const onWheel = (e: WheelEvent) => { e.preventDefault(); setCam((c) => ({ ...c, fov: Math.max(15, Math.min(110, c.fov * Math.exp(e.deltaY * 0.001))) })); };
    el.addEventListener("pointerdown", onDown); el.addEventListener("pointermove", onMove); el.addEventListener("pointerup", onUp);
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => { el.removeEventListener("pointerdown", onDown); el.removeEventListener("pointermove", onMove); el.removeEventListener("pointerup", onUp); el.removeEventListener("wheel", onWheel); };
  }, [gl, camera, size.height, setCam, onSelect]);
  return null;
}

export function DomeView({ beams, selectedId, onSelect, height = 460, layers = [] }: { beams: Beam[]; selectedId: string | null; onSelect: (id: string | null) => void; height?: number; layers?: { layer: SkyLayer; opacity: number }[] }) {
  const [cam, setCam] = useState<Cam>({ l: 110, b: 0, fov: 90 });
  const centreOn = (id: string | null) => { const b = beams.find((x) => x.id === id); if (b) setCam((c) => ({ ...c, l: b.l, b: b.b })); };
  return (
    <div style={{ position: "relative", height, background: "#05070c", borderRadius: 8, overflow: "hidden" }}>
      <Canvas camera={{ position: [0, 0, 0], near: 0.01, far: 10 }} gl={{ antialias: true }}>
        <Controls cam={cam} setCam={setCam} beams={beams} onSelect={onSelect} />
        {layers.map((x) => <SkySphere key={x.layer.id} layer={x.layer} opacity={x.opacity} />)}
        <Grid />
        <Line points={range(0, 360, 360).map((l) => pt(l, 0))} color={COLOURS.plane} lineWidth={2} />
        {REGIONS.map((r) => (
          <Html key={r.name} position={pt(r.l, r.b)} center style={{ pointerEvents: "none", color: COLOURS.plane, fontSize: 11, whiteSpace: "nowrap" }}><div>+ {r.name}</div></Html>
        ))}
        <Beams beams={beams} selectedId={selectedId} />
      </Canvas>
      <div className="row" style={{ position: "absolute", left: 8, top: 8 }}>
        <button disabled={!selectedId} onClick={() => centreOn(selectedId)}>Centre on pointing</button>
        <span className="muted" style={{ fontSize: 12 }}>drag to look · wheel to zoom · l increases to the left · field of view {cam.fov.toFixed(0)} deg · centre l {cam.l.toFixed(0)}, b {cam.b.toFixed(0)}</span>
      </div>
    </div>
  );
}
