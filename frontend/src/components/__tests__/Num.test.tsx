import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Num } from "../Num";

describe("Num", () => {
  it("uses exponent notation for column densities", () => {
    render(<Num value={1.0028346e21} digits={2} formula="x" unit="cm" />);
    expect(screen.getByText("1.00e+21 cm")).toBeTruthy();
  });
  it("fixed digits for ordinary values", () => {
    render(<Num value={3.14159} digits={2} formula="x" />);
    expect(screen.getByText("3.14")).toBeTruthy();
  });
});
