import { describe, expect, it } from "vitest";
import { lbToUV, sampleLB } from "../textures";

describe("texture coordinates", () => {
  it("puts l = 0 at the centre and l increasing to the left", () => {
    expect(lbToUV(0, 0)).toEqual({ u: 0.5, v: 0.5 });
    expect(lbToUV(90, 0).u).toBeCloseTo(0.25);      // a quarter in from the left edge
    expect(lbToUV(270, 0).u).toBeCloseTo(0.75);     // l = -90
    expect(lbToUV(179.999, 0).u).toBeCloseTo(0, 3);
    expect(lbToUV(180.001, 0).u).toBeCloseTo(1, 3); // wraps to the right edge
    expect(lbToUV(10, 90).v).toBe(1);
    expect(lbToUV(10, -90).v).toBe(0);
  });
  it("samples the matching pixel", () => {
    const w = 8, h = 4, data = new Uint8ClampedArray(w * h * 4);
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const i = 4 * (y * w + x); data[i] = x; data[i + 1] = y; data[i + 2] = 7; data[i + 3] = 255; }
    expect(sampleLB({ width: w, height: h, data }, 0, 0)).toEqual([4, 2, 7]);       // centre column, middle rows
    expect(sampleLB({ width: w, height: h, data }, 90, 80)).toEqual([2, 0, 7]);     // quarter in from the left, top row
    expect(sampleLB({ width: w, height: h, data }, -90, -80)).toEqual([6, 3, 7]);
  });
});
