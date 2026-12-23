import { useState } from "react";
import { useApp } from "../../store/app";
import { useProcess } from "../../store/process";
import { Calibration4d } from "./Calibration4d";
import { Line4e } from "./Line4e";
import { Masks4c } from "./Masks4c";
import { Rfi4b } from "./Rfi4b";
import { Spectra4a } from "./Spectra4a";

const TABS = [["a", "FFT"], ["b", "Interference"], ["c", "Masks"], ["d", "Calibration"], ["e", "Hydrogen line"]] as const;

export function Step4Processing() {
  const view = useApp((s) => s.view);
  const { running, runAll } = useProcess();
  const [tab, setTab] = useState<(typeof TABS)[number][0]>("a");
  if (!view) return null;
  return (
    <>
      <header className="head"><div><h2>Spectra</h2><p>From raw IQ samples to the calibrated hydrogen line.{view.stale.includes("spectra") ? " Settings changed since the last run." : ""}</p></div>
        <button className="primary" disabled={!!running} onClick={() => runAll()}>{running ? "Running" : "Run everything"}</button></header>
      <nav className="tabs" aria-label="processing stages">
        {TABS.map(([id, label]) => <button key={id} className={tab === id ? "on" : undefined} aria-current={tab === id ? "step" : undefined} onClick={() => setTab(id)}>{label}</button>)}
      </nav>
      {tab === "a" && <Spectra4a />}
      {tab === "b" && <Rfi4b />}
      {tab === "c" && <Masks4c />}
      {tab === "d" && <Calibration4d />}
      {tab === "e" && <Line4e />}
    </>
  );
}
