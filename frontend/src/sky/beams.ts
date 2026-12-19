import type { PointingResult } from "../api/types";
import { angularSepDeg } from "./projection";

export interface Beam {
  id: string; label: string; role: string; l: number; b: number; radius: number;
  ringL: number[]; ringB: number[]; trackL?: number[]; trackB?: number[];
}

export function beamsFrom(results: PointingResult[]): Beam[] {
  return results.map((r) => ({
    id: r.file_id, role: r.role, l: r.summary.l_deg, b: r.summary.b_deg, radius: r.footprint.radius_deg,
    label: `${r.role === "cold" ? "cold " : ""}l ${r.summary.l_deg.toFixed(1)}, b ${r.summary.b_deg.toFixed(1)}`,
    ringL: r.footprint.l_deg, ringB: r.footprint.b_deg, trackL: r.track?.l_deg, trackB: r.track?.b_deg,
  }));
}

/** The beam whose half-power circle contains (l, b); the one the position is most central in if several. */
export function pickBeam(beams: Beam[], l: number, b: number): string | null {
  let best: { id: string; f: number } | null = null;
  for (const bm of beams) {
    const f = angularSepDeg(l, b, bm.l, bm.b) / bm.radius;
    if (f <= 1 && (!best || f < best.f)) best = { id: bm.id, f };
  }
  return best?.id ?? null;
}

export const COLOURS = { sky: "#6ee7ff", cold: "#3b82f6", selected: "#fbbf24", grid: "#26304a", plane: "#a78bfa", text: "#e6ebf5" };

/** Named directions, from the spec: Galactic centre (l 0), Cygnus X (l about 80), Cas A (l 111.7, b -2.1), anticentre (l 180). */
export const REGIONS = [
  { name: "Galactic centre", l: 0, b: 0 }, { name: "Cygnus X", l: 80, b: 0 },
  { name: "Cas A", l: 111.7, b: -2.1 }, { name: "Anticentre", l: 180, b: 0 },
];
