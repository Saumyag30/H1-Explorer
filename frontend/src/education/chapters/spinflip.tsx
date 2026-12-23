import { A10, COLLISION_YR, emittedBy, GAP_EV, LAMBDA_CM, LYA_EV, N_COLD, WAIT_YR } from "../physics";
import { Arrow, CYAN, GOLD, pathOf, Svg, Tex, type Chapter, type ControlProps, type SceneProps } from "../parts";
import { during, ramp, track } from "../timeline";

const FLIP = 9.5, LEVELS = 18, WAIT = 30, END = 46;
const yearsAt = (t: number) => 10 ** track(t, [[WAIT + 1, 0], [END - 3, 8, "linear"]]);
const yearText = (y: number) => (y >= 1e6 ? `${(y / 1e6).toPrecision(3).replace(/\.0+$/, "")} million years` : `${Math.round(y).toLocaleString("en")} year${Math.round(y) === 1 ? "" : "s"}`);

function Ball({ x, y, r, fill, angle, name, color }: { x: number; y: number; r: number; fill: string; angle: number; name: string; color: string }) {
  return <g>
    <g transform={`rotate(${angle} ${x} ${y})`}>
      <Arrow x1={x} y1={y + r + 46} x2={x} y2={y - r - 52} color={color} width={5} head={20} />
      <path d={`M${x - r - 12} ${y - 4}a${r + 12} ${(r + 12) * 0.28} 0 0 0 ${2 * (r + 12)} 0`} fill="none" stroke={color} strokeWidth="2.500" strokeOpacity=".55" />
    </g>
    <circle cx={x} cy={y} r={r} fill={fill} />
    <text x={x} y={y + 170} textAnchor="middle">{name}</text>
  </g>;
}

function Scene({ t, p }: SceneProps) {
  const angle = 180 * track(t, [[FLIP, 0], [FLIP + 0.9, 1]]), flipped = t > FLIP + 0.45;
  const packet = (t - FLIP - 0.4) / 6.5, px = 430 + packet * 560;
  const xs = Array.from({ length: 161 }, (_, i) => -110 + (i * 220) / 160);
  const levels = during(t, LEVELS, WAIT), wait = ramp(t, WAIT, WAIT + 0.8);
  const years = (p.years as number | undefined) !== undefined ? 10 ** Number(p.years) : yearsAt(t);
  const X = (y: number) => 620 + (Math.log10(y) / 9) * 340;
  return (
    <Svg label="Spin flip of the hydrogen atom">
      <defs>
        <radialGradient id="pG" cx=".36" cy=".32"><stop offset="0" stopColor="#fff3e6" /><stop offset=".45" stopColor="#ffae72" /><stop offset="1" stopColor="#a8391a" /></radialGradient>
        <radialGradient id="eG" cx=".36" cy=".32"><stop offset="0" stopColor="#fff" /><stop offset=".45" stopColor={CYAN} /><stop offset="1" stopColor="#14708f" /></radialGradient>
        <radialGradient id="haze"><stop offset="0" stopColor={CYAN} stopOpacity=".16" /><stop offset="1" stopColor={CYAN} stopOpacity="0" /></radialGradient>
      </defs>
      <ellipse cx="290" cy="290" rx="285" ry="230" fill="url(#haze)" />
      <Ball x={190} y={290} r={62} fill="url(#pG)" angle={0} name="proton" color="#ffc79c" />
      <Ball x={400} y={290} r={30} fill="url(#eG)" angle={angle} name="electron" color={CYAN} />
      <text x="290" y="68" textAnchor="middle" className="l">{flipped ? "Spins opposite: lower energy" : "Spins parallel: higher energy"}</text>
      <text x="290" y="560" textAnchor="middle" className="s dim">Not to scale. The arrows show the direction of each spin.</text>
      {packet > 0 && packet < 1.15 && <g opacity={Math.min(1, packet * 6)}>
        <path d={pathOf(xs.map((x) => px + x), xs.map((x) => 290 - 46 * Math.exp(-((x / 48) ** 2)) * Math.cos((x / 32) * 2 * Math.PI)))} fill="none" stroke={GOLD} strokeWidth="3.500" />
      </g>}
      <g opacity={during(t, FLIP + 1.6, LEVELS)}>
        <text x="770" y="170" textAnchor="middle" className="l" fill={GOLD}>wavelength {LAMBDA_CM.toFixed(3)} cm</text>
        <text x="770" y="202" textAnchor="middle">frequency 1420.405751768 MHz</text>
      </g>
      {levels > 0 && <g opacity={levels}>
        <g strokeWidth="4"><line x1="640" x2="820" y1="180" y2="180" stroke={GOLD} /><line x1="640" x2="820" y1="300" y2="300" stroke={CYAN} /></g>
        <text x="835" y="186">parallel, F = 1</text><text x="835" y="306">opposite, F = 0</text>
        <Arrow x1={730} y1={186} x2={730} y2={294} color={GOLD} />
        <text x="745" y="246">{(GAP_EV * 1e6).toFixed(2)} µeV</text>
        <g opacity={ramp(t, LEVELS + 4, LEVELS + 5)}>
          <text x="640" y="390">Hydrogen's first ultraviolet line,</text><text x="640" y="416">Lyman alpha, needs {LYA_EV} eV.</text>
          <text x="640" y="462">If that gap were 1 km high, this one</text><text x="640" y="488">would be {((GAP_EV / LYA_EV) * 1e6).toFixed(1)} mm.</text></g>
      </g>}
      {wait > 0 && <g opacity={wait}>
        <text x="620" y="130" className="l">{yearText(years)}</text><text x="620" y="158" className="dim">spent watching one atom</text>
        <line x1="620" x2="960" y1="270" y2="270" stroke="#fff" strokeOpacity=".35" strokeWidth="2" /><line x1="620" x2={X(years)} y1="270" y2="270" stroke={CYAN} strokeWidth="5" />
        {[0, 3, 6, 9].map((e) => <text key={e} x={X(10 ** e)} y="300" textAnchor={e === 0 ? "start" : e === 9 ? "end" : "middle"} className="s dim">{["1 yr", "", "", "1000 yr", "", "", "1 Myr", "", "", "1000 Myr"][e]}</text>)}
        <g><circle cx={X(COLLISION_YR)} cy="270" r="7" fill="#fff" /><text x={X(COLLISION_YR)} y="244" className="s" textAnchor="middle">collision</text></g>
        <g><circle cx={X(WAIT_YR)} cy="270" r="7" fill={GOLD} /><text x={X(WAIT_YR)} y="244" className="s" textAnchor="middle" fill={GOLD}>photon</text></g>
        <text x="620" y="370">Collisions so far: about {years < COLLISION_YR ? "none" : Number((years / COLLISION_YR).toPrecision(2)).toLocaleString("en")}</text>
        <text x="620" y="404">Chance of a photon if left alone: {emittedBy(years) < 1e-4 ? "below 0.01" : (100 * emittedBy(years)).toPrecision(2)} %</text>
        <text x="620" y="450" className="s dim">Cold cloud, {N_COLD} atoms per cm³ at 100 K</text>
      </g>}
    </Svg>
  );
}

function Controls({ t, p, set, play }: ControlProps) {
  const lg = p.years !== undefined ? Number(p.years) : Math.log10(yearsAt(t));
  return <><button onClick={() => play(FLIP - 0.8)}>Flip the spin</button>
    <label>Waiting time<input type="range" min={0} max={9} step={0.05} value={lg} aria-valuetext={yearText(10 ** lg)} onChange={(e) => set({ years: Number(e.target.value) }, Math.max(t, WAIT + 1))} /></label></>;
}

export const spinflip: Chapter = {
  id: "spin-flip", title: "The spin flip", duration: END, Scene, Controls, auto: ["years"],
  captions: [
    { t: 0, text: "The proton and the electron each have a spin, like a tiny magnet with a direction." },
    { t: 5, text: "When the two spins are parallel, the atom has slightly more energy." },
    { t: FLIP, text: "The electron's spin flips over, and the extra energy leaves as a radio photon." },
    { t: LEVELS, text: "The energy step is tiny, so the wave is long: 21 cm instead of ultraviolet light." },
    { t: WAIT, text: "A lone atom waits about 11 million years on average. Collisions happen far sooner." },
  ],
  text: () => [
    "The proton and the electron both have spin, a built-in property that makes each of them behave like a small magnet. In the lowest state of hydrogen the two spins can be parallel or opposite. Parallel costs slightly more energy.",
    "When a parallel atom changes to the opposite state, the difference leaves as one photon. Its frequency is always the same, 1420.405751768 MHz, which is a wavelength of 21.106 cm. Laboratories have measured this frequency extremely well, so any shift we see in the sky must come from motion.",
    "The energy step is about 6 millionths of an electronvolt. Even gas at 100 K has more than enough thermal energy to keep atoms in the upper state, so the line does not need hot gas or starlight.",
    "The flip is also extremely slow. An undisturbed atom waits about 11 million years on average. In a cold cloud, atoms bump into each other roughly every ten years, and those collisions flip spins in both directions. They keep about three atoms in four in the upper state, ready to emit.",
  ],
  deepDives: [
    { title: "Hyperfine levels", body: () => <><p>The total spin quantum number is F. The upper level has <Tex>F=1</Tex> (three states), the lower <Tex>F=0</Tex> (one state). The jump is a magnetic dipole transition, which is why it is so slow:</p>
      <Tex block>{"A_{10}=2.85\\times10^{-15}\\ \\mathrm{s^{-1}},\\qquad \\frac{1}{A_{10}}\\approx 1.1\\times10^{7}\\ \\mathrm{yr}"}</Tex>
      <Tex block>{"\\Delta E = h f_0 = 5.87\\ \\mathrm{\\mu eV},\\qquad \\frac{\\Delta E}{k_B}=0.068\\ \\mathrm{K}"}</Tex></> },
    { title: "How often atoms collide", body: () => <><p>At 100 K the rate coefficient for collisions between hydrogen atoms that flip the spin is <Tex>{"\\kappa_{10}=1.19\\times10^{-10}\\ \\mathrm{cm^3\\,s^{-1}}"}</Tex> (Zygelman 2006). With {N_COLD} atoms per cm³:</p>
      <Tex block>{`t=\\frac{1}{n\\,\\kappa_{10}}\\approx ${COLLISION_YR.toFixed(0)}\\ \\mathrm{yr}`}</Tex><p>That is about a million times faster than emission (<Tex>{`A_{10}=${(A10 * 1e15).toFixed(2)}\\times10^{-15}\\ \\mathrm{s^{-1}}`}</Tex>), so the populations follow the temperature of the gas.</p></> }],
  link: { label: "See the line in your data", step: "process", tab: "e" },
  refs: ["ferriere2001", "furlanetto2019", "zygelman2006"],
};
