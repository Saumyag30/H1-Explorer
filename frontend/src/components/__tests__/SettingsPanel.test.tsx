import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SettingsPanel, fieldKind, parseRanges, rangeText } from "../SettingsPanel";

const schema = {
  properties: {
    lsr_frame: { title: "Lsr Frame", description: "LSR definition.", type: "string", enum: ["lsrk", "lsrd"], default: "lsrk" },
    pointing_offset_alt_deg: { title: "Offset alt", description: "Horn offset.", anyOf: [{ type: "number" }, { type: "null" }], default: null },
    track_during_file: { title: "Track", description: "Drift.", type: "boolean", default: false },
  },
};

describe("SettingsPanel (generated from the server schema)", () => {
  it("chooses an input kind per property", () => {
    expect(fieldKind(schema.properties.lsr_frame)).toBe("enum");
    expect(fieldKind(schema.properties.pointing_offset_alt_deg)).toBe("number");
    expect(fieldKind(schema.properties.track_during_file)).toBe("boolean");
  });
  it("shows descriptions, highlights changes and resets to the default", () => {
    const onChange = vi.fn();
    render(<SettingsPanel schema={schema} values={{ lsr_frame: "lsrd" }} onChange={onChange} />);
    expect(screen.getByText(/LSR definition/)).toBeTruthy();
    expect(screen.getByLabelText("Lsr Frame").className).toContain("changed");
    fireEvent.click(screen.getByText("reset"));
    expect(onChange).toHaveBeenCalledWith({ lsr_frame: "lsrk" });
  });
  it("sends numbers on blur and null when cleared", () => {
    const onChange = vi.fn();
    render(<SettingsPanel schema={schema} values={{ pointing_offset_alt_deg: 0.5 }} onChange={onChange} />);
    const input = screen.getByLabelText("Offset alt");
    fireEvent.change(input, { target: { value: "1.25" } }); fireEvent.blur(input);
    expect(onChange).toHaveBeenLastCalledWith({ pointing_offset_alt_deg: 1.25 });
    fireEvent.change(input, { target: { value: "" } }); fireEvent.blur(input);
    expect(onChange).toHaveBeenLastCalledWith({ pointing_offset_alt_deg: null });
  });
  it("toggles booleans", () => {
    const onChange = vi.fn();
    render(<SettingsPanel schema={schema} values={{}} onChange={onChange} />);
    fireEvent.click(screen.getByLabelText("Track"));
    expect(onChange).toHaveBeenCalledWith({ track_during_file: true });
  });
  it("edits ranges as text", () => {
    expect(rangeText([-150, 200])).toBe("-150 to 200");
    expect(rangeText([[140, 170], [230, 290]])).toBe("140 to 170; 230 to 290");
    expect(parseRanges("-150 to 200", false)).toEqual([-150, 200]);
    expect(parseRanges("140 to 170; 230, 290", true)).toEqual([[140, 170], [230, 290]]);
    expect(parseRanges("", false)).toBeNull();
    expect(parseRanges("", true)).toEqual([]);
    expect(parseRanges("12", false)).toBeUndefined();
  });
});
