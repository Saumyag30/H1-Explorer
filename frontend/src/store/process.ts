import { create } from "zustand";
import { ApiFailure, finish, get, post, streamJobEvents } from "../api/client";
import type { JobEvent, SessionView } from "../api/types";
import { useApp } from "./app";

interface ProcessState {
  jobs: Record<string, JobEvent>;
  version: number;          // bumped when a result changes; plots refetch on it
  running: string | null;
  tab: string;               // open stage of the Spectra step
  setTab: (tab: string) => void;
  error: { message: string; detail: string | null } | null;
  listen: () => () => void;
  runSpectra: (fileIds?: string[]) => Promise<void>;
  runCalibration: () => Promise<void>;
  runLine: () => Promise<void>;
  runAll: () => Promise<void>;
  clearError: () => void;
}

const fail = (e: unknown) => (e instanceof ApiFailure ? { message: e.body.message, detail: e.body.detail } : { message: String(e), detail: null });

export const useProcess = create<ProcessState>((set, getS) => {
  const bump = () => {
    set((s) => ({ version: s.version + 1 }));
    void get<SessionView>("/session").then((view) => useApp.setState({ view })).catch(() => undefined);     // what is out of date changed too
  };
  const guard = async (label: string, fn: () => Promise<void>) => {
    set({ running: label, error: null });
    try { await fn(); } catch (e) { set({ error: fail(e) }); } finally { set({ running: null }); }
  };
  const spectra = async (ids?: string[]) => {
    const job = await post<JobEvent>("/spectra/run", ids ? { file_ids: ids } : {});
    await finish(job, (j) => set((s) => ({ jobs: { ...s.jobs, [j.id]: j } })));
    bump();
  };
  return {
    jobs: {}, version: 0, running: null, error: null, tab: "a",
    setTab: (tab) => set({ tab }),
    clearError: () => set({ error: null }),
    listen: () => streamJobEvents((ev) => set((s) => ({ jobs: { ...s.jobs, [ev.id]: ev } }))),
    runSpectra: (ids) => guard("Computing spectra", () => spectra(ids)),
    runCalibration: () => guard("Calibrating", async () => { await post("/calibration/run"); bump(); }),
    runLine: () => guard("Extracting the line", async () => { await post("/line/run"); bump(); }),
    runAll: () => guard("Running every stage", async () => {
      if (!useApp.getState().pointing.length || useApp.getState().pointingStale) await useApp.getState().runPointing();
      await spectra();
      await post("/calibration/run");
      await post("/line/run");
      bump();
    }),
  };
});
