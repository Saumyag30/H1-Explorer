import { useMemo } from "react";
import { A10, photonsPerSecond, YEAR_S } from "../physics";
import { sci } from "../numbers";
import { CYAN, GOLD, pathOf, Pow, Svg, Tex, type Chapter, type ControlProps, type SceneProps } from "../parts";
import { clamp, during, gauss, ramp, rng, track } from "../timeline";

const N = 400, FAST = 8, MANY = 19, LINE = 29, END = 44, BIN = 0.2;
const R = rng(5);
const ATOMS = Array.from({ length: N }, () => { const r = Math.sqrt(R()) * 105, a = R() * 2 * Math.PI; return { x: 40 + R() * 500, y: 270 + r * Math.sin(a), s: 2 + R() * 1.6, h: Math.floor(R() * 1e9) }; });
const HITS = 5000, BINS = 48;
const V = Array.from({ length: HITS }, () => clamp(Math.floor((gauss(R) / 8 + 0.5) * BINS), 0, BINS - 1));
const hash = (a: number, b: number) => { let x = Math.imul(a ^ (b * 0x9e3779b1), 0x85ebca6b); x ^= x >>> 13; x = Math.imul(x, 0xc2b2ae35); return ((x ^ (x >>> 16)) >>> 0) / 4294967296; };
const round2 = (x: number) => Number(x.toPrecision(2)).toLocaleString("en");
/** Flashes per second in words, or the wait for one when they are rarer than that. */
export function pace(perSecond: number): string {
  if (perSecond >= 1) return `About ${round2(perSecond)} flashes per second`;
  const wait = 1 / perSecond, [size, name] = ([[YEAR_S, "years"], [86400, "days"], [3600, "hours"], [60, "minutes"], [1, "seconds"]] as const).find(([s]) => wait >= 2 * s) ?? [1, "seconds"];
  return `One flash every ${round2(wait / size)} ${name}`;
}
const speedAt = (t: number) => track(t, [[FAST, 0], [FAST + 6, 13, "linear"], [MANY - 1, 13], [MANY, 0]]);

function Scene({ t, n, p }: SceneProps) {
  const own = p.speed !== undefined, speed = own ? Number(p.speed) : speedAt(t), rate = 0.75 * A10 * 10 ** speed;    // flashes per atom and second of screen time
  const many = own ? 0 : ramp(t, MANY, MANY + 7), line = own ? 0 : ramp(t, LINE, END - 3);
  const N_H = n.line.n_h_cm2, col = sci(N_H), ph = sci(photonsPerSecond(N_H));
  const counts = useMemo(() => { const c = new Array(BINS).fill(0), k = Math.floor(line * HITS); for (let i = 0; i < k; i++) c[V[i]]++; return c; }, [line]);
  const top = Math.max(12, ...counts), xs = counts.flatMap((_, i) => [660 + (i * 300) / BINS, 660 + ((i + 1) * 300) / BINS]);
  const bin = Math.floor(t / BIN), age = t / BIN - bin;
  return (
    <Svg label="A column of hydrogen atoms seen by a horn">
      <defs><linearGradient id="tube" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor={GOLD} stopOpacity="0" /><stop offset=".5" stopColor={GOLD} stopOpacity=".55" /><stop offset="1" stopColor={GOLD} stopOpacity="0" /></linearGradient></defs>
      <rect x="40" y="145" width="510" height="250" fill="url(#tube)" opacity={many} />
      <g stroke="#fff" strokeOpacity=".28" fill="none"><line x1="40" x2="550" y1="160" y2="160" /><line x1="40" x2="550" y1="380" y2="380" /><ellipse cx="40" cy="270" rx="26" ry="110" /></g>
      {ATOMS.map((a, i) => {
        const on = Math.max(hash(a.h, bin) < rate * BIN ? 1 - age * 0.5 : 0, hash(a.h, bin - 1) < rate * BIN ? 0.5 - age * 0.5 : 0);
        return <g key={i}><circle cx={a.x} cy={a.y} r={a.s} fill={CYAN} opacity={0.35 * (1 - many * 0.6)} />{on > 0 && <circle cx={a.x} cy={a.y} r={a.s * (2 + 2 * on)} fill={GOLD} opacity={on} />}</g>;
      })}
      <path d="M552 160L600 238V302L552 380Z" fill="rgba(255,255,255,.12)" stroke="#fff" strokeOpacity=".7" strokeWidth="2" />
      <text x="295" y="120" textAnchor="middle" className="s dim">a column through the Galaxy, 1 cm² wide</text>
      <g opacity={1 - many}><text x="40" y="450" className="l">{N} atoms{speed > 0.05 ? <>, time running <Pow e={Math.round(speed)} /> times faster</> : " in real time"}</text>
        <text x="40" y="484">{pace(rate * N)}</text></g>
      <g opacity={many}><text x="40" y="450" className="l">{col.m} × <Pow e={col.e} />atoms, in real time</text><text x="40" y="484">About {ph.m} × <Pow e={ph.e} />photons every second</text>
        <text x="40" y="514" className="s dim">{n.line.own ? "column measured in your selected pointing" : "example column"}, counting photons in all directions</text></g>
      <g opacity={during(t, LINE - 1, Infinity) * (own ? 0 : 1)}>
        <path d={`M660 390${pathOf(xs, counts.flatMap((c) => [390 - (c / top) * 210, 390 - (c / top) * 210])).replace("M", "L")}L960 390Z`} fill={GOLD} fillOpacity=".25" stroke={GOLD} strokeWidth="2" />
        <line x1="650" x2="970" y1="390" y2="390" stroke="#fff" strokeOpacity=".5" /><text x="810" y="420" textAnchor="middle" className="s">velocity of the atoms</text><text x="810" y="150" textAnchor="middle">photons received</text></g>
    </Svg>
  );
}

const Controls = ({ t, p, set }: ControlProps) => <label>Speed up time<input type="range" min={0} max={14} step={0.5} value={p.speed !== undefined ? Number(p.speed) : speedAt(t)} onChange={(e) => set({ speed: Number(e.target.value) })} />
  <span className="mono">10<sup>{Math.round(p.speed !== undefined ? Number(p.speed) : speedAt(t))}</sup> ×</span></label>;

export const column: Chapter = {
  id: "column", title: "Rare per atom, bright in total", duration: END, Scene, Controls, auto: ["speed"],
  captions: [
    { t: 0, text: "Here are 400 hydrogen atoms in front of your horn. In real time, nothing happens." },
    { t: FAST, text: "Run time ten trillion times faster, and now and then an atom flashes." },
    { t: MANY, text: "Back to real time, but with the number of atoms a real line of sight holds." },
    { t: LINE, text: "Each photon carries the speed of its atom, so together they build up a line." },
  ],
  text: (n) => {
    const c = sci(n.line.n_h_cm2), ph = sci(photonsPerSecond(n.line.n_h_cm2));
    return [
      "One atom emits a 21 cm photon about once in 11 million years. If the Galaxy held only a few atoms, we would never see the line. What makes it bright is the number of atoms along the line of sight.",
      "Imagine a tube one square centimetre wide that starts at your horn and runs out through the disk of the Milky Way. The number of hydrogen atoms inside it is called the column density. Near the plane of the Galaxy it is typically above 10²¹ atoms.",
      <>{n.line.own ? "For your selected pointing the app measured " : "In our example the column is "}{c.m} × 10<sup>{c.e}</sup> atoms per cm². At any moment about three quarters of them are in the upper state, so about {ph.m} × 10<sup>{ph.e}</sup> photons leave that tube every second, in all directions. The line never switches off.</>,
      "The atoms also move at different speeds. Each photon arrives with a slightly shifted frequency, so the sum is not a sharp spike but a line with a width and a shape. That shape is what the rest of the lesson, and your data, are about.",
    ];
  },
  deepDives: [{ title: "From brightness to number of atoms", body: (n) => <><p>If the gas is thin enough that few photons are absorbed again on the way (optically thin), the column density follows directly from the area under the line:</p>
    <Tex block>{"N_\\mathrm{H}=1.823\\times10^{18}\\int T_B\\,dv\\quad[\\mathrm{cm^{-2}}]"}</Tex><p>with the brightness temperature in kelvin and the velocity in km/s. {n.line.own ? "Your pointing" : "Example"}: {n.line.integral_k_kms.toFixed(0)} K km/s gives {sci(n.line.n_h_cm2, 2).m} × 10<sup>{sci(n.line.n_h_cm2).e}</sup> cm⁻². Where cold gas absorbs, the true number is higher, so this is a lower limit.</p>
    <p>The photon count above includes spontaneous emission only. Background radiation also triggers emission and absorption; the formula takes both into account.</p></> }],
  link: { label: "See your integrated line", step: "process", tab: "e" },
  uses: (n) => ({ own: n.line.own, what: "column density" }),
  refs: ["ferriere2001", "furlanetto2019", "hi4pi2016", "dickey1990"],
};
