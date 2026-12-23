import { useEffect, useState } from "react";
import { StepHeader } from "../../components/StepHeader";
import { useApp } from "../../store/app";
import { useProcess } from "../../store/process";
import { Calibration4d } from "./Calibration4d";
import { Line4e } from "./Line4e";
import { Masks4c } from "./Masks4c";
import { Rfi4b } from "./Rfi4b";
import { Spectra4a } from "./Spectra4a";

const TABS = [["a", "4a Spectra (FFT)"], ["b", "4b RFI"], ["c", "4c Masks and diagnostic"], ["d", "4d Calibration"], ["e", "4e Final H I line"]] as const;

export function Step4Processing() {
  const view = useApp((s) => s.view);
  const { jobs, running, error, clearError, runAll, listen } = useProcess();
  const [tab, setTab] = useState<(typeof TABS)[number][0]>("a");
  useEffect(() => listen(), []);
  if (!view) return <div className="muted">Create or open a session first.</div>;
  const active = Object.values(jobs).filter((j) => j.state === "running" || j.state === "queued");
  const stale = view.stale;
  return (
    <div>
      <StepHeader title="Processing" purpose="From raw IQ samples to the calibrated H I line.">
        {stale.includes("spectra") && <span className="pill warning">spectra stale</span>}
        <button className="primary" disabled={!!running} onClick={() => runAll()}>Run 4a to 4e</button>
      </StepHeader>
      {active.map((j) => (
        <div key={j.id} className="card" style={{ marginBottom: 8 }}>
          <div className="row" style={{ justifyContent: "space-between" }}><span>{j.step}: {j.message}</span><span className="mono">{Math.round(100 * j.progress)} %</span></div>
          <progress value={j.progress} max={1} style={{ width: "100%" }} />
        </div>))}
      {error && <div className="card" style={{ borderColor: "var(--error)", marginBottom: 12 }}><b>{error.message}</b> <button onClick={clearError}>dismiss</button>{error.detail && <pre className="err">{error.detail}</pre>}</div>}
      <nav className="row" style={{ marginBottom: 12 }} aria-label="processing sub-steps">
        {TABS.map(([id, label]) => <button key={id} className={tab === id ? "primary" : undefined} onClick={() => setTab(id)}>{label}</button>)}
      </nav>
      {tab === "a" && <Spectra4a />}
      {tab === "b" && <Rfi4b />}
      {tab === "c" && <Masks4c />}
      {tab === "d" && <Calibration4d />}
      {tab === "e" && <Line4e />}
    </div>
  );
}
