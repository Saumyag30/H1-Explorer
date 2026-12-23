import { lazy } from "react";
import { N_COLD } from "../physics";
import { CYAN, GOLD, Svg, type Chapter, type SceneProps } from "../parts";
import { during, ramp, rng, track } from "../timeline";

const T = { cube: 20, atom: 29, end: 40 };
const R = rng(21);
const ATOMS = Array.from({ length: N_COLD }, () => [R() * 2 - 1, R() * 2 - 1, R() * 2 - 1] as const);
const CORNERS = [-1, 1].flatMap((x) => [-1, 1].flatMap((y) => [-1, 1].map((z) => [x, y, z] as const)));
const EDGES = CORNERS.flatMap((a, i) => CORNERS.slice(i + 1).filter((b) => a.filter((v, k) => v !== b[k]).length === 1).map((b) => [a, b] as const));

function Scene({ t }: SceneProps) {
  const turn = 0.5 + t * 0.16, zoom = track(t, [[T.cube, 0.75], [T.cube + 2, 1], [T.atom - 1, 1.05], [T.atom + 1.5, 6]]);
  const at = ([x, y, z]: readonly [number, number, number]) => {
    const c = Math.cos(turn), s = Math.sin(turn), X = x * c + z * s, Z = -x * s + z * c, Y = y * 0.94 - Z * 0.34, k = (165 * zoom) / (1 + (y * 0.34 + Z * 0.94) * 0.16);
    return { x: 500 + X * k, y: 300 - Y * k, k };
  };
  const cube = during(t, T.cube, T.atom + 1.4), atom = ramp(t, T.atom + 0.8, T.atom + 2);
  return (
    <Svg label="Zoom from the Milky Way to a single hydrogen atom">
      <defs>
        <radialGradient id="cloudG"><stop offset="0" stopColor={CYAN} stopOpacity=".5" /><stop offset=".35" stopColor={CYAN} stopOpacity=".2" /><stop offset="1" stopColor={CYAN} stopOpacity="0" /></radialGradient>
        <radialGradient id="protonG" cx=".38" cy=".34"><stop offset="0" stopColor="#fff" /><stop offset=".4" stopColor="#ffb37a" /><stop offset="1" stopColor="#c4491d" /></radialGradient>
      </defs>
      {cube > 0 && <g opacity={cube}>
        {EDGES.map(([a, b], i) => { const p = at(a), q = at(b); return <line key={i} x1={p.x} y1={p.y} x2={q.x} y2={q.y} stroke="#fff" strokeOpacity=".4" strokeWidth="1.5" />; })}
        {ATOMS.map((a, i) => { const p = at(a); return <circle key={i} cx={p.x} cy={p.y} r={p.k * 0.024} fill={GOLD} />; })}
        <g opacity={1 - ramp(t, T.atom - 1, T.atom)}><text x="500" y="558" textAnchor="middle">1 cm on each side, {N_COLD} atoms</text></g>
      </g>}
      {atom > 0 && <g opacity={atom}>
        <circle cx="500" cy="300" r={230 + 8 * Math.sin(t * 1.4)} fill="url(#cloudG)" /><circle cx="500" cy="300" r="11" fill="url(#protonG)" />
        <text x="500" y="348" textAnchor="middle">proton</text><text x="640" y="180" fill={CYAN}>electron cloud</text>
        <text className="s dim" x="500" y="590" textAnchor="middle">Not to scale: the real proton is far too small to see here.</text>
      </g>}
    </Svg>
  );
}

export const hydrogen: Chapter = {
  id: "hydrogen", title: "Hydrogen everywhere", duration: T.end, Scene,
  Backdrop: lazy(() => import("../backdrops/HydrogenZoom")),
  captions: [
    { t: 0, text: "This is the Milky Way as our eyes would see it: the light of its stars." },
    { t: 5.5, text: "This is the same sky at 21 cm. What glows now is hydrogen gas between the stars." },
    { t: 12, text: "Fly into one of its cold clouds, drawn here in the colours of the 21 cm map." },
    { t: T.cube, text: "A cold cloud holds only about 20 to 50 atoms in each cubic centimetre." },
    { t: T.atom, text: "Each atom is one proton with one electron. That simple pair makes the 21 cm line." },
  ],
  text: () => [
    "Most of the matter between the stars is hydrogen. By mass it makes up about 70 % of the gas, by number of atoms about 91 %. Nearly all the rest is helium.",
    "Much of this hydrogen is neutral: single atoms, each with its electron in place. Astronomers call it H I, said \"H one\". It is spread through the whole disk of the Galaxy, inside the spiral arms and between them.",
    "It is also very thin. A cold cloud holds a few tens of atoms in a cubic centimetre, and the warmer gas around it less than one. We can detect it only because the clouds are enormous, so a line of sight collects a huge number of atoms.",
    "Cold hydrogen gives off no visible light, because its atoms are too cold to be excited by collisions. Dust also hides much of the disk from optical telescopes. Radio waves of 21 cm pass through that dust almost untouched. That is why a horn on a roof, even in daylight, can receive hydrogen from parts of the Milky Way that no optical telescope can see.",
  ],
  deepDives: [{ title: "Cold and warm neutral gas", body: () => <>
    <p>Neutral atomic hydrogen comes in two main states that can sit side by side at a similar pressure:</p>
    <table><thead><tr><th>State</th><th className="num">Temperature</th><th className="num">Atoms per cm³</th></tr></thead><tbody>
      <tr><td>Cold neutral medium</td><td className="num">50 to 100 K</td><td className="num">20 to 50</td></tr><tr><td>Warm neutral medium</td><td className="num">6000 to 10 000 K</td><td className="num">0.2 to 0.5</td></tr></tbody></table>
    <p>Cold gas makes narrow, bright lines. Warm gas makes broad, faint ones, because its atoms move faster. (Ferrière 2001, table I.)</p></> }],
  link: { label: "See where you pointed", step: "pointing" },
  refs: ["ferriere2001", "hi4pi2016"],
};
