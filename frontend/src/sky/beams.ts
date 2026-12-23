import type { PointingResult } from "../api/types";
import { lb } from "../components/names";
import { angularSepDeg } from "./projection";

export interface Beam {
  id: string; label: string; role: string; l: number; b: number; radius: number;
  ringL: number[]; ringB: number[]; trackL?: number[]; trackB?: number[];
}

export function beamsFrom(results: PointingResult[]): Beam[] {
  return results.map((r) => ({
    id: r.file_id, role: r.role, l: r.summary.l_deg, b: r.summary.b_deg, radius: r.footprint.radius_deg,
    label: `${r.role === "cold" ? "Cold sky, " : ""}${lb(r.summary.l_deg, r.summary.b_deg)}`,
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

export const COLOURS = { sky: "#f4f7ff", cold: "#6aa5ff", selected: "#7fe9ff", grid: "#3a4560", plane: "#ffe2b8", text: "#eef2fa" };

export interface Region { name: string; l: number; b: number; about: string; ref?: string }

/** Landmarks. Positions: Galactic coordinates from the ICRS positions in SIMBAD/NED, converted with astropy; Cygnus X is an extended
 *  region and is marked at l = 80, b = 0 (spec 11). Every distance carries its reference. */
export const REGIONS: Region[] = [
  { name: "Galactic centre", l: 0, b: 0, about: "The Milky Way turns around this direction. On this line of sight circular rotation is entirely sideways, so it gives no radial velocity." },
  { name: "Cygnus X", l: 80, b: 0, about: "A large star-forming complex about 1.4 kpc away. Near l = 80° the line of sight runs almost along the direction in which the Sun orbits.", ref: "Distance: Rygl et al. 2012, A&A 539, A79" },
  { name: "Cas A", l: 111.7, b: -2.1, about: "The remnant of a supernova, about 3.4 kpc away, and one of the brightest radio sources in the sky.", ref: "Distance: Reed et al. 1995, ApJ 440, 706" },
  { name: "Andromeda (M31)", l: 121.2, b: -21.6, about: "The nearest large spiral galaxy, about 765 kpc away, far outside the Milky Way.", ref: "Distance: Riess, Fliri & Valls-Gabaud 2012, ApJ 745, 156" },
  { name: "Anticentre", l: 180, b: 0, about: "The direction directly away from the Galactic centre. Circular rotation gives no radial velocity here either." },
  { name: "Large Magellanic Cloud", l: 280.5, b: -32.9, about: "A satellite galaxy of the Milky Way, about 50 kpc away. Switch to the H I map to see its hydrogen.", ref: "Distance: Pietrzyński et al. 2019, Nature 567, 200" },
  { name: "Small Magellanic Cloud", l: 302.8, b: -44.3, about: "A gas-rich satellite galaxy, about 62 kpc away.", ref: "Distance: Graczyk et al. 2020, ApJ 904, 13" },
];
