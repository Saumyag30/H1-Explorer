// Pure sky geometry used for drawing only. All astronomy (alt/az -> l, b, LSR, ...) is computed
// by the Python core; the front end converts (l, b) to vectors and screen positions.
// Convention: l increases to the LEFT when looking at the sky from inside (astronomical convention).

const D2R = Math.PI / 180;
const R2D = 180 / Math.PI;

export type Vec3 = [number, number, number];

/** Galactic (l, b) in degrees -> Galactic unit vector (x to l=0, y to l=90, z to the north Galactic pole). */
export function lbToGalVec(l: number, b: number): Vec3 {
  const cb = Math.cos(b * D2R);
  return [cb * Math.cos(l * D2R), cb * Math.sin(l * D2R), Math.sin(b * D2R)];
}

/** Galactic vector -> three.js world vector, so the camera looks at the Galactic centre along -Z with
 *  Galactic north up and l increasing to the left: three = (-y, z, -x). A proper rotation (det = +1). */
export function galToThree([x, y, z]: Vec3): Vec3 {
  return [-y, z, -x];
}

export function threeToGal([X, Y, Z]: Vec3): Vec3 {
  return [-Z, -X, Y];
}

export function vecToLb([x, y, z]: Vec3): { l: number; b: number } {
  const l = ((Math.atan2(y, x) * R2D) % 360 + 360) % 360;
  const b = Math.asin(Math.max(-1, Math.min(1, z / Math.hypot(x, y, z)))) * R2D;
  return { l, b };
}

/** Hammer-Aitoff, l = 0 at the centre and l increasing to the left. Returns x in [-2sqrt2, 2sqrt2], y in [-sqrt2, sqrt2]. */
export function hammerAitoff(l: number, b: number): { x: number; y: number } {
  const lam = -(((l + 180) % 360 + 360) % 360 - 180) * D2R; // -180..180, sign flipped so l grows leftwards
  const phi = b * D2R;
  const d = Math.sqrt(1 + Math.cos(phi) * Math.cos(lam / 2));
  return { x: (2 * Math.SQRT2 * Math.cos(phi) * Math.sin(lam / 2)) / d, y: (Math.SQRT2 * Math.sin(phi)) / d };
}

/** Inverse of hammerAitoff; null outside the ellipse. */
export function inverseHammerAitoff(x: number, y: number): { l: number; b: number } | null {
  const t = 1 - (x / 4) ** 2 - (y / 2) ** 2;
  if ((x * x) / 8 + (y * y) / 2 > 1) return null;
  const z = Math.sqrt(t);
  const lam = 2 * Math.atan2(z * x, 2 * (2 * z * z - 1));
  const b = Math.asin(z * y) * R2D;
  const l = ((-lam * R2D) % 360 + 360) % 360;
  return { l, b };
}

/** Split a closed (l, b) ring into polylines wherever the flat map wraps (jump across the l = 180 edge). */
export function splitAtWrap(ls: number[], bs: number[], close = true): { x: number; y: number }[][] {
  const pts = ls.map((l, i) => hammerAitoff(l, bs[i]));
  if (close && pts.length) pts.push(pts[0]);
  const out: { x: number; y: number }[][] = [];
  let cur: { x: number; y: number }[] = [];
  pts.forEach((p, i) => {
    if (i > 0 && Math.hypot(p.x - pts[i - 1].x, p.y - pts[i - 1].y) > 1.0) {
      out.push(cur);
      cur = [];
    }
    cur.push(p);
  });
  if (cur.length) out.push(cur);
  return out;
}

/** Great-circle separation between two (l, b) positions, degrees. */
export function angularSepDeg(l1: number, b1: number, l2: number, b2: number): number {
  const a = lbToGalVec(l1, b1), c = lbToGalVec(l2, b2);
  const dot = a[0] * c[0] + a[1] * c[1] + a[2] * c[2];
  const cross = Math.hypot(a[1] * c[2] - a[2] * c[1], a[2] * c[0] - a[0] * c[2], a[0] * c[1] - a[1] * c[0]);
  return Math.atan2(cross, dot) * R2D;
}
