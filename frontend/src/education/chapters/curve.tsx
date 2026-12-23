import { eilers, EILERS_RANGE, visibleCurve } from "../physics";
import { CYAN, GOLD, pathOf, Svg, Tex, type Chapter, type SceneProps } from "../parts";
import { clamp, ramp, track } from "../timeline";

const LINE = 14, STARS = 21, GAP = 31, END = 44;
const X = (r: number) => 90 + (r / 26) * 860, Y = (v: number) => 530 - (v / 300) * 450;
const span = (a: number, b: number, n = 120) => Array.from({ length: n + 1 }, (_, i) => a + ((b - a) * i) / n);
const upto = (rs: number[], k: number) => rs.slice(0, Math.max(2, Math.ceil(rs.length * k)));
const MEASURED = span(...EILERS_RANGE), VISIBLE = span(0.1, 25);

function Scene({ t, n }: SceneProps) {
  const pts = [...n.curve.points].sort((a, b) => a.r_kpc - b.r_kpc), e = ramp(t, LINE, LINE + 4), s = track(t, [[STARS, 0], [STARS + 7, 1, "linear"]]), g = ramp(t, GAP, GAP + 2);
  const m = upto(MEASURED, e), v = upto(VISIBLE, s);
  return (
    <Svg label="Rotation curve of the Milky Way and the curve expected from visible matter">
      {[0, 100, 200, 300].map((k) => <g key={k}><line x1="90" x2="950" y1={Y(k)} y2={Y(k)} stroke="#fff" strokeOpacity={k ? 0.1 : 0.5} /><text x="78" y={Y(k) + 6} textAnchor="end" className="s dim">{k}</text></g>)}
      {[0, 5, 10, 15, 20, 25].map((k) => <text key={k} x={X(k)} y="556" textAnchor="middle" className="s dim">{k}</text>)}
      <text x="950" y="586" textAnchor="end">distance from the centre (kpc)</text><text x="90" y="52">orbital speed (km/s)</text>
      {g > 0 && <g opacity={g}><path d={`${pathOf(MEASURED.map(X), MEASURED.map((r) => Y(eilers(r))))}${pathOf([...MEASURED].reverse().map(X), [...MEASURED].reverse().map((r) => Y(visibleCurve(r)))).replace("M", "L")}Z`} fill="#a78bfa" fillOpacity=".28" /><text x={X(18.5)} y={Y(177)} textAnchor="middle" className="l">missing mass</text></g>}
      {e > 0 && <><path d={pathOf(m.map(X), m.map((r) => Y(eilers(r))))} fill="none" stroke={CYAN} strokeWidth="4" /><text x={X(25)} y={Y(eilers(25)) - 38} textAnchor="end" fill={CYAN} opacity={ramp(t, LINE + 3, LINE + 4)}>measured from stars, Eilers et al. 2019</text></>}
      {s > 0 && <><path d={pathOf(v.map(X), v.map((r) => Y(visibleCurve(r))))} fill="none" stroke="#fff" strokeWidth="3" strokeDasharray="10 7" /><text x={X(25)} y={Y(100)} textAnchor="end" opacity={ramp(t, STARS + 6, STARS + 7)}>expected from the stars alone</text></>}
      {pts.map((p, i) => { const k = clamp((t - 1 - (i * 10) / pts.length) * 1.6), y = Y(clamp(p.theta_kms, 0, 300)); return k > 0 && <g key={i} opacity={k}><line x1={X(p.r_kpc)} x2={X(p.r_kpc)} y1={Y(clamp(p.theta_kms - p.theta_lo, 0, 300))} y2={Y(clamp(p.theta_kms + p.theta_hi, 0, 300))} stroke={GOLD} strokeWidth="2" /><circle cx={X(p.r_kpc)} cy={y} r={7 + 12 * (1 - k)} fill={GOLD} /></g>; })}
      <circle cx="560" cy="46" r="6" fill={GOLD} /><text x="574" y="52" fill={GOLD}>{n.curve.own ? "your points" : "example tangent points"}</text>{n.curve.own && <text x="574" y="74" className="s dim">computed with R₀ = {n.curve.r0} kpc, V₀ = {n.curve.v0} km/s</text>}
    </Svg>
  );
}

export const curve: Chapter = {
  id: "rotation-curve", title: "Reading a rotation curve", duration: END, Scene,
  captions: [
    { t: 0, text: "Each longitude gives one point: a radius and the orbital speed of the gas there." },
    { t: LINE, text: "Stars with known distances extend the curve outwards. It hardly falls." },
    { t: STARS, text: "Add up the gravity of the visible stars, and the speed should drop with distance." },
    { t: GAP, text: "It does not. The gap means there is mass we cannot see." },
  ],
  text: (n) => [
    "A rotation curve shows how fast material orbits at each distance from the centre. The orbital speed tells you how much mass lies inside the orbit, because gravity has to hold the gas on its circle. A rotation curve is therefore a way to weigh the Galaxy.",
    `Tangent points give the curve inside the Sun's orbit. ${n.curve.own ? "The gold points here are the ones you measured." : "The gold points here are examples; run the Rotation step to see your own."} The well-known curve of Clemens (1985) was built mainly from carbon monoxide, which traces denser clouds. Farther out, Eilers and colleagues used red giant stars with known distances and measured the speed from 5 to 25 kpc.`,
    "The dashed line shows what the visible stars alone would produce. Far out, most of the stars lie inside the orbit, so the speed should fall steadily, much as distant planets circle the Sun more slowly than near ones.",
    "The measured speed falls only slightly. At 20 kpc it is about 209 km/s, while the stars account for about 134 km/s. Gas adds a little, but not nearly enough. The usual explanation is a large halo of dark matter around the Galaxy.",
  ],
  deepDives: [
    { title: "How much mass is missing", body: () => <><p>For a spherical distribution, the mass inside radius R follows from the speed:</p><Tex block>{"M(<R)=\\frac{\\Theta^2 R}{G}"}</Tex><p>At the same radius, the ratio of masses is the ratio of speeds squared. At 20 kpc:</p><Tex block>{`\\left(\\frac{${eilers(20).toFixed(0)}}{${visibleCurve(20).toFixed(0)}}\\right)^2\\approx ${((eilers(20) / visibleCurve(20)) ** 2).toFixed(1)}`}</Tex>
      <p>so roughly {((eilers(20) / visibleCurve(20)) ** 2).toFixed(1)} times the mass of the stars is needed there. This is a rough estimate, since the disk is not a sphere. The dashed line uses the bulge and the two disks of Pouliasis et al. 2017 (model I), the same visible mass as in Eilers et al. 2019.</p></> },
    { title: "Why the outer Galaxy is harder", body: () => <><p>Outside the Sun's orbit there is no tangent point, so the velocity of the gas has to be combined with a distance measured another way. Good sources are masers in star-forming regions, whose parallax is measured with radio telescopes across the Earth (Reid et al. 2019, Xu et al. 2023), and young stars.</p><p>This is what the second method in the Rotation step does.</p></> }],
  link: { label: "Build your own curve", step: "rotation" },
  uses: (n) => ({ own: n.curve.own, what: "rotation points", perPointing: false }),
  refs: ["clemens1985", "eilers2019", "pouliasis2017", "reid2019", "xu2023"],
};
