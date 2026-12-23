import { describe, expect, it } from "vitest";
import type { ReferenceCurve, RotationMethod, RotationView } from "../../../api/types";
import { covers, curveTraces, edgeModel, erfc, plotRange, recommended, toCsv, topDown } from "../curve";

const tangent = { valid_l: [[0, 90], [270, 360]], recommended_l: [25, 75] } as unknown as RotationMethod;
const point = { file_id: "a", l_deg: 50, b_deg: 1, method: "tangent_erfc", tracer: null, component: null, objects: [], v_kms: 60, v_err_kms: 1, sigma_kms: 7, r_kpc: 6.5, r_lo: 0.2, r_hi: 0.2, theta_kms: 228, theta_lo: 5, theta_hi: 5, theta_cat_kms: null, theta_cat_lo: null, theta_cat_hi: null, diff: { clemens85: -3.14159, eilers19: null }, flags: ["NEAR_L90", "BEAM_SMEARING"], flagged: false, constants: "clemens85" };

describe("rotation helpers", () => {
  it("mirrors quadrant IV", () => {
    expect([covers(tangent, 50), covers(tangent, 310), covers(tangent, 120), covers(tangent, -50)]).toEqual([true, true, false, true]);
    expect([recommended(tangent, 310), recommended(tangent, 280), recommended(tangent, 85)]).toEqual([true, false, false]);
  });
  it("puts the tangent point at R0 sin l, at a right angle to the line of sight", () => {
    const l = 40, r0 = 8.5, p = topDown(l, r0 * Math.cos((l * Math.PI) / 180), r0);
    expect(Math.hypot(p.x, p.y)).toBeCloseTo(r0 * Math.sin((l * Math.PI) / 180), 9);
    expect(p.x).toBeLessThan(0);                                  // l = 0 to 180 is on the left with the Sun below the centre
    expect(topDown(0, r0, r0).y).toBeCloseTo(0);
  });
  it("draws the fitted edge at half height at v0 in both quadrants", () => {
    expect(erfc(0)).toBeCloseTo(1, 6); expect(erfc(1)).toBeCloseTo(0.157299, 6); expect(erfc(-1)).toBeCloseTo(1.842701, 6);
    const fit = { v0: -60, v0_err: 1, sigma: 7, amp: 30, c: 0 };
    expect(edgeModel(-60, { sign: -1, fit })).toBeCloseTo(15, 5); expect(edgeModel(-100, { sign: -1, fit })).toBeCloseTo(0, 5); expect(edgeModel(-20, { sign: -1, fit })).toBeCloseTo(30, 5);
  });
  it("marks curves with other constants and splits at the valid range", () => {
    const c: ReferenceCurve = { key: "eilers19", label: "E", constants: "eilers19", valid_r_kpc: [5, 25], citation: "", r_kpc: [4, 5, 6], theta_kms: [1, 2, 3] };
    const [solid, dotted] = curveTraces(c, true);
    expect([solid.y, solid.line.dash, dotted.y]).toEqual([[null, 2, 3], "solid", [1, null, null]]);
    expect(curveTraces(c, false)).toHaveLength(1); expect(curveTraces(c, false)[0].name).toContain("different constants");
  });
  it("keeps points and R0 in range and writes the table", () => {
    const r = plotRange([point as any], 8.5); expect(r.x[0]).toBeLessThan(6.3); expect(r.x[1]).toBeGreaterThan(8.5);
    const csv = toCsv({ points: [point], constants: { key: "clemens85", r0_kpc: 8.5, v0_kms: 220, lsr_peculiar_kms: 0 } } as unknown as RotationView, () => "a, b.sdriq").split("\n");
    expect(csv[1].startsWith('"a, b.sdriq",50,1,tangent_erfc')).toBe(true); expect(csv[1]).toContain("-3.142,,NEAR_L90 BEAM_SMEARING,clemens85,8.5,220,0");
  });
});
