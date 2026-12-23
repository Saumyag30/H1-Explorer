import { describe, expect, it } from "vitest";
import { galToThree, hammerAitoff, inverseHammerAitoff, lbToGalVec, splitAtWrap, threeToGal, vecToLb } from "../projection";

describe("sky projection", () => {
  it("l,b -> vector -> l,b round trip", () => {
    for (const [l, b] of [[0, 0], [87.5, -0.8], [250, 45], [359.9, -89]]) {
      const r = vecToLb(lbToGalVec(l, b));
      expect(r.l).toBeCloseTo(l, 9);
      expect(r.b).toBeCloseTo(b, 9);
    }
  });
  it("three mapping is a rotation: Galactic centre is straight ahead (-Z), north is up, l grows to the left", () => {
    const gc = galToThree(lbToGalVec(0, 0));
    [0, 0, -1].forEach((c, i) => expect(gc[i]).toBeCloseTo(c, 12));
    const up = galToThree(lbToGalVec(0, 90));
    expect(up[1]).toBeCloseTo(1, 12);
    const l90 = galToThree(lbToGalVec(90, 0)); // a point at l = 90 must be to the LEFT (-X) of the centre
    expect(l90[0]).toBeCloseTo(-1, 12);
    const v: [number, number, number] = [0.3, -0.5, 0.81];
    const back = threeToGal(galToThree(v));
    v.forEach((c, i) => expect(back[i]).toBeCloseTo(c, 12));
  });
  it("Hammer-Aitoff: centre, poles, edge and handedness", () => {
    expect(hammerAitoff(0, 0).x).toBeCloseTo(0, 12);
    expect(hammerAitoff(0, 0).y).toBeCloseTo(0, 12);
    expect(hammerAitoff(0, 90).y).toBeCloseTo(Math.SQRT2, 12);
    expect(Math.abs(hammerAitoff(180, 0).x)).toBeCloseTo(2 * Math.SQRT2, 9); // l = 180 is the edge (wrap point)
    expect(hammerAitoff(179, 0).x).toBeLessThan(-2.8);                       // just below 180: left edge
    expect(hammerAitoff(181, 0).x).toBeGreaterThan(2.8);
    expect(hammerAitoff(90, 0).x).toBeLessThan(0);                  // l = 90 left of centre
    expect(hammerAitoff(270, 0).x).toBeGreaterThan(0);
  });
  it("Hammer-Aitoff inverse round trip", () => {
    for (const [l, b] of [[10, 5], [87.5, -0.8], [137.7, -8], [300, 60], [200, -30]]) {
      const p = hammerAitoff(l, b);
      const r = inverseHammerAitoff(p.x, p.y)!;
      expect(r.l).toBeCloseTo(l, 6);
      expect(r.b).toBeCloseTo(b, 6);
    }
    expect(inverseHammerAitoff(3.5, 1.2)).toBeNull();
    expect(inverseHammerAitoff(2.4, 1.2)).toBeNull();      // just outside the ellipse x^2/8 + y^2/2 = 1
  });
  it("splits rings that cross the l = 180 edge, not rings that do not", () => {
    const ring = (l0: number) => Array.from({ length: 72 }, (_, i) => l0 + 10 * Math.cos((i * 2 * Math.PI) / 72));
    const bs = Array.from({ length: 72 }, (_, i) => 10 * Math.sin((i * 2 * Math.PI) / 72));
    expect(splitAtWrap(ring(100), bs)).toHaveLength(1);
    expect(splitAtWrap(ring(180), bs).length).toBeGreaterThan(1);
  });
});
