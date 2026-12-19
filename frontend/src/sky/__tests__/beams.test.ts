import { describe, expect, it } from "vitest";
import { pickBeam, type Beam } from "../beams";
import { angularSepDeg } from "../projection";

const mk = (id: string, l: number, b: number): Beam => ({ id, label: id, role: "sky", l, b, radius: 10, ringL: [], ringB: [] });

describe("beams", () => {
  it("angular separation", () => {
    expect(angularSepDeg(0, 0, 90, 0)).toBeCloseTo(90, 9);
    expect(angularSepDeg(10, 0, 10, 20)).toBeCloseTo(20, 9);
    expect(angularSepDeg(359, 0, 1, 0)).toBeCloseTo(2, 9);
    expect(angularSepDeg(0, 89, 180, 89)).toBeCloseTo(2, 9);
  });
  it("picks the beam containing the point, preferring the most central", () => {
    const beams = [mk("a", 100, 0), mk("b", 108, 0)];
    expect(pickBeam(beams, 99, 0)).toBe("a");
    expect(pickBeam(beams, 107, 0)).toBe("b");
    expect(pickBeam(beams, 104.5, 0)).not.toBeNull();
    expect(pickBeam(beams, 150, 0)).toBeNull();
    expect(pickBeam(beams, 100, 10.5)).toBeNull();    // just outside the 10 deg radius
  });
});
