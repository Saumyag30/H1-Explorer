import { EARTH_ORBIT_KMS, EARTH_SPIN_KMS, F0_HZ, freqOf, SUN_LSR_KMS } from "../physics";
import { signed } from "../numbers";
import { Arrow, CYAN, FAR, GOLD, NEAR, pathOf, Svg, Tag, Tex, type Chapter, type ControlProps, type SceneProps } from "../parts";
import { during, ramp, track } from "../timeline";

const EARTH = 25, SUM = 34, END = 46;
const vAt = (t: number) => track(t, [[4, 0], [7, -100], [11, -100], [16, 120], [20, 120], [23, 0]]);
const hue = (v: number) => (Math.abs(v) < 1 ? GOLD : v < 0 ? NEAR : FAR);
const MHZ = (f: number) => f / 1e6;

function Cloud({ t, v }: { t: number; v: number }) {
  const cx = 640, cy = 175, w = 60, k = 60 / 300, fx = (f: number) => 80 + ((MHZ(f) - 1419.6) / 1.6) * 840, fv = freqOf(v);
  const xs = Array.from({ length: 211 }, (_, i) => 80 + i * 4);
  return <g>
    <defs><radialGradient id="gas"><stop offset="0" stopColor={hue(v)} stopOpacity=".95" /><stop offset=".5" stopColor={hue(v)} stopOpacity=".4" /><stop offset="1" stopColor={hue(v)} stopOpacity="0" /></radialGradient><clipPath id="upper"><rect width="1000" height="345" /></clipPath></defs>
    <g clipPath="url(#upper)" fill="none" stroke={hue(v)} strokeWidth="2.500">{Array.from({ length: 20 }, (_, i) => { const a = i * 0.8 + ((t * 0.9) % 0.8), r = a * w; return <circle key={i} cx={cx - v * k * a} cy={cy} r={r} opacity={Math.max(0, 0.85 - a / 17)} />; })}</g>
    <circle cx={cx} cy={cy} r="58" fill="url(#gas)" />
    {Math.abs(v) >= 1 && <Arrow x1={cx} y1={cy - 78} x2={cx + v * 0.9} y2={cy - 78} color={hue(v)} width={5} head={16} />}
    <path d="M96 130L136 162V188L96 220Z" transform="matrix(-1 0 0 1 232 0)" fill="#0a0e18" stroke="#fff" strokeWidth="2.500" /><text x="116" y="252" textAnchor="middle">your horn</text>
    <text x={cx} y="272" textAnchor="middle">{Math.abs(v) < 1 ? "cloud at rest" : v < 0 ? "moving towards you" : "moving away"}</text>
    <text x="960" y="334" textAnchor="end" className="s dim">Stretch drawn about 1000 times larger than it is</text>
    <line x1="80" x2="920" y1="540" y2="540" stroke="#fff" strokeOpacity=".5" />
    <line x1={fx(F0_HZ)} x2={fx(F0_HZ)} y1="392" y2="540" stroke={GOLD} strokeDasharray="5 6" /><text x={fx(F0_HZ)} y="382" textAnchor="middle" className="s" fill={GOLD}>rest frequency</text>
    <path d={pathOf(xs, xs.map((x) => 538 - 118 * Math.exp(-(((x - fx(fv)) / 17) ** 2))))} fill="none" stroke={hue(v)} strokeWidth="3.500" />
    {[1419.8, 1420.2, 1420.6, 1421].map((f) => <text key={f} x={fx(f * 1e6)} y="564" textAnchor="middle" className="s dim">{f.toFixed(1)}</text>)}<text x="920" y="590" textAnchor="end" className="s dim">frequency (MHz)</text>
    <text x="80" y="600" className="l" style={{ fontVariantNumeric: "tabular-nums" }}>{MHZ(fv).toFixed(3)} MHz, {signed(v, 0)} km/s</text>
  </g>;
}

function Earth({ t, n }: SceneProps) {
  const a = t * 0.35, ex = 280 + 175 * Math.cos(a), ey = 270 + 70 * Math.sin(a), tx = -Math.sin(a), ty = 0.4 * Math.cos(a), tl = Math.hypot(tx, ty);
  const X = (v: number) => 790 + v * 3.6, b = n.pointing, grow = ramp(t, SUM, SUM + 2), sum = ramp(t, SUM + 3, SUM + 5);
  const bar = (y: number, from: number, to: number, label: string, v: number, c: string, o: number) => <g opacity={o}><text x="600" y={y - 26}>{label}</text><Arrow x1={X(from)} y1={y} x2={X(to)} y2={y} color={c} width={7} head={16} /><text x="985" y={y - 26} textAnchor="end" className="num">{signed(v)} km/s</text></g>;
  return <g>
    <ellipse cx="280" cy="270" rx="175" ry="70" fill="none" stroke="#fff" strokeOpacity=".3" strokeDasharray="4 6" />
    <circle cx="280" cy="270" r="34" fill={GOLD} /><circle cx="280" cy="270" r="60" fill={GOLD} opacity=".14" />
    <Arrow x1={300} y1={232} x2={300 + 66} y2={232 - 74} color={GOLD} width={5} head={16} /><text x="372" y="150" fill={GOLD}>Sun, {SUN_LSR_KMS} km/s</text>
    <circle cx={ex} cy={ey} r="13" fill={CYAN} /><Arrow x1={ex} y1={ey} x2={ex + (tx / tl) * 98} y2={ey + (ty / tl) * 98} color={CYAN} width={4} head={14} />
    <text x="60" y="420" fill={CYAN}>Earth on its orbit, {EARTH_ORBIT_KMS.toFixed(0)} km/s</text><text x="60" y="450">Earth's spin at the equator, {EARTH_SPIN_KMS.toFixed(2)} km/s</text><text x="60" y="480" className="s dim">Directions are schematic; the spin arrow would be too short to see.</text>
    {grow > 0 && <g><line x1={X(0)} x2={X(0)} y1="150" y2="450" stroke="#fff" strokeOpacity=".3" />
      <g opacity={grow}><text x="600" y="110" className="l">Along l = {b.l_deg.toFixed(1)}°</text><Tag own={b.own} x={600} y={134} /></g>
      {bar(210, 0, b.barycentric_kms * grow, "Earth: spin and orbit", b.barycentric_kms, CYAN, grow)}
      {bar(300, b.barycentric_kms, b.barycentric_kms + b.solar_kms * grow, "Sun", b.solar_kms, GOLD, grow)}
      {bar(400, 0, b.total_kms, "Total, added to every channel", b.total_kms, "#fff", sum)}</g>}
  </g>;
}

function Scene(s: SceneProps) {
  const { t, p } = s, manual = p.v !== undefined, a = manual ? 1 : during(t, 0, EARTH + 0.3), b = manual ? 0 : ramp(t, EARTH, EARTH + 0.6);
  return <Svg label="Doppler shift of the 21 cm line">{a > 0 && <g opacity={a}><Cloud t={t} v={manual ? Number(p.v) : vAt(t)} /></g>}{b > 0 && <g opacity={b}><Earth {...s} /></g>}</Svg>;
}

const Controls = ({ t, n, p, set }: ControlProps) => <><label>Cloud velocity<input type="range" min={-150} max={150} step={1} value={p.v !== undefined ? Number(p.v) : vAt(t)} onChange={(e) => set({ v: Number(e.target.value) })} /></label>
  {n.line.own && <button onClick={() => set({ v: n.line.v_peak_kms })}>Your peak, {signed(n.line.v_peak_kms)} km/s (LSR)</button>}</>;

export const doppler: Chapter = {
  id: "doppler", title: "Doppler shift", duration: END, Scene, Controls, auto: ["v"],
  captions: [
    { t: 0, text: "A cloud at rest sends out evenly spaced waves at exactly the rest frequency." },
    { t: 4, text: "Moving towards you, the waves bunch up. The frequency rises, and we call the velocity negative." },
    { t: 13, text: "Moving away, the waves stretch. The frequency drops, and the velocity is positive." },
    { t: EARTH, text: "You are moving too: the Earth spins, circles the Sun, and the Sun drifts among the stars." },
    { t: SUM, text: "The app works out how much of this lies along your line of sight and corrects for it." },
  ],
  text: (n) => [
    "The 21 cm line leaves every atom at the same frequency. If the line reaches you at another frequency, the gas is moving along your line of sight. Gas that approaches is shifted to higher frequency, gas that recedes to lower. One km/s moves the line by only 4.7 kHz, but a receiver separates such small steps easily.",
    "The shift tells you only the part of the motion that points towards or away from you. Motion across the sky leaves the frequency practically unchanged.",
    "Your own telescope moves as well. The Earth's spin carries it by up to half a km/s, the orbit around the Sun by about 30 km/s, and the Sun itself travels at 20 km/s compared with the average of the stars around it. This average is the local standard of rest, or LSR. Without a correction, the same cloud would show a different velocity in every season.",
    `The app computes this for the time and direction of each recording. ${n.pointing.own ? "For your selected pointing" : "In our example, at l = 50° in late October,"} the Earth contributes ${signed(n.pointing.barycentric_kms)} km/s and the Sun ${signed(n.pointing.solar_kms)} km/s, so ${signed(n.pointing.total_kms)} km/s is added to every channel.`,
  ],
  deepDives: [{ title: "The formula the app uses", body: (n) => <><p>Radio astronomers use the radio convention, in which equal steps in frequency are equal steps in velocity:</p><Tex block>{"v = c\\,\\frac{f_0-f}{f_0}"}</Tex>
    <p>Then the correction to the LSR is added:</p><Tex block>{"v_\\mathrm{LSR}=v+v_\\mathrm{Earth}+v_\\mathrm{Sun}"}</Tex><Tex block>{`${n.pointing.barycentric_kms.toFixed(1)}${n.pointing.solar_kms < 0 ? "" : "+"}${n.pointing.solar_kms.toFixed(1)}=${n.pointing.total_kms.toFixed(1)}\\ \\mathrm{km/s}`}</Tex>
    <p>The Sun's motion is the radio standard (LSRK): 20 km/s towards right ascension 18h, declination +30° (B1900).</p></> }],
  link: { label: "See your correction", step: "pointing" },
  uses: (n) => ({ own: n.pointing.own, what: "velocity correction" }),
  refs: ["nasa_earth"],
};
