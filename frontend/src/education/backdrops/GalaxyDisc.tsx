import { Canvas, useThree } from "@react-three/fiber";
import { useEffect, useMemo } from "react";
import * as THREE from "three";
import { DISC, phaseTime, sunAngle, tiltAt } from "../disc";
import type { SceneProps } from "../parts";
import { gauss, rng } from "../timeline";

const COUNT = 26000;
const vertex = `
  attribute float aR, aTh, aZ, aSize, aHue;
  uniform float uPhase, uSun, uTilt, uR0, uMode, uPx, uHalf, uDist;
  varying vec3 vC; varying float vA;
  void main() {
    float w = uMode < 0.5 ? uR0 / aR : uMode < 1.5 ? 1.0 : pow(uR0 / aR, 1.5);          // Omega / Omega0 for flat, solid body, Keplerian
    float a = aTh + (w - 1.0) * uPhase;                                                  // angle in the frame that turns with the Sun
    float arm = cos(2.0 * (a + log(aR / 3.0) / tan(0.23))) * 0.5 + 0.5;                  // schematic trailing arms, fixed in that frame
    float inArm = smoothstep(0.45, 1.0, arm) * smoothstep(2.2, 4.0, aR);
    float b = a + uSun;
    vec2 p = vec2(-sin(b), -cos(b)) * aR;
    float y = p.y * cos(uTilt) + aZ * sin(uTilt), depth = p.y * sin(uTilt) - aZ * cos(uTilt);
    float s = uDist / (uDist + depth);
    gl_Position = vec4(p.x * s / uHalf, y * s / uHalf, 0.0, 1.0);
    gl_PointSize = aSize * uPx * s * (1.0 + 0.9 * inArm);
    vec3 core = vec3(1.0, 0.80, 0.55), old = vec3(0.62, 0.66, 0.86), young = vec3(0.62, 0.84, 1.0), hii = vec3(1.0, 0.42, 0.55);
    vec3 disc = mix(old, aHue > 0.955 ? hii : young, inArm);
    vC = mix(core, disc, smoothstep(1.0, 4.5, aR));
    vA = mix(0.26, 0.62, max(inArm, 1.0 - smoothstep(0.5, 4.0, aR)));
  }`;
const fragment = `varying vec3 vC; varying float vA; void main() { float d = length(gl_PointCoord - 0.5) * 2.0; float a = exp(-3.5 * d * d) * vA * (1.0 - smoothstep(0.8, 1.0, d)); gl_FragColor = vec4(vC * a, a); }`;

function Disc({ t, n, p, quality }: SceneProps & { quality: number }) {
  const { invalidate, size, gl } = useThree();
  const geo = useMemo(() => {
    const r = rng(11), g = new THREE.BufferGeometry(), f = () => new Float32Array(COUNT), R = f(), Th = f(), Z = f(), S = f(), H = f();
    for (let i = 0; i < COUNT; i++) {
      const bulge = r() < 0.2;
      do { R[i] = bulge ? Math.abs(gauss(r)) * 1.3 + 0.15 : -4.2 * Math.log(r() * r()); } while (R[i] > 15 || R[i] < 0.15);
      Th[i] = r() * 2 * Math.PI; Z[i] = gauss(r) * (bulge ? 0.7 : 0.14); S[i] = 2 + 5 * r() ** 5; H[i] = r();
    }
    for (const [k, a] of Object.entries({ aR: R, aTh: Th, aZ: Z, aSize: S, aHue: H })) g.setAttribute(k, new THREE.BufferAttribute(a, 1));
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(COUNT * 3), 3));
    return g;
  }, []);
  const mat = useMemo(() => new THREE.ShaderMaterial({
    vertexShader: vertex, fragmentShader: fragment, transparent: true, depthTest: false, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor,
    uniforms: { uPhase: { value: 0 }, uSun: { value: 0 }, uTilt: { value: 0 }, uR0: { value: 8 }, uMode: { value: 0 }, uPx: { value: 1 }, uHalf: { value: DISC.kpc }, uDist: { value: DISC.dist } },
  }), []);
  useEffect(() => () => { geo.dispose(); mat.dispose(); }, [geo, mat]);
  useEffect(() => {
    const u = mat.uniforms;
    u.uPhase.value = phaseTime(t); u.uSun.value = sunAngle(t); u.uTilt.value = tiltAt(t); u.uR0.value = n.galaxy.r0;
    u.uMode.value = p.curve === "solid" ? 1 : p.curve === "kepler" ? 2 : 0; u.uPx.value = (size.height / 620) * gl.getPixelRatio();
    geo.setDrawRange(0, Math.floor(COUNT * quality));
    invalidate();
  }, [t, n.galaxy.r0, p.curve, quality, size, gl, geo, mat, invalidate]);
  return <points geometry={geo} material={mat} frustumCulled={false} />;
}

export default function GalaxyDisc(s: SceneProps & { quality: number }) {
  return <div className="disc3d"><Canvas frameloop="demand" dpr={[1, 1.75]} gl={{ alpha: true, antialias: false }}><Disc {...s} /></Canvas></div>;
}
