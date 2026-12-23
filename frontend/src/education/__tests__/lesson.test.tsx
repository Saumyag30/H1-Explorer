import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
// @ts-expect-error the project has no Node type definitions; vitest runs in Node
import { readFileSync } from "node:fs";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useApp } from "../../store/app";
import { CHAPTERS } from "../chapters";
import { pace } from "../chapters/column";
import { DISC, LOCK, project, sunAngle } from "../disc";
import { Lesson } from "../Lesson";
import { EXAMPLE, resolve, type LearnAnswer } from "../numbers";
import * as P from "../physics";
import { nextQuality } from "../player";
import { REFS } from "../references";
import { captionIndex, during, rng, stillFrames, track } from "../timeline";

const ANSWER: LearnAnswer = {
  session: true, constants: { key: "clemens85", r0_kpc: 8.5, v0_kms: 220 },
  receiver: { nfft: 4096, edge_fraction: 0.11, dc_mask_khz: 45, t_hot_k: 280, t_cold_k: 12, t_rx_k: 77 },
  pointings: [130.1, 47.2].map((l, i) => ({ file_id: `f${i}`, l_deg: l, b_deg: -1, barycentric_kms: -20, solar_kms: 10, total_kms: -10, center_freq_hz: 1419.9e6, sample_rate_hz: 2.4e6, v_dc_kms: 97, v_peak_kms: i ? 33 : null, peak_k: i ? 40 : null, integral_k_kms: i ? 2000 : null, n_h_cm2: i ? 3.646e21 : null })),
  rotation: { method: "tangent_erfc", constants: { r0_kpc: 8.5, v0_kms: 220 }, points: [{ l_deg: 47.2, r_kpc: 6.24, theta_kms: 230, theta_lo: 5, theta_hi: 5 }] },
};
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("timeline", () => {
  it("holds the end values, eases between keys and is repeatable", () => {
    const k = track; expect([k(-1, [[0, 2], [4, 6]]), k(2, [[0, 2], [4, 6]]), k(9, [[0, 2], [4, 6]])]).toEqual([2, 4, 6]);
    expect(during(0, 0, 5)).toBe(1); expect(during(5, 0, 5)).toBe(0); expect(rng(4)()).toBe(rng(4)());
    expect(captionIndex([{ t: 0, text: "" }, { t: 3, text: "" }], 3)).toBe(1); expect(stillFrames([{ t: 0, text: "" }, { t: 5, text: "" }], 10)).toEqual([4, 9]);
  });
  it("draws fewer particles only when frames are slow", () => { expect(nextQuality(1, 16)).toBe(1); expect(nextQuality(1, 30)).toBe(0.75); expect(nextQuality(0.2, 90)).toBe(0.2); });
});

describe("physics", () => {
  it("matches the published numbers", () => {
    expect(P.LAMBDA_CM).toBeCloseTo(21.106, 3); expect(P.GAP_EV * 1e6).toBeCloseTo(5.874, 3);
    expect(P.WAIT_YR / 1e6).toBeCloseTo(11.1, 1); expect(P.EARTH_SPIN_KMS).toBeCloseTo(0.465, 3); expect(P.COLLISION_YR).toBeCloseTo(8.9, 1);
    expect(P.velocityOf(P.freqOf(-87))).toBeCloseTo(-87, 6);
  });
  it("puts the terminal velocity at the tangent point, for all three curves and both inner quadrants", () => {
    for (const kind of ["flat", "solid", "kepler"] as const) for (const l of [35, 70, 300]) {
      const t = P.terminal(kind, l, 8.5, 220), dT = 8.5 * Math.cos((l * Math.PI) / 180);
      expect(P.vLos(kind, l, dT, 8.5, 220)).toBeCloseTo(t.v, 6);
      for (const d of [0.7 * dT, 1.3 * dT]) expect(Math.abs(P.vLos(kind, l, d, 8.5, 220))).toBeLessThanOrEqual(Math.abs(t.v) + 1e-9);
    }
    expect(P.vLos("solid", 40, 5, 8.5, 220)).toBeCloseTo(0, 9);
    expect(P.hasTangent(120)).toBe(false); expect([10, 100, 200, 300, 360].map(P.quadrant)).toEqual([1, 2, 3, 4, 1]);
  });
  it("reproduces the circular velocity of Pouliasis et al. model I at the Sun with their halo", () => {
    const x = 8.5 / 14, halo = (4.30091e-6 * 6000 * 2.32e7 * (x ** 2.02 / (1 + x ** 1.02))) / 8.5;       // truncated halo of Allen & Santillan
    expect(Math.abs(Math.sqrt(P.visibleCurve(8.5) ** 2 + halo) - 221.4)).toBeLessThan(0.5);
  });
  it("states rare flashes as a wait", () => { expect(pace(8.55)).toBe("About 8.6 flashes per second"); expect(pace(0.75 * P.A10 * 400)).toBe("One flash every 37,000 years"); });
  it("keeps the Sun at the bottom once the picture turns with it", () => { expect(sunAngle(LOCK)).toBeCloseTo(0); expect(sunAngle(0)).toBeLessThan(0); expect(project(0, 0, 0)).toEqual({ x: DISC.cx, y: DISC.cy }); expect(project(0, -8, 0).y).toBeGreaterThan(DISC.cy); });
});

describe("numbers", () => {
  it("falls back to examples without a session, and part by part with one", () => {
    expect(resolve(null, null)).toBe(EXAMPLE); expect(resolve({ ...ANSWER, session: false }, null)).toBe(EXAMPLE);
    const a = resolve(ANSWER, "f0"); expect(a.pointing.own).toBe(true); expect(a.line.own).toBe(false); expect(a.receiver.t_rx_k).toBe(77);
    expect(resolve(ANSWER, "f1").line).toEqual({ own: true, v_peak_kms: 33, integral_k_kms: 2000, n_h_cm2: 3.646e21 });
    expect(resolve({ ...ANSWER, rotation: null }, "f1").curve.own).toBe(false);
  });
  it("has a consistent example", () => { const p = EXAMPLE.pointing; expect(p.barycentric_kms + p.solar_kms).toBeCloseTo(p.total_kms, 1); expect(P.velocityOf(p.center_freq_hz) + p.total_kms).toBeCloseTo(p.v_dc_kms, 1); });
});

describe("chapters", () => {
  const bib = readFileSync("../docs/references.bib", "utf8");
  it("cites only sources that are in docs/references.bib", () => { for (const k of Object.keys(REFS)) expect(bib).toContain(`{${k},`); });
  for (const c of CHAPTERS) it(`${c.id}: draws start, middle, end and every still frame, with examples and with a session`, () => {
    expect(c.duration).toBeGreaterThanOrEqual(20); expect(c.duration).toBeLessThanOrEqual(60);
    for (const n of [EXAMPLE, resolve(ANSWER, "f0"), resolve(ANSWER, "f1")]) {
      for (const t of [0, c.duration / 2, c.duration, ...stillFrames(c.captions, c.duration)]) {
        const html = renderToStaticMarkup(<c.Scene t={t} n={n} p={{}} playing={false} />);
        expect(html.length).toBeGreaterThan(200); expect(html).not.toMatch(/NaN|undefined|Infinity/);
      }
      for (const d of c.deepDives) expect(renderToStaticMarkup(<>{d.body(n)}</>)).not.toMatch(/NaN|undefined|katex-error/);
      const words = renderToStaticMarkup(<>{c.text(n).map((x, i) => <p key={i}>{x} </p>)}</>).replace(/<[^>]+>/g, "").trim().split(/\s+/).length;
      expect(words).toBeGreaterThanOrEqual(150); expect(words).toBeLessThanOrEqual(250);
    }
  });
  it("draws every longitude and curve", () => { const g = CHAPTERS.find((c) => c.id === "galaxy")!; for (let l = 0; l <= 360; l += 15) for (const curve of ["flat", "solid", "kepler"]) expect(renderToStaticMarkup(<g.Scene t={20} n={EXAMPLE} p={{ l, curve }} playing={false} />)).not.toMatch(/NaN|Infinity/); });
});

describe("player", () => {
  const still = (on: boolean) => vi.stubGlobal("matchMedia", () => ({ matches: on, addEventListener() {}, removeEventListener() {} }));
  it("opens without a session, scrubs, and lets a slider take over", async () => {
    still(false); vi.stubGlobal("fetch", () => Promise.reject(new Error("no server"))); useApp.setState({ view: null, step: "learn" });
    await act(async () => { render(<Lesson />); });
    fireEvent.click(screen.getByRole("button", { name: /Chapter 4/ }));
    expect(screen.getByRole("heading", { level: 2 }).textContent).toBe("Doppler shift");
    fireEvent.change(screen.getByLabelText("Position in the animation"), { target: { value: "40" } });
    expect(document.querySelector(".caption")!.textContent).toMatch(/line of sight/);
    fireEvent.change(screen.getByLabelText("Cloud velocity"), { target: { value: "100" } });
    expect(document.querySelector(".scene")!.textContent).toContain("+100 km/s"); expect(screen.getByRole("button", { name: "Play" })).toBeTruthy();
    expect((screen.getByRole("button", { name: /See your correction/ }) as HTMLButtonElement).disabled).toBe(true);
  });
  it("shows still frames with step buttons when motion is reduced", async () => {
    still(true); vi.stubGlobal("fetch", () => Promise.reject(new Error("no server")));
    await act(async () => { render(<Lesson />); });
    expect(screen.queryByRole("button", { name: "Play" })).toBeNull();
    const before = document.querySelector(".caption")!.textContent; fireEvent.click(screen.getByRole("button", { name: "Next frame" }));
    expect(document.querySelector(".caption")!.textContent).not.toBe(before);
  });
});
