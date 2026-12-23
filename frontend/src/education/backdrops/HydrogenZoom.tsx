import { Canvas, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useState } from "react";
import * as THREE from "three";
import { SkySphere, pt } from "../../sky/DomeView";
import { loadManifest, type SkyLayer } from "../../sky/textures";
import type { SceneProps } from "../parts";
import { during, gauss, ramp, rng, track } from "../timeline";

const PUFFS = 1500, SPARKS = 5200, COUNT = PUFFS + SPARKS;
const vertex = `
  attribute vec3 aPos; attribute float aSize, aKind, aHue;
  uniform float uFly, uAspect, uPx, uAlpha; varying vec3 vC; varying float vA, vK;
  void main() {
    float z = aPos.z + uFly, near = smoothstep(0.15, 1.6, z);
    gl_Position = vec4(aPos.x * 1.5 / uAspect, aPos.y * 1.5, 0.0, z);
    if (z < 0.1) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    gl_PointSize = min(aSize * uPx / max(z, 0.1), 420.0 * uPx);
    vC = mix(vec3(0.42, 0.16, 0.50), vec3(1.0, 0.56, 0.24), aHue); vK = aKind;
    if (aKind > 0.5) vC = mix(vec3(1.0, 0.86, 0.66), vec3(0.6, 0.9, 1.0), aHue);
    vA = uAlpha * near * (aKind > 0.5 ? 0.85 : 0.034);
  }`;
const fragment = `varying vec3 vC; varying float vA, vK; void main() { float d = length(gl_PointCoord - 0.5) * 2.0; float a = exp(-(vK > 0.5 ? 5.0 : 3.0) * d * d) * vA * (1.0 - smoothstep(0.75, 1.0, d)); gl_FragColor = vec4(vC * a, a); }`;

function CloudField({ t, quality }: { t: number; quality: number }) {
  const { size, gl, invalidate } = useThree();
  const geo = useMemo(() => {
    const r = rng(3), g = new THREE.BufferGeometry(), pos = new Float32Array(COUNT * 3), s = new Float32Array(COUNT), k = new Float32Array(COUNT), h = new Float32Array(COUNT);
    const clumps = Array.from({ length: 34 }, () => ({ x: gauss(r) * 2.6, y: gauss(r) * 1.3, z: 3 + r() * 11, w: 0.35 + r() * 0.9 }));
    for (let n = 0; n < COUNT; n++) {
      const i = (n * 7919) % COUNT, c = clumps[Math.floor(r() * clumps.length)], puff = i < PUFFS;      // interleaved, so a shorter draw range thins both kinds
      pos.set([c.x + gauss(r) * c.w, c.y + gauss(r) * c.w * 0.7, c.z + gauss(r) * c.w], n * 3); s[n] = puff ? 520 + r() * 900 : 8 + r() * 12; k[n] = puff ? 0 : 1; h[n] = r();
    }
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(COUNT * 3), 3)); g.setAttribute("aPos", new THREE.BufferAttribute(pos, 3));
    for (const [n, a] of Object.entries({ aSize: s, aKind: k, aHue: h })) g.setAttribute(n, new THREE.BufferAttribute(a, 1));
    return g;
  }, []);
  const mat = useMemo(() => new THREE.ShaderMaterial({ vertexShader: vertex, fragmentShader: fragment, transparent: true, depthTest: false, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor,
    uniforms: { uFly: { value: 0 }, uAspect: { value: 1 }, uPx: { value: 1 }, uAlpha: { value: 0 } } }), []);
  useEffect(() => () => { geo.dispose(); mat.dispose(); }, [geo, mat]);
  const alpha = during(t, 11.5, 21, 2.2) + 0.14 * ramp(t, 19, 21);
  useEffect(() => {
    const u = mat.uniforms;
    u.uFly.value = -(t - 11.5) * 0.62 + 1.5; u.uAspect.value = size.width / size.height; u.uPx.value = (size.height / 900) * gl.getPixelRatio(); u.uAlpha.value = Math.min(1, alpha);
    geo.setDrawRange(0, Math.floor(COUNT * quality)); invalidate();
  }, [t, alpha, quality, size, gl, geo, mat, invalidate]);
  return alpha > 0 ? <points geometry={geo} material={mat} frustumCulled={false} /> : null;
}

/** The two sky images of the app, zoomed towards the plane near l = 80 (Cygnus). */
function Sky({ t }: { t: number }) {
  const { camera, invalidate } = useThree();
  const [layers, setLayers] = useState<SkyLayer[]>([]);
  useEffect(() => { void loadManifest().then((m) => setLayers(m?.layers ?? [])); }, []);
  useEffect(() => {
    const cam = camera as THREE.PerspectiveCamera;
    cam.fov = track(t, [[0, 78], [9, 58], [13.5, 7]]);
    cam.position.set(0, 0, 0); cam.up.set(...pt(0, 90)); cam.lookAt(...pt(track(t, [[0, 25], [11, 80]]), track(t, [[0, 0], [11, 1]])));
    cam.updateProjectionMatrix(); invalidate();
  }, [t, camera, invalidate, layers]);
  const hi = ramp(t, 4.5, 7), all = 1 - ramp(t, 11.3, 13.4);
  return <>{all > 0 && layers.map((l) => <SkySphere key={l.id} layer={l} opacity={all * (l.id === "hi" ? hi : 1 - hi)} />)}</>;
}

export default function HydrogenZoom({ t, quality }: SceneProps & { quality: number }) {
  return <div className="full3d"><Canvas frameloop="demand" dpr={[1, 1.5]} camera={{ fov: 78, near: 0.01, far: 5 }} gl={{ alpha: true, antialias: false }}><Sky t={t} /><CloudField t={t} quality={quality} /></Canvas></div>;
}
