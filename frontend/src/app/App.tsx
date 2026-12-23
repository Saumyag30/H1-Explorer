import { useApp, type StepId } from "../store/app";
import { Step0Session } from "../steps/Step0Session";
import { Step1Observations } from "../steps/Step1Observations";
import { Step2Pointing } from "../steps/Step2Pointing";
import { Step4Processing } from "../steps/process/Step4Processing";

const STEPS: { id: StepId; label: string; ready: boolean; note?: string }[] = [
  { id: "session", label: "0  Session", ready: true },
  { id: "files", label: "1  Observations", ready: true },
  { id: "pointing", label: "2  Pointing", ready: true },
  { id: "learn", label: "3  The 21 cm line", ready: false, note: "planned (milestone M4)" },
  { id: "process", label: "4  Processing", ready: true },
  { id: "rotation", label: "5  Rotation curve", ready: false, note: "planned (milestone M3)" },
  { id: "export", label: "6  Export", ready: false, note: "planned (milestone M5)" },
];

export function App() {
  const { step, setStep, view, busy, error, clearError, undo, redo, selectedId, pointing } = useApp();
  const flags = [...(view?.session.settings.observations?.flags ?? []), ...(view?.session.files ?? []).flatMap((f) => f.flags), ...pointing.flatMap((p) => p.flags)];
  const count = (l: string) => flags.filter((f) => f.level === l).length;
  const prov = pointing.find((p) => p.file_id === selectedId)?.provenance;
  return (
    <div className="layout">
      <div className="top">
        <b>H1 Explorer</b>
        <span className="muted">{view ? `${view.session.settings.session?.name} · ${view.session.data_dir}` : "no session"}</span>
        <span style={{ flex: 1 }} />
        <button disabled={!view || !!busy} onClick={undo}>Undo</button><button disabled={!view || !!busy} onClick={redo}>Redo</button>
      </div>
      <nav className="stepper" aria-label="steps">
        {STEPS.map((s) => (
          <button key={s.id} className={step === s.id ? "active" : undefined} disabled={!s.ready || (s.id !== "session" && !view)} title={s.note} onClick={() => setStep(s.id)}>
            {s.label}{!s.ready && <div className="muted" style={{ fontSize: 11 }}>{s.note}</div>}
          </button>
        ))}
      </nav>
      <main className="main">
        {error && step !== "session" && <div className="card" style={{ borderColor: "var(--error)", marginBottom: 12 }}><b>{error.message}</b> <button onClick={clearError}>dismiss</button>{error.detail && <pre className="err">{error.detail}</pre>}</div>}
        {step === "session" && <Step0Session />}
        {step === "files" && <Step1Observations />}
        {step === "pointing" && <Step2Pointing />}
        {step === "process" && <Step4Processing />}
      </main>
      <aside className="inspector">
        <h3>Session flags</h3>
        <div className="row" style={{ marginBottom: 8 }}><span className="pill error">{count("error")} errors</span><span className="pill warning">{count("warning")} warnings</span><span className="pill info">{count("info")} info</span></div>
        {prov && <details><summary>How was this computed?</summary>
          <div className="mono" style={{ fontSize: 12 }}><div>{prov.function}</div><div className="muted">app {prov.version}</div>
            <div>settings: {JSON.stringify(prov.settings)}</div><div>inputs: {JSON.stringify(prov.inputs)}</div><div>{prov.formula}</div><div>refs: {(prov.references ?? []).join(", ")}</div></div></details>}
      </aside>
      <div className="bottom"><span>{busy ?? "ready"}</span></div>
    </div>
  );
}
