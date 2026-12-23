/** Deterministic timeline of the lesson (spec 09 section 6): every scene is a pure function of t in seconds. */
export type Ease = "linear" | "inout" | "out" | "step";
export type Keyframe = [t: number, value: number, ease?: Ease];
export interface Caption { t: number; text: string }

export const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const mix = (a: number, b: number, k: number) => a + (b - a) * k;
const EASE: Record<Ease, (x: number) => number> = {
  linear: (x) => x,
  inout: (x) => x * x * (3 - 2 * x),
  out: (x) => 1 - (1 - x) ** 3,
  step: (x) => (x < 1 ? 0 : 1),
};

/** Value of a track at time t. The easing named on a keyframe shapes the way towards it; outside the track the end values hold. */
export function track(t: number, keys: Keyframe[]): number {
  if (t <= keys[0][0]) return keys[0][1];
  for (let i = 1; i < keys.length; i++) {
    const [t1, v1, ease = "inout"] = keys[i], [t0, v0] = keys[i - 1];
    if (t < t1) return mix(v0, v1, EASE[ease]((t - t0) / (t1 - t0)));
  }
  return keys[keys.length - 1][1];
}

/** 0 to 1 while t goes from a to b, eased. */
export const ramp = (t: number, a: number, b: number) => track(t, [[a, 0], [b, 1]]);
/** Visible between a and b with a short fade at both ends. A window that starts at 0 or ends at the chapter's end does not fade there. */
export const during = (t: number, a: number, b: number, fade = 0.6) => (a <= 0 ? 1 : ramp(t, a, a + fade)) * (b === Infinity ? 1 : 1 - ramp(t, b - fade, b));

export const captionIndex = (caps: Caption[], t: number) => Math.max(0, caps.reduce((k, c, i) => (t >= c.t ? i : k), 0));

/** Still frames for reduced motion: late in each caption, when what it describes is on screen. */
export const stillFrames = (caps: Caption[], duration: number) => caps.map((c, i) => { const end = caps[i + 1]?.t ?? duration; return c.t + 0.8 * (end - c.t); });

export const clock = (t: number) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;

/** Seeded random numbers (mulberry32), so a frame looks the same every time it is drawn. */
export function rng(seed: number): () => number {
  let a = seed >>> 0;
  return () => { a = (a + 0x6d2b79f5) >>> 0; let x = Math.imul(a ^ (a >>> 15), 1 | a); x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x; return ((x ^ (x >>> 14)) >>> 0) / 4294967296; };
}
export function gauss(r: () => number): number { return Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r()); }
