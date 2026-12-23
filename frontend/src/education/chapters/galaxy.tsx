import { lazy, useMemo } from "react";
import { DISC, overlay, project, sunAngle, tiltAt } from "../disc";
import { DISC_EDGE_KPC, hasTangent, quadrant, radiusAt, terminal, toySpectrum, vLos, wrapL, type CurveKind } from "../physics";
import { signed } from "../numbers";
import { Arrow, CYAN, FAR, GOLD, NEAR, pathOf, Svg, Tex, type Chapter, type ControlProps, type SceneProps } from "../parts";
import { track } from "../timeline";

const END = 58, RAD = Math.PI / 180, VMAX = 260;
const lAt = (t: number) => track(t, [[9, 30], [22, 30], [30, 75], [36, 135], [43, 225], [50, 320], [56, 390]]);
const Q = ["#7fe9ff", "#a78bfa", "#f472b6", "#fbbf24"];
const QNAME = ["I", "II", "III", "IV"];
const VS = Array.from({ length: 131 }, (_, i) => -VMAX + (i * 2 * VMAX) / 130);
const XV = (v: number) => 815 + (v / VMAX) * 160;
const curveOf = (p: SceneProps["p"]) => (p.curve ?? "flat") as CurveKind;

function Scene({ t, n, p }: SceneProps) {
  const { r0, v0 } = n.galaxy, kind = curveOf(p), l = p.l !== undefined ? Number(p.l) : wrapL(lAt(t)), show = overlay(t), tilt = tiltAt(t), q = quadrant(l);
  const at = (lon: number, d: number) => project(-d * Math.sin(lon * RAD), -r0 + d * Math.cos(lon * RAD), tilt);
  const a = sunAngle(t), sun = project(-r0 * Math.sin(a), -r0 * Math.cos(a), tilt), gc = project(0, 0, tilt);
  const spec = useMemo(() => toySpectrum(kind, l, r0, v0, VS), [kind, l, r0, v0]);
  const tan = hasTangent(l), term = terminal(kind, l, r0, v0), tp = at(l, r0 * Math.cos(l * RAD));
  const ds: number[] = []; for (let d = 1.2; d < 24; d += 1.2) if (radiusAt(l, d, r0) < DISC_EDGE_KPC) ds.push(d);
  const far = at(l, (ds[ds.length - 1] ?? 5) + 0.8), k = DISC.half / DISC.kpc;
  const wedge = (i: number) => { const e = (lon: number) => { const c = r0 * Math.cos(lon * RAD), d = c + Math.sqrt(c * c + DISC_EDGE_KPC ** 2 - r0 * r0); return at(lon, d); }, pts = Array.from({ length: 31 }, (_, j) => e(i * 90 + 3 * j)); return `M${sun.x} ${sun.y}${pathOf(pts.map((x) => x.x), pts.map((x) => x.y)).replace("M", "L")}Z`; };
  return (
    <Svg label={`The Galaxy from above with a line of sight at l = ${l.toFixed(0)} degrees`}>
      <g opacity={show}>
        {QNAME.map((name, i) => { const c = at(i * 90 + 45, i === 0 || i === 3 ? 17 : 6.7); return <g key={i}><path d={wedge(i)} fill={Q[i]} fillOpacity={q === i + 1 ? 0.13 : 0.03} />
          <text x={c.x} y={c.y} textAnchor="middle" fill={Q[i]} opacity={q === i + 1 ? 1 : 0.55}>{name}</text></g>; })}
        {tan && <circle cx={gc.x} cy={gc.y} r={term.r * k} fill="none" stroke={CYAN} strokeDasharray="6 6" strokeWidth="1.500" />}
        <line x1={sun.x} y1={sun.y} x2={far.x} y2={far.y} stroke="#fff" strokeOpacity=".85" strokeWidth="2" />
        {n.longitudes.map((x, i) => { const u = at(x, 1), w = at(x, 1.7); return <line key={i} x1={u.x} y1={u.y} x2={w.x} y2={w.y} stroke={GOLD} strokeWidth="3" />; })}
        {ds.map((d) => { const v = vLos(kind, l, d, r0, v0), g = at(l, d), e = at(l, d + v / 45); return <g key={d}><circle cx={g.x} cy={g.y} r="3.500" fill={Math.abs(v) < 3 ? "#fff" : v < 0 ? NEAR : FAR} /><Arrow x1={g.x + 9} y1={g.y + 9} x2={e.x + 9} y2={e.y + 9} color={v < 0 ? NEAR : FAR} width={2.5} head={9} /></g>; })}
        {tan && <g><circle cx={tp.x} cy={tp.y} r="9" fill="none" stroke={CYAN} strokeWidth="3" /><text x={tp.x + (l < 180 ? -14 : 14)} y={tp.y + 26} textAnchor={l < 180 ? "end" : "start"} fill={CYAN}>tangent point</text></g>}
      </g>
      <circle cx={gc.x} cy={gc.y} r="4" fill="#fff" /><circle cx={sun.x} cy={sun.y} r="8" fill={GOLD} stroke="#000" strokeWidth="1.500" /><text x={sun.x + 14} y={sun.y + 24} fill={GOLD}>Sun</text>
      <text x="310" y="614" textAnchor="middle" className="s dim">Spiral arms are schematic. Seen from the north, the disk turns clockwise.</text>
      <g opacity={show}>
        <text x="645" y="60" className="l">l = {l.toFixed(0)}°, quadrant {QNAME[q - 1]}</text>
        <path d={`M${XV(-VMAX)} 280${pathOf(VS.map(XV), spec.map((s) => 280 - s * 165)).replace("M", "L")}L${XV(VMAX)} 280Z`} fill={GOLD} fillOpacity=".2" stroke={GOLD} strokeWidth="2.500" />
        <line x1={XV(-VMAX)} x2={XV(VMAX)} y1="280" y2="280" stroke="#fff" strokeOpacity=".5" /><line x1={XV(0)} x2={XV(0)} y1="105" y2="286" stroke="#fff" strokeOpacity=".25" />
        {[-200, -100, 0, 100, 200].map((v) => <text key={v} x={XV(v)} y="304" textAnchor="middle" className="s dim">{String(v).replace("-", "\u2212")}</text>)}<text x="815" y="328" textAnchor="middle" className="s dim">velocity (km/s), model disk</text>
        {tan ? <>{Math.abs(term.v) < VMAX && <line x1={XV(term.v)} x2={XV(term.v)} y1="96" y2="280" stroke={CYAN} strokeDasharray="6 5" strokeWidth="2" />}
          <text x="645" y="390" fill={CYAN}>Closest to the centre: R = {term.r.toFixed(2)} kpc</text><text x="645" y="420" fill={CYAN}>Terminal velocity: {signed(term.v, 0)} km/s</text>
          <text x="645" y="462">{kind === "solid" ? "Like a solid wheel: no gas moves" : "The end of the line belongs to the"}</text><text x="645" y="488">{kind === "solid" ? "towards or away from us: no shift at all." : "tangent point, whose place we know."}</text></>
          : <><text x="645" y="390" fill={Q[q - 1]}>No tangent point here.</text><text x="645" y="420">All this gas lies outside the Sun's</text><text x="645" y="446">orbit, and nothing in the line says</text><text x="645" y="472">how far away it is. Distances from</text><text x="645" y="498">stars or masers are needed.</text></>}
        <text x="645" y="555" className="s dim">R₀ = {r0} kpc, V₀ = {v0} km/s{n.galaxy.own ? ", from your session" : ", example"}</text>{n.longitudes.length > 0 && <text x="645" y="578" className="s" fill={GOLD}>Gold ticks: the longitudes you observed</text>}
      </g>
    </Svg>
  );
}

function Controls({ t, n, p, set }: ControlProps) {
  const l = p.l !== undefined ? Number(p.l) : wrapL(lAt(t)), from = Math.max(t, 10);
  return <><label>Longitude<input type="range" min={0} max={360} step={1} value={l} onChange={(e) => set({ l: Number(e.target.value) }, from)} /></label>
    {n.pointing.own && <button onClick={() => set({ l: n.pointing.l_deg }, from)}>Yours, {n.pointing.l_deg.toFixed(1)}°</button>}
    <div className="seg" role="group" aria-label="rotation curve">{([["flat", "Flat"], ["solid", "Solid body"], ["kepler", "Keplerian"]] as const).map(([k, name]) => <button key={k} aria-pressed={curveOf(p) === k} className={curveOf(p) === k ? "on" : undefined} onClick={() => set({ curve: k })}>{name}</button>)}</div></>;
}

export const galaxy: Chapter = {
  id: "galaxy", title: "A rotating Galaxy seen from inside", duration: END, Scene, Controls, auto: ["l"],
  Backdrop: lazy(() => import("../backdrops/GalaxyDisc")),
  captions: [
    { t: 0, text: "The Milky Way is a turning disk, and we live inside it, about 8 kpc from the centre." },
    { t: 8, text: "From here on the picture turns with the Sun. The inner gas overtakes us, the outer gas falls behind." },
    { t: 13, text: "Look along one direction. Each cloud on the line has its own speed towards or away from you." },
    { t: 18, text: "The fastest gas is where the line passes closest to the centre: the tangent point." },
    { t: 24, text: "Change the longitude, and the tangent point moves. Each direction samples another radius." },
    { t: 33, text: "Looking away from the centre, in quadrants II and III, there is no tangent point." },
    { t: 47, text: "Quadrant IV mirrors quadrant I, with the signs reversed." },
  ],
  text: () => [
    "The Galactic disk turns, and we turn with it. What we measure is therefore a difference: the speed of a cloud along our line of sight, minus the part of our own orbital speed in that direction.",
    "The direction is given by the Galactic longitude l. At l = 0° you look at the centre, at l = 90° along the Sun's direction of travel. Between 0° and 90° the line of sight first passes inside the Sun's orbit and then leaves it again.",
    "Somewhere on the way it touches a smallest circle around the centre. This is the tangent point. There the gas moves exactly along your line of sight, so it shows the highest velocity, called the terminal velocity. In the spectrum it is the outer edge of the line. The radius of that circle follows from simple geometry, with no need to measure a distance.",
    "Between 90° and 270° the line never comes closer to the centre than we are. There is no edge with a known position, so you need the distance of the gas from somewhere else.",
    "Try the three rotation curves. If the disk turned like a solid wheel, all gas would stay at the same distance from us and the line would not shift at all. The observed wide lines show that it does not turn that way.",
  ],
  deepDives: [
    { title: "The tangent-point formulas", body: () => <><p>In quadrant I, with circular orbits:</p><Tex block>{"R=R_0\\sin l"}</Tex><Tex block>{"V_t=\\Theta(R)-V_0\\sin l\\ \\Rightarrow\\ \\Theta(R)=V_t+V_0\\sin l"}</Tex><p>For gas at any other radius:</p><Tex block>{"v_r=\\left(\\frac{\\Theta(R)}{R}-\\frac{V_0}{R_0}\\right)R_0\\sin l\\cos b"}</Tex>
      <p>Real gas also has streaming motions of around 10 km/s near spiral arms, and a broad horn beam mixes neighbouring longitudes. Both limit the result.</p></> },
    { title: "What the three curves mean", body: () => <><p><b>Solid body</b>, <Tex>{"\\Theta\\propto R"}</Tex>: the mass is spread evenly. <b>Keplerian</b>, <Tex>{"\\Theta\\propto R^{-1/2}"}</Tex>: nearly all mass sits in the centre, as in the Solar System. <b>Flat</b>, <Tex>{"\\Theta"}</Tex> constant: the mass inside a radius keeps growing with that radius.</p>
      <p>The Milky Way is close to flat out to where the stars have almost run out. Something that does not shine must supply the extra mass. This is one of the main arguments for dark matter.</p></> }],
  link: { label: "See your rotation curve", step: "rotation" },
  uses: (n) => ({ own: n.pointing.own, what: "longitudes and Galactic constants" }),
  refs: ["clemens1985", "reid2019", "eilers2019"],
};
