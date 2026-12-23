import { Component, Suspense, useEffect, useRef, useState, type ReactNode } from "react";
import { Icon } from "../components/Icon";
import { lb } from "../components/names";
import { useApp } from "../store/app";
import { useLearn } from "../store/learn";
import { useProcess } from "../store/process";
import { hasWebGL } from "./backdrops/webgl";
import { CHAPTERS } from "./chapters";
import { useNumbers, type Numbers } from "./numbers";
import type { Chapter, Params } from "./parts";
import { prefersStill, usePlayer } from "./player";
import { REFS } from "./references";
import { captionIndex, clock, stillFrames } from "./timeline";
import "./lesson.css";

/** A failing three.js layer must not take the lesson down; the drawing in front of it still explains the point. */
class Quiet extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() { return this.state.failed ? null : this.props.children; }
}

export function Lesson() {
  const { chapter, open } = useLearn();
  const n = useNumbers();
  const index = Math.max(0, CHAPTERS.findIndex((c) => c.id === chapter));
  return <ChapterView key={CHAPTERS[index].id} index={index} n={n} go={(i) => open(CHAPTERS[i].id)} />;
}

export function ChapterView({ index, n, go }: { index: number; n: Numbers; go: (i: number) => void }) {
  const c = CHAPTERS[index];
  const [still] = useState(prefersStill);
  const frames = stillFrames(c.captions, c.duration);
  const { t, playing, speed, quality, setSpeed, seek, setPlaying } = usePlayer(c.duration, !still);
  const [p, setP] = useState<Params>({});
  useEffect(() => { if (still) seek(frames[0]); }, []);
  const play = (from?: number) => {                 // the timeline takes the sliders back
    setP((q) => Object.fromEntries(Object.entries(q).filter(([k]) => !c.auto?.includes(k))));
    if (from !== undefined) seek(from); else if (t >= c.duration) seek(0);
    if (!still) setPlaying(true); else if (from !== undefined) seek(from + 2);
  };
  const set = (q: Params, at?: number) => { setP((old) => ({ ...old, ...q })); if (Object.keys(q).some((k) => c.auto?.includes(k))) setPlaying(false); if (at !== undefined) seek(at); };
  const cap = captionIndex(c.captions, t);
  const toggle = () => (playing ? setPlaying(false) : play());
  const keys = useRef(toggle); keys.current = toggle;
  useEffect(() => {
    const f = (e: KeyboardEvent) => { if (e.code !== "Space" || still || (e.target as HTMLElement).closest?.("button, input, select, summary, a, [role=dialog]")) return; e.preventDefault(); keys.current(); };
    window.addEventListener("keydown", f); return () => window.removeEventListener("keydown", f);
  }, [still]);
  const scene = { t, n, p, playing };
  return (
    <main className="lesson" aria-label="The 21 cm line, a lesson">
      {c.Backdrop && hasWebGL() && c.id === "hydrogen" && <Quiet><Suspense fallback={null}><c.Backdrop {...scene} quality={quality} /></Suspense></Quiet>}
      <div className="theatre"><div className="screen">
        {c.Backdrop && hasWebGL() && c.id !== "hydrogen" && <Quiet><Suspense fallback={null}><c.Backdrop {...scene} quality={quality} /></Suspense></Quiet>}
        <c.Scene {...scene} />
      </div></div>
      <div className="deck">
        <p className="caption" aria-live={playing ? "off" : "polite"}>{c.captions[cap].text}</p>
        <div className="knobs">{c.Controls && <c.Controls {...scene} set={set} play={play} />}</div>
        <div className="transport">
          {still
            ? <><button className="icon" aria-label="Previous frame" disabled={cap === 0} onClick={() => seek(frames[cap - 1])}><Icon name="left" /></button><span className="mono clock">{cap + 1} / {frames.length}</span>
              <button className="icon" aria-label="Next frame" disabled={cap === frames.length - 1} onClick={() => seek(frames[cap + 1])}><Icon name="right" /></button></>
            : <><button className="icon play" onClick={toggle} aria-label={playing ? "Pause" : t >= c.duration ? "Play again" : "Play"}><Icon name={playing ? "pause" : "play"} /></button><span className="mono clock">{clock(t)} / {clock(c.duration)}</span></>}
          <div className="reel">
            <input type="range" min={0} max={c.duration} step={0.05} value={t} aria-label="Position in the animation" aria-valuetext={`${clock(t)} of ${clock(c.duration)}`} style={{ ["--p" as string]: `${(100 * t) / c.duration}%` }} onChange={(e) => { setPlaying(false); seek(Number(e.target.value)); }} />
            {c.captions.slice(1).map((m) => <i key={m.t} style={{ left: `${(100 * m.t) / c.duration}%` }} />)}
          </div>
          {!still && <div className="seg" role="group" aria-label="Speed">{[0.5, 1, 2].map((s) => <button key={s} aria-pressed={speed === s} className={speed === s ? "on" : undefined} onClick={() => setSpeed(s)}>{s}×</button>)}</div>}
        </div>
      </div>
      <Reading c={c} n={n} index={index} go={go} seek={(x) => { setPlaying(false); seek(x); }} />
    </main>
  );
}

function Reading({ c, n, index, go, seek }: { c: Chapter; n: Numbers; index: number; go: (i: number) => void; seek: (t: number) => void }) {
  const { view, setStep, pointing, selectedId, select } = useApp();
  const use = c.uses?.(n), sky = pointing.filter((x) => x.role === "sky"), next = CHAPTERS[index + 1];
  const follow = () => { if (c.link.tab) useProcess.getState().setTab(c.link.tab); setStep(c.link.step); };
  return (
    <aside className="reading glass">
      <nav className="chapters" aria-label="chapters">{CHAPTERS.map((x, i) => <button key={x.id} className={i === index ? "on" : undefined} aria-current={i === index ? "page" : undefined} title={x.title} aria-label={`Chapter ${i + 1}: ${x.title}`} onClick={() => go(i)}>{i + 1}</button>)}</nav>
      <div className="prose" tabIndex={0} aria-label="Chapter text">
        <h2>{c.title}</h2>
        {use && <div className="uses">{use.own ? `Shows your ${use.what}.` : `Shows example values for the ${use.what}.`}
          {sky.length > 1 && use.own && use.perPointing !== false && <select aria-label="Pointing used in the lesson" value={sky.some((x) => x.file_id === selectedId) ? selectedId! : sky[0].file_id} onChange={(e) => select(e.target.value)}>{sky.map((x) => <option key={x.file_id} value={x.file_id}>{lb(x.summary.l_deg, x.summary.b_deg)}</option>)}</select>}</div>}
        {c.text(n).map((x, i) => <p key={i}>{x}</p>)}
        {c.deepDives.map((d) => <details key={d.title}><summary>Go deeper: {d.title}</summary><div>{d.body(n)}</div></details>)}
        <details><summary>Transcript</summary><ol className="transcript">{c.captions.map((x) => <li key={x.t}><button className="link mono" onClick={() => seek(x.t + 0.7)}>{clock(x.t)}</button>{x.text}</li>)}</ol></details>
        {c.refs.length > 0 && <details><summary>Sources</summary><ul className="refs">{c.refs.map((r) => <li key={r}>{REFS[r]}</li>)}</ul></details>}
      </div>
      <footer><button disabled={!view} title={view ? undefined : "Open a session first"} onClick={follow}>{c.link.label}</button>
        {next ? <button className="primary" onClick={() => go(index + 1)}>Next chapter</button> : <button className="primary" onClick={() => setStep(view ? "process" : "session")}>{view ? "See your spectra" : "Use your own data"}</button>}</footer>
    </aside>
  );
}
