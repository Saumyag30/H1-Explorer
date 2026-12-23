import { describe, expect, it } from "vitest";
import { nearestTurn, viewShift, wrap360 } from "../camera";

describe("camera helpers", () => {
  it("flies the short way across l = 0", () => {
    expect(nearestTurn(350, 10)).toBe(370);
    expect(nearestTurn(10, 350)).toBe(-10);
    expect(wrap360(-10)).toBe(350);
  });
  it("shifts the centre away from the covered side", () => {
    // a panel on the right must move the centre left, which is a positive view offset
    expect(viewShift({ left: 100, right: 500, top: 0, bottom: 0 })).toEqual({ x: 200, y: 0 });
  });
});
