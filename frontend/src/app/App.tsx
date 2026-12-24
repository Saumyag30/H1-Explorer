import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import { post } from "../api/client";
import { FlagList } from "../components/FlagList";
import { Icon } from "../components/Icon";
import { Popup } from "../components/Popup";
import { useApp, type StepId } from "../store/app";
import { useProcess } from "../store/process";
import { useSky } from "../store/sky";
import { SkyStage } from "../sky/SkyStage";
import { Step0Session } from "../steps/Step0Session";
import { Step1Observations } from "../steps/Step1Observations";
import { Step2Pointing } from "../steps/Step2Pointing";
import { Step4Processing } from "../steps/process/Step4Processing";
import { Step5Rotation } from "../steps/rotation/Step5Rotation";
import { Step6Export } from "../steps/export/Step6Export";
import { PointingStrip } from "./PointingStrip";
import { SkyBar } from "./SkyBar";

const Lesson = lazy(() => import("../education/Lesson").then((m) => ({ default: m.Lesson })));

const STEPS: { id: StepId; label: string; ready: boolean; note?: string }[] = [
  { id: "session", label: "Session", ready: true },
  { id: "files", label: "Recordings", ready: true },
  { id: "pointing", label: "Sky", ready: true },
  { id: "learn", label: "21 cm line", ready: true },
  { id: "process", label: "Spectra", ready: true },
  { id: "rotation", label: "Rotation", ready: true },
  { id: "export", label: "Export", ready: true },
];

/** Steps that work without an open session. */
const FREE = new Set<StepId>(["session", "learn"]);

/** Panel widths in px; the sky centres itself in what is left. */
const DOCK = 96, HIDDEN = 24;
export function panelWidth(step: StepId, w: number): number {
  if (step === "pointing") return Math.min(420, w - DOCK - 24);
  if (step === "files" || step === "export") return Math.min(780, w * 0.56);
  if (step === "process" || step === "rotation") return Math.min(1240, w * 0.68);
  return 0;
}

export function App() {
  const { step, setStep, view, busy, error, clearError, undo, redo, selectedId, pointing, restore } = useApp();
  const proc = useProcess();
  const { flyTo, set, mode } = useSky();
  const [open, setOpen] = useState(true);
  const [flagsOpen, setFlagsOpen] = useState(false);
  const [w, setW] = useState(window.innerWidth);
  useEffect(() => { const f = () => setW(window.innerWidth); window.addEventListener("resize", f); return () => window.removeEventListener("resize", f); }, []);
  useEffect(() => { void restore(); return proc.listen(); }, []);

  const home = step === "session";
  const pw = home ? 0 : panelWidth(step, w);
  useEffect(() => {
    set({ insets: home ? { left: 0, right: 0, top: 0, bottom: 0 } : { left: DOCK, right: open ? pw + 32 : HIDDEN, top: 72, bottom: 132 } });
  }, [home, open, pw]);
  const sel = pointing.find((p) => p.file_id === selectedId);
  useEffect(() => { if (sel && !home) flyTo(sel.summary.l_deg, sel.summary.b_deg, step === "process" || step === "rotation" ? 78 : 58); }, [sel?.file_id, sel?.summary.l_deg, sel?.summary.b_deg, home, step]);
  useEffect(() => { set({ landmark: null }); }, [step, selectedId]);
  useEffect(() => { if (home && mode === "flat") set({ mode: "dome" }); }, [home]);

  const flags = useMemo(() => [...(view?.session.settings.observations?.flags ?? []), ...(view?.session.files ?? []).flatMap((f) => f.flags), ...pointing.flatMap((p) => p.flags)], [view, pointing]);
  const count = (l: string) => flags.filter((f) => f.level === l).length;
  const worst = count("error") ? "error" : count("warning") ? "warning" : "info";
  const jobs = Object.values(proc.jobs).filter((j) => j.state === "running" || j.state === "queued");
  const err = error ?? proc.error;

  return (
    <div className={`app step-${step}`}>
      <SkyStage drift={home} />
      <header className="topbar">
        <button className="wordmark" onClick={() => setStep("session")}>H1 Explorer</button>
        {view && !home && <span className="where" title={view.session.data_dir}>{view.session.settings.session?.name}</span>}
        <span className="gap" />
        {view && <div className="glass tools">
          <button className={`flagbtn ${worst}`} onClick={() => setFlagsOpen(true)} aria-label={`${flags.length} flags`}><Icon name="flag" /><span>{count("error") + count("warning") ? `${count("error") + count("warning")} to check` : `${flags.length} notes`}</span></button>
          <button className="icon" disabled={!!busy} onClick={undo} title="Undo" aria-label="Undo"><Icon name="undo" /></button>
          <button className="icon" disabled={!!busy} onClick={redo} title="Redo" aria-label="Redo"><Icon name="redo" /></button>
        </div>}
      </header>
      <nav className="dock glass" aria-label="steps">
        {STEPS.map((s) => (
          <button key={s.id} className={step === s.id ? "on" : undefined} aria-current={step === s.id ? "step" : undefined} disabled={!s.ready || (!FREE.has(s.id) && !view)}
            title={s.note ?? (!FREE.has(s.id) && !view ? "Open a session first" : undefined)} onClick={() => { setStep(s.id); setOpen(true); }}>
            <Icon name={s.id} size={24} /><span>{s.label}</span></button>))}
      </nav>

      {home ? <main className="home"><Step0Session /></main> : step === "learn" ? <Suspense fallback={null}><Lesson /></Suspense> : <>
        {open
          ? <main className="panel glass" style={{ width: pw }} key={step}>
              <button className="icon hide" onClick={() => setOpen(false)} title="Hide the panel and see the whole sky" aria-label="Hide panel"><Icon name="hide" /></button>
              {step === "files" && <Step1Observations />}
              {step === "pointing" && <Step2Pointing />}
              {step === "process" && <Step4Processing />}
              {step === "rotation" && <Step5Rotation />}
              {step === "export" && <Step6Export />}
            </main>
          : <button className="reopen glass" onClick={() => setOpen(true)}><Icon name="show" />Show panel</button>}
        <div className="under" style={{ left: DOCK + 16, right: open ? pw + 32 : HIDDEN }}><PointingStrip width={open ? pw : 0} /><SkyBar /></div>
      </>}

      <div className="toasts" aria-live="polite">
        {busy && <div className="toast glass">{busy}</div>}
        {jobs.map((j) => <div key={j.id} className="toast glass job">
          <div><span>{j.message || j.step}</span><b className="mono">{Math.round(100 * j.progress)} %</b><button onClick={() => void post(`/jobs/${j.id}/cancel`)}>Cancel</button></div>
          <progress value={j.progress} max={1} /></div>)}
        {!jobs.length && proc.running && <div className="toast glass">{proc.running}</div>}
        {err && <div className="toast glass bad" role="alert"><div><b>{err.message}</b><button onClick={() => { clearError(); proc.clearError(); }}>Dismiss</button></div>{err.detail && <pre className="err">{err.detail}</pre>}</div>}
      </div>
      {flagsOpen && <Popup title="Flags in this session" width={620} onClose={() => setFlagsOpen(false)}><FlagList flags={flags} empty="Nothing to check." onShow={() => setFlagsOpen(false)} /></Popup>}
    </div>
  );
}
