import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useApp } from "../../../store/app";
import { Markdown } from "../markdown";
import { Step6Export } from "../Step6Export";

const KEYS = ["summary", "rotation_points", "outer_objects", "sky_map", "calibration", "spectra", "rotation_curve", "session", "provenance", "methods"];
const options = (missing: Record<string, string> = {}, stale: string[] = []) => ({ outputs: KEYS.map((key) => ({ key, file: key, about: `about ${key}`, missing: missing[key] ?? null })), stale, folder: "D:\\sessions\\Demo\\exports" });
let answer: ReturnType<typeof options>;
let sent: [string, any][];

beforeEach(() => {
  sent = []; answer = options();
  useApp.setState({ view: { stale: [], session: { results_index: {} } } as any, busy: null });
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit) => {
    if (init.method === "POST") sent.push([url, JSON.parse(String(init.body))]);
    const body = url === "/api/export" && init.method === "GET" ? answer : url === "/api/cache" ? { size_bytes: 45e6 } : url === "/api/export" ? { id: "j" }
      : url === "/api/jobs/j" ? { id: "j", state: "done", result: { folder: "D:\\sessions\\Demo\\exports\\now", files: ["a", "b"] } } : url === "/api/export/methods" ? { markdown: "# Methods: Demo\n\nText **bold**." } : {};
    return new Response(JSON.stringify(body), { status: 200 });
  }));
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("export step", () => {
  it("exports what is ticked, then opens the new folder", async () => {
    render(<Step6Export />);
    fireEvent.click(await screen.findByLabelText(/Sky map/));
    fireEvent.click(screen.getByRole("button", { name: "Export" }));
    fireEvent.click(await screen.findByRole("button", { name: "Open folder" }));
    await waitFor(() => expect(sent).toHaveLength(2));
    expect(sent[0]).toEqual(["/api/export", { outputs: KEYS.filter((k) => k !== "sky_map") }]);
    expect(sent[1]).toEqual(["/api/export/open", { folder: "D:\\sessions\\Demo\\exports\\now" }]);
  });
  it("leaves out what has no result, and says why", async () => {
    answer = options({ outer_objects: "Only for the outer-Galaxy method" });
    render(<Step6Export />);
    const box = await screen.findByLabelText(/Catalogue objects/) as HTMLInputElement;
    expect(box.disabled).toBe(true); expect(box.checked).toBe(false);
    expect(screen.getByText("Only for the outer-Galaxy method.")).toBeTruthy();
  });
  it("does not export results that are older than their settings", async () => {
    answer = options({}, ["line", "rotation"]);
    render(<Step6Export />);
    await screen.findByRole("button", { name: "Run again" });
    expect((screen.getByRole("button", { name: "Export" }) as HTMLButtonElement).disabled).toBe(true);
  });
  it("shows the methods text", async () => {
    render(<Step6Export />);
    fireEvent.click(await screen.findByRole("button", { name: "Read it" }));
    expect((await screen.findByText("bold")).tagName).toBe("B");
  });
});

describe("markdown", () => {
  it("renders tables with escaped bars, lists and headings", () => {
    const { container } = render(<Markdown text={"### A\n\n| x | y |\n| --- | --- |\n| \\|v\\| | `c` |\n\n- one\n- two"} />);
    expect(container.querySelector("h4")!.textContent).toBe("A");
    expect([...container.querySelectorAll("td")].map((t) => t.textContent)).toEqual(["|v|", "c"]);
    expect(container.querySelectorAll("li")).toHaveLength(2);
  });
});
