import { useEffect, useMemo, useRef } from "react";
import { C_KMS, F0_HZ } from "../physics";
import { signed } from "../numbers";
import { Arrow, CYAN, FAR, GOLD, NEAR, pathOf, Svg, Tex, type Chapter, type SceneProps } from "../parts";
import { clamp, during, gauss, ramp, rng, track } from "../timeline";

const S = { mix: 8, iq: 17, fft: 27, stack: 36, load: 49, end: 60 };
const BINS = 120, ROWS = 512;
/** Shape of the band the receiver would see without noise: filter edges, a hydrogen line and the spike at the centre. */
function band(edge: number, hiOffset: number): number[] {
  return Array.from({ length: BINS }, (_, i) => {
    const x = (i + 0.5) / BINS - 0.5, roll = 1 / (1 + Math.exp((Math.abs(x) - (0.5 - edge * 0.55)) / (edge * 0.13)));
    return roll * (0.55 + 0.28 * Math.exp(-(((x - hiOffset) / 0.035) ** 2)) + (i === BINS / 2 || i === BINS / 2 - 1 ? 0.75 : 0)) + 0.02;
  });
}

function Waterfall({ rows, upto }: { rows: Float32Array; upto: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const g = ref.current?.getContext?.("2d"); if (!g) return;
    const img = g.createImageData(BINS, 40);
    for (let r = 0; r < 40; r++) for (let i = 0; i < BINS; i++) {
      const k = upto - 1 - r, x = k >= 0 ? Math.sqrt(clamp(rows[k * BINS + i] / 1.9)) : 0, o = 4 * (r * BINS + i);
      img.data[o] = 255 * clamp(1.5 * x - 0.25); img.data[o + 1] = 255 * clamp(1.25 * x * x + 0.05 * x); img.data[o + 2] = 255 * clamp(0.55 * Math.sin(x * 3) + 0.5 * x * x * x); img.data[o + 3] = k >= 0 ? 255 : 0;
    }
    g.putImageData(img, 0, 0);
  }, [rows, upto]);
  return <canvas ref={ref} width={BINS} height={40} style={{ width: "100%", height: "100%", imageRendering: "pixelated", borderRadius: 6 }} />;
}

function Scene({ t, n }: SceneProps) {
  const rc = n.receiver, pt = n.pointing, fs = pt.sample_rate_hz, fc = pt.center_freq_hz, off = (F0_HZ - fc) / fs;
  const chan = fs / rc.nfft, shape = useMemo(() => band(rc.edge_fraction, off), [rc.edge_fraction, off]);
  const sim = useMemo(() => {                    // each value of a single spectrum is exponentially distributed around the true power
    const r = rng(9), rows = new Float32Array(ROWS * BINS), mean = new Float32Array(ROWS * BINS), sum = new Float64Array(BINS);
    for (let k = 0; k < ROWS; k++) for (let i = 0; i < BINS; i++) { const x = -Math.log(1 - r()) * shape[i]; rows[k * BINS + i] = x; sum[i] += x; mean[k * BINS + i] = sum[i] / (k + 1); }
    return { rows, mean };
  }, [shape]);
  const wave = useMemo(() => { const r = rng(4); return Array.from({ length: 220 }, () => gauss(r)); }, []);
  const xb = (i: number, x0: number, w: number) => x0 + ((i + 0.5) / BINS) * w;
  const line = (y: (i: number) => number, x0: number, w: number, base: number, h: number) => pathOf(shape.map((_, i) => xb(i, x0, w)), shape.map((_, i) => base - y(i) * h));
  const N = Math.max(1, Math.min(ROWS, Math.round(2 ** track(t, [[S.stack + 1.5, 0], [S.load - 3, 9, "linear"]]))));
  const on = (a: number, b: number) => during(t, a, b, 0.5);
  const slide = track(t, [[S.mix + 2, 0], [S.mix + 6, 1]]), F = (mhz: number) => 90 + (mhz / 1500) * 820, centre = (fc / 1e6) * (1 - slide);
  const trx = rc.t_rx_k, tx = (K: number) => 200 + ((K + 150) / 470) * 720, py = (K: number) => 520 - ((K + trx) / (rc.t_hot_k + trx)) * 380, hc = ramp(t, S.load + 4, S.load + 6), sky = 80;
  return (
    <Svg label="From antenna to spectrum">
      {on(0, S.mix) > 0 && <g opacity={on(0, S.mix)}>
        {Array.from({ length: 9 }, (_, i) => { const d = ((i * 60 + t * 70) % 540); return <line key={i} x1={30 + d * 0.62} y1={190 - 120 + d * 0.42} x2={30 + d * 0.62 - 74} y2={190 + d * 0.42} stroke={GOLD} strokeWidth="3" opacity={clamp(1 - Math.abs(d - 250) / 270) * (d > 440 ? 0 : 1)} />; })}
        <g transform="translate(330 330) rotate(34)"><path d="M-70 -78L40 -22V22L-70 78Z" fill="rgba(255,255,255,.12)" stroke="#fff" strokeWidth="2.500" /><rect x="40" y="-22" width="46" height="44" fill="rgba(255,255,255,.12)" stroke="#fff" strokeWidth="2.500" /></g>
        <path d="M402 378C450 420 470 420 520 420" fill="none" stroke="#fff" strokeWidth="3" />
        {[["amplifier", 520], ["receiver", 680], ["computer", 840]].map(([s, x]) => <g key={s}><rect x={x} y="385" width="120" height="70" rx="10" fill="rgba(255,255,255,.08)" stroke="#fff" strokeOpacity=".6" /><text x={Number(x) + 60} y="426" textAnchor="middle">{s}</text>{x !== 840 && <line x1={Number(x) + 120} x2={Number(x) + 160} y1="420" y2="420" stroke="#fff" strokeWidth="3" />}</g>)}
        {[0, 1, 2].map((i) => { const u = ((t * 0.45 + i / 3) % 1) * 440; return <circle key={i} cx={410 + u} cy={u < 110 ? 384 + u * 0.33 : 420} r="6" fill={GOLD} />; })}
        <text x="60" y="560">The waves from space are far weaker than the receiver's own noise.</text></g>}
      {on(S.mix, S.iq) > 0 && <g opacity={on(S.mix, S.iq)}>
        <line x1="90" x2="920" y1="400" y2="400" stroke="#fff" strokeOpacity=".6" strokeWidth="2" />{[0, 500, 1000, 1500].map((f) => <text key={f} x={F(f)} y="428" textAnchor="middle" className="s dim">{f} MHz</text>)}
        <path d={`M${F(centre) - 32} 400C${F(centre) - 26} 250 ${F(centre) + 26} 250 ${F(centre) + 32} 400Z`} fill={GOLD} fillOpacity=".35" stroke={GOLD} strokeWidth="2.500" />
        <text x={Math.min(F(centre), 800)} y="258" textAnchor="middle">{slide < 0.5 ? `your band around ${(fc / 1e6).toFixed(3)} MHz` : ""}</text><g opacity={ramp(slide, 0.7, 1)}><text x="140" y="258">now centred on 0 Hz</text></g>
        <Arrow x1={F(1420) - 50} y1={330} x2={F(1420) - 50 - 220 * clamp(slide * 3)} y2={330} color={CYAN} /><text x="500" y="160" textAnchor="middle" className="l">Subtract {(fc / 1e6).toFixed(3)} MHz</text>
        <text x="500" y="500" textAnchor="middle">Your band is {(fs / 1e6).toFixed(1)} MHz wide, drawn wider here. Its shape does not change, only its place.</text></g>}
      {on(S.iq, S.fft) > 0 && <g opacity={on(S.iq, S.fft)}>{(() => {
        const w = 2.1, u = Array.from({ length: 200 }, (_, i) => i / 199), a = (x: number) => w * (t - x * 7), amp = 78;
        const I = u.map((x) => amp * Math.cos(a(x))), Qv = u.map((x) => amp * Math.sin(a(x))), px = (x: number) => 400 + x * 540;
        return <><circle cx="190" cy="300" r="105" fill="none" stroke="#fff" strokeOpacity=".3" /><line x1="60" x2="320" y1="300" y2="300" stroke="#fff" strokeOpacity=".3" /><line x1="190" x2="190" y1="170" y2="430" stroke="#fff" strokeOpacity=".3" />
          <Arrow x1={190} y1={300} x2={190 + 105 * Math.cos(a(0))} y2={300 - 105 * Math.sin(a(0))} color={GOLD} width={4} head={15} /><text x="326" y="306">I</text><text x="184" y="158">Q</text>
          <path d={pathOf(u.map(px), I.map((y) => 190 - y))} fill="none" stroke={CYAN} strokeWidth="3" /><path d={pathOf(u.map(px), Qv.map((y) => 400 - y))} fill="none" stroke={FAR} strokeWidth="3" />
          <text x="400" y="92" fill={CYAN}>I</text><text x="400" y="306" fill={FAR}>Q, a quarter turn behind</text><text x="190" y="480" textAnchor="middle">one tone in the complex plane</text><text x="940" y="520" textAnchor="end" className="s dim">time into the past</text></>; })()}</g>}
      {on(S.fft, S.stack) > 0 && <g opacity={on(S.fft, S.stack)}>
        <path d={pathOf(wave.map((_, i) => 40 + i * 1.6), wave.map((g, i) => 300 - g * 34 * Math.abs(Math.sin((Math.PI * i) / 219)) ** (2 * ramp(t, S.fft + 1.5, S.fft + 3.5))))} fill="none" stroke={CYAN} strokeWidth="1.800" />
        <path d={pathOf(wave.map((_, i) => 40 + i * 1.6), wave.map((_, i) => 300 - 125 * Math.sin((Math.PI * i) / 219) ** 2))} fill="none" stroke="#fff" strokeDasharray="5 5" opacity={ramp(t, S.fft + 1.5, S.fft + 3)} />
        <text x="215" y="450" textAnchor="middle">{rc.nfft.toLocaleString("en")} samples, faded at both ends</text>
        <Arrow x1={405} y1={300} x2={440} y2={300} /><rect x="450" y="255" width="100" height="90" rx="12" fill="rgba(127,233,255,.16)" stroke={CYAN} strokeWidth="2" /><text x="500" y="308" textAnchor="middle" className="l">FFT</text><Arrow x1={558} y1={300} x2={593} y2={300} />
        <g opacity={ramp(t, S.fft + 4, S.fft + 5)}><path d={line((i) => Math.min(2.2, sim.rows[i]), 610, 350, 390, 105)} fill="none" stroke={GOLD} strokeWidth="2" /><line x1="610" x2="960" y1="392" y2="392" stroke="#fff" strokeOpacity=".5" /><text x="785" y="450" textAnchor="middle">one spectrum, very noisy</text></g>
        <text x="500" y="540" textAnchor="middle">Each channel is {(chan / 1e3).toFixed(2)} kHz wide, which is {((chan / F0_HZ) * C_KMS).toFixed(2)} km/s.</text></g>}
      {on(S.stack, S.load) > 0 && <g opacity={on(S.stack, S.load)}>
        <foreignObject x="70" y="50" width="600" height="190"><Waterfall rows={sim.rows} upto={N} /></foreignObject><text x="70" y="38" className="s">single spectra, newest on top</text>
        <path d={line((i) => sim.mean[(N - 1) * BINS + i], 70, 600, 500, 150)} fill="none" stroke={GOLD} strokeWidth="2.500" /><line x1="70" x2="670" y1="502" y2="502" stroke="#fff" strokeOpacity=".5" /><text x="70" y="290" className="s">their average</text>
        <g className="s"><text x="370" y="528" textAnchor="middle">0 Hz spike, at {signed(pt.v_dc_kms, 0)} km/s</text><text x="70" y="528">band edge</text><text x="670" y="528" textAnchor="end">band edge</text></g>
        <text x="710" y="110" className="l num">N = {N}</text><text x="710" y="142">spectra averaged</text><text x="710" y="205" className="l num">noise {(100 / Math.sqrt(N)).toFixed(N < 100 ? 0 : 1)} %</text><text x="710" y="237">of the level, 1/√N</text>
        <text x="710" y="330">Your settings give</text><text x="710" y="356">{Math.round(chan).toLocaleString("en")} independent spectra</text><text x="710" y="382">a second, and one second</text><text x="710" y="408">brings the noise to {(100 / Math.sqrt(chan)).toFixed(1)} %.</text></g>}
      {t >= S.load - 0.01 && <g opacity={ramp(t, S.load, S.load + 0.6)}>
        <line x1="200" x2="940" y1="520" y2="520" stroke="#fff" strokeOpacity=".5" /><line x1={tx(0)} x2={tx(0)} y1="100" y2="520" stroke="#fff" strokeOpacity=".2" /><text x="940" y="552" textAnchor="end">temperature (K)</text><text x="190" y="110" textAnchor="end">power</text>
        <line x1={tx(-trx)} y1={py(-trx)} x2={tx(-trx + (300 + trx) * ramp(t, S.load + 2, S.load + 4))} y2={py(-trx + (300 + trx) * ramp(t, S.load + 2, S.load + 4))} stroke={CYAN} strokeWidth="3" />
        {([["cold sky", rc.t_cold_k, NEAR], ["hot load", rc.t_hot_k, "#f97316"]] as const).map(([s, K, c]) => <g key={s}><circle cx={tx(K)} cy={py(K)} r="10" fill={c} /><text x={tx(K) + 18} y={py(K) + 24}>{s}, {K} K</text></g>)}
        <g opacity={hc}><line x1="200" x2={tx(sky)} y1={py(sky)} y2={py(sky)} stroke={GOLD} strokeDasharray="6 5" /><line x1={tx(sky)} x2={tx(sky)} y1={py(sky)} y2="520" stroke={GOLD} strokeDasharray="6 5" /><circle cx={tx(sky)} cy={py(sky)} r="7" fill={GOLD} /><text x="210" y={py(sky) - 12} fill={GOLD}>measured power</text><text x={tx(sky)} y="552" textAnchor="middle" fill={GOLD}>its temperature</text>
          <text x={tx(-trx)} y="582" textAnchor="middle" className="s">receiver noise: {trx.toFixed(0)} K{rc.ownTrx ? "" : " (example)"}</text></g></g>}
    </Svg>
  );
}

export const receiver: Chapter = {
  id: "receiver", title: "From antenna to spectrum", duration: S.end, Scene,
  captions: [
    { t: 0, text: "The horn collects radio waves and turns them into a tiny electric signal." },
    { t: S.mix, text: "1420 million swings a second is too fast to record, so the receiver shifts the band down to zero." },
    { t: S.iq, text: "It then records two numbers at every moment, I and Q. Together they form a turning arrow." },
    { t: S.fft, text: "An FFT takes a short run of samples and sorts them by frequency." },
    { t: S.stack, text: "One spectrum is mostly noise. Average many, and the line, the edges and the centre spike appear." },
    { t: S.load, text: "Two known temperatures define a straight line that turns power into kelvin." },
  ],
  text: (n) => [
    `The receiver mixes the incoming band with its own oscillator, set to ${(n.pointing.center_freq_hz / 1e6).toFixed(3)} MHz${n.pointing.own ? " in your recording" : " in this example"}. The result is the same band, now centred on 0 Hz, and slow enough to sample ${(n.pointing.sample_rate_hz / 1e6).toFixed(1)} million times a second.`,
    "Each sample has two parts, I and Q. From one of them alone you could not tell a frequency just above the centre from one just below. With both, the signal is an arrow that turns one way for higher frequencies and the other way for lower ones.",
    `The FFT takes ${n.receiver.nfft.toLocaleString("en")} samples at a time and returns the power in as many channels. Hydrogen is weak, so thousands of spectra are averaged. The noise falls with the square root of their number.`,
    `Two features come from the receiver, not from the sky. Small constant voltages and leakage of the oscillator end up at exactly 0 Hz and make a spike in the middle, here at ${signed(n.pointing.v_dc_kms, 0)} km/s. Filters cut off the band at both edges. The app masks both.`,
    "Finally, power becomes temperature. Pointing at the ground (hot) and at empty sky (cold) gives two known points, and the straight line through them converts everything else to kelvin.",
  ],
  deepDives: [{ title: "The equations", body: (n) => <><p>Channel width, from the sample rate and FFT length:</p><Tex block>{`\\Delta f=\\frac{f_s}{N_\\mathrm{FFT}}=${(n.pointing.sample_rate_hz / n.receiver.nfft / 1e3).toFixed(2)}\\ \\mathrm{kHz}`}</Tex>
    <p>Noise after averaging N independent spectra:</p><Tex block>{"\\frac{\\sigma}{P}=\\frac{1}{\\sqrt{N}}"}</Tex><p>Hot and cold calibration, in every channel:</p>
    <Tex block>{"G=\\frac{P_\\mathrm{hot}-P_\\mathrm{cold}}{T_\\mathrm{hot}-T_\\mathrm{cold}},\\quad T_\\mathrm{rx}=\\frac{P_\\mathrm{cold}}{G}-T_\\mathrm{cold}"}</Tex><Tex block>{"T=\\frac{P}{G}-T_\\mathrm{rx}"}</Tex></> }],
  link: { label: "See your waterfall", step: "process", tab: "a" },
  uses: (n) => ({ own: n.receiver.own && n.pointing.own, what: "receiver settings" }),
  refs: [],
};
