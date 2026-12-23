import { describe, expect, it } from "vitest";
import { fileName, obsTitle } from "../names";

describe("observation names", () => {
  it("names a file by what it is", () => {
    expect(obsTitle({ role: "hot", alt_deg: 55, az_deg: 129 })).toBe("Hot load");
    expect(obsTitle({ role: "sky", alt_deg: 38, az_deg: 43 })).toBe("alt 38°, az 43°");
    expect(obsTitle({ role: "sky", alt_deg: 38, az_deg: 43 }, { summary: { l_deg: 130.15, b_deg: -8.39 } } as never)).toBe("l 130.2°, b \u22128.4°");
  });
  it("splits Windows and POSIX paths", () => {
    expect(fileName("C:\\a\\b.sdriq")).toBe("b.sdriq");
    expect(fileName("/a/b.sdriq")).toBe("b.sdriq");
  });
});
