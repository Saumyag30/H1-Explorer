/** Geometry shared by the three.js disc and the labels drawn over it, so both always agree. Units: kpc on the disc, scene units (1000 x 620) on screen. */
import { clamp, ramp, track } from "./timeline";

export const DISC = { cx: 310, cy: 310, half: 310, kpc: 16.5, dist: 46 };
export const LOCK = 8;                                         // from here on the picture turns with the Sun
const PERIOD = 30;                                             // seconds of animation for one orbit of the Sun
export const tiltAt = (t: number) => 1.12 * (1 - ramp(t, 2.5, 7.5));
/** Angle of the Sun, 0 = bottom of the picture, growing clockwise (the way the disc turns seen from the north). */
export const sunAngle = (t: number) => { const u = clamp(1 - t / LOCK); return (-Math.PI / PERIOD) * LOCK * u * u; };
/** Angle by which gas at radius r is ahead of the Sun, in units where the Sun's angular speed is 1: Omega/Omega0 - 1. */
export const phaseTime = (t: number) => (2 * Math.PI * t) / PERIOD;
export const overlay = (t: number) => track(t, [[LOCK - 0.5, 0], [LOCK + 0.7, 1]]);

export function project(x: number, y: number, tilt: number): { x: number; y: number } {
  const s = DISC.dist / (DISC.dist + y * Math.sin(tilt)), k = DISC.half / DISC.kpc;
  return { x: DISC.cx + x * s * k, y: DISC.cy - y * Math.cos(tilt) * s * k };
}
