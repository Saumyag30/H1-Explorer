/** Physics behind the lesson's animations. Sources are the keys of references.ts and docs/references.bib. */
export const C_KMS = 299792.458;
export const F0_HZ = 1420.405751768e6;
const H_EV_S = 4.135667696e-15;        // Planck constant in eV s (exact in the 2019 SI)
export const YEAR_S = 3.15576e7;

export const LAMBDA_CM = (C_KMS * 1e5) / F0_HZ;
export const GAP_EV = H_EV_S * F0_HZ;
export const LYA_EV = 10.2;
export const A10 = 2.85e-15;           // s^-1, spontaneous F = 1 to F = 0 (ferriere2001, furlanetto2019)
export const WAIT_YR = 1 / A10 / YEAR_S;

export const N_COLD = 30;              // cm^-3, inside the 20-50 of the cold atomic gas (ferriere2001, table I)
export const K10_100K = 1.19e-10;      // cm^3 s^-1, H-H spin de-excitation at 100 K (zygelman2006, table 1)
export const COLLISION_YR = 1 / (N_COLD * K10_100K) / YEAR_S;
/** Chance that one undisturbed atom in the upper level has emitted within the given time. */
export const emittedBy = (years: number) => 1 - Math.exp(-A10 * YEAR_S * years);
/** Spontaneous photons per second from 1 cm^2 of column; 3 atoms in 4 sit in the upper level (g1/g0 = 3, spin temperature far above 0.068 K). */
export const photonsPerSecond = (nH: number) => 0.75 * A10 * nH;
export const N_H_PER_K_KMS = 1.823e18; // cm^-2 per K km/s, optically thin (hi4pi2016)

/** Radio convention, as in the rest of the app. */
export const freqOf = (v: number) => F0_HZ * (1 - v / C_KMS);
export const velocityOf = (f: number) => (C_KMS * (F0_HZ - f)) / F0_HZ;

export const EARTH_SPIN_KMS = (2 * Math.PI * 6378.137) / (23.9345 * 3600);   // at the equator (nasa_earth)
export const EARTH_ORBIT_KMS = 29.78;                                        // nasa_earth
export const SUN_LSR_KMS = 20;                                               // the app's LSRK definition

export type CurveKind = "flat" | "solid" | "kepler";
/** Circular speed at radius r for the three toy curves; all of them pass through V0 at R0. */
export const theta = (kind: CurveKind, r: number, r0: number, v0: number) => (kind === "flat" ? v0 : kind === "solid" ? (v0 * r) / r0 : v0 * Math.sqrt(r0 / r));
const RAD = Math.PI / 180;
export const radiusAt = (l: number, d: number, r0: number) => Math.sqrt(r0 * r0 + d * d - 2 * r0 * d * Math.cos(l * RAD));
/** Line-of-sight velocity (LSR) of gas on a circular orbit at distance d along longitude l; positive is receding. */
export const vLos = (kind: CurveKind, l: number, d: number, r0: number, v0: number) => { const r = Math.max(radiusAt(l, d, r0), 1e-3); return (theta(kind, r, r0, v0) * r0 / r - v0) * Math.sin(l * RAD); };
export const wrapL = (l: number) => ((l % 360) + 360) % 360;
export const quadrant = (l: number) => Math.min(4, Math.floor(wrapL(l) / 90) + 1);
export const hasTangent = (l: number) => { const c = Math.cos(l * RAD); return c > 1e-9 && Math.abs(Math.sin(l * RAD)) > 1e-9; };
/** Terminal velocity: V_t = Theta(R) - V0 sin l in quadrant I and its mirror image in IV, with R = R0 |sin l|. */
export const terminal = (kind: CurveKind, l: number, r0: number, v0: number) => { const s = Math.sin(l * RAD), r = r0 * Math.abs(s); return { r, v: Math.sign(s) * (theta(kind, r, r0, v0) - v0 * Math.abs(s)) }; };

export const DISC_EDGE_KPC = 15;
/** Line profile of a uniform, optically thin toy disc along one line of sight, normalised to its own peak. */
export function toySpectrum(kind: CurveKind, l: number, r0: number, v0: number, vs: number[], sigma = 7): number[] {
  const out = vs.map(() => 0), dd = 0.1;
  for (let d = dd / 2; radiusAt(l, d, r0) < DISC_EDGE_KPC || d < r0; d += dd) {
    if (radiusAt(l, d, r0) < 0.4) continue;
    const v = vLos(kind, l, d, r0, v0);
    for (let i = 0; i < vs.length; i++) { const z = (vs[i] - v) / sigma; if (z * z < 30) out[i] += Math.exp(-0.5 * z * z); }
  }
  const top = Math.max(...out, 1e-9);
  return out.map((x) => x / top);
}

const G = 4.30091e-6;                  // kpc (km/s)^2 / Msun
const U = 2.32e7;                      // Msun, mass unit of pouliasis2017
/** Circular speed from stars alone: bulge, thin and thick disc of pouliasis2017 model I (table 1), the visible mass used by eilers2019. */
export function visibleCurve(r: number): number {
  const disc = (m: number, a: number, b: number) => (G * m * U * r * r) / (r * r + (a + b) ** 2) ** 1.5;
  return Math.sqrt((G * 460 * U * r * r) / (r * r + 0.3 ** 2) ** 1.5 + disc(1700, 5.3, 0.25) + disc(1700, 2.6, 0.8));
}
export const eilers = (r: number) => 229 - 1.7 * (r - 8.122);     // eilers2019 eq. 7, measured from 5 to 25 kpc
export const EILERS_RANGE = [5, 25] as const;
