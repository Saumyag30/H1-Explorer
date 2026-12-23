import { describe, expect, it } from "vitest";
import { layerWeights } from "../textures";

const hi = { id: "hi", label: "H I", file: "a", width: 2, height: 1, credit: "c" } as const;
const opt = { id: "optical", label: "O", file: "b", width: 2, height: 1, credit: "d" } as const;

describe("layerWeights", () => {
  it("crossfades two layers and drops a zero-weight one", () => {
    expect(layerWeights([hi, opt], 0.25).map((w) => [w.layer.id, w.opacity])).toEqual([["optical", 0.75], ["hi", 0.25]]);
    expect(layerWeights([hi, opt], 1).map((w) => w.layer.id)).toEqual(["hi"]);
  });
  it("shows a single layer at full weight", () => {
    expect(layerWeights([opt], 0.2)).toEqual([{ layer: opt, opacity: 1 }]);
    expect(layerWeights([], 0.5)).toEqual([]);
  });
});
