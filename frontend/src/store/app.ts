import { create } from "zustand";
import { ApiFailure, get, patch, post } from "../api/client";
import type { FileEntry, PointingResult, Selection, SessionView, SkyContext } from "../api/types";

export type StepId = "session" | "files" | "pointing" | "learn" | "process" | "rotation" | "export";

interface AppState {
  view: SessionView | null;
  pointing: PointingResult[];
  pointingStale: boolean;
  selectedId: string | null;
  step: StepId;
  busy: string | null;
  error: { message: string; detail: string | null } | null;
  setStep: (s: StepId) => void;
  select: (id: string | null) => void;
  clearError: () => void;
  newSession: (body: Record<string, unknown>) => Promise<void>;
  openSession: (path: string) => Promise<void>;
  refresh: () => Promise<void>;
  patchFile: (id: string, body: Record<string, unknown>) => Promise<void>;
  patchSettings: (step: string, values: Record<string, unknown>) => Promise<void>;
  runPointing: () => Promise<void>;
  undo: () => Promise<void>;
  redo: () => Promise<void>;
  skyContext: (time: string) => Promise<SkyContext>;
}

function fail(e: unknown): { message: string; detail: string | null } {
  if (e instanceof ApiFailure) return { message: e.body.message, detail: e.body.detail };
  return { message: String(e), detail: null };
}

export const useApp = create<AppState>((set, getS) => {
  const guard = async (label: string, fn: () => Promise<void>) => {
    set({ busy: label, error: null });
    try { await fn(); } catch (e) { set({ error: fail(e) }); } finally { set({ busy: null }); }
  };
  const apply = (v: SessionView) => set({ view: v });
  return {
    view: null, pointing: [], pointingStale: true, selectedId: null, step: "session", busy: null, error: null,
    setStep: (step) => set({ step }),
    select: (selectedId) => set({ selectedId }),
    clearError: () => set({ error: null }),
    newSession: (body) => guard("Scanning files", async () => {
      const v = await post<SessionView>("/session/new", body);
      apply(v);
      set({ pointing: [], pointingStale: true, selectedId: null, step: "files" });
    }),
    openSession: (path) => guard("Opening session", async () => {
      apply(await post<SessionView>("/session/open", { path }));
      set({ pointing: [], pointingStale: true, step: "files" });
    }),
    refresh: () => guard("Loading", async () => apply(await get<SessionView>("/session"))),
    patchFile: (id, body) => guard("Saving", async () => {
      await patch<{ file: FileEntry; selection: Selection }>(`/files/${id}`, body);
      apply(await get<SessionView>("/session"));
      set({ pointing: getS().pointing.filter((p) => p.file_id !== id), pointingStale: true });
    }),
    patchSettings: (step, values) => guard("Saving", async () => {
      await patch(`/session/settings/${step}`, values);
      apply(await get<SessionView>("/session"));
      if (step === "pointing") set({ pointingStale: true });
    }),
    runPointing: () => guard("Computing pointing", async () => {
      await post("/pointing/run");
      const r = await get<{ results: PointingResult[]; stale: boolean }>("/pointing");
      set({ pointing: r.results, pointingStale: r.stale });
      if (!getS().selectedId && r.results.length) set({ selectedId: r.results[0].file_id });
    }),
    undo: () => guard("Undo", async () => { const v = await post<SessionView & { done: boolean }>("/session/undo"); apply(v); set({ pointing: [], pointingStale: true }); }),
    redo: () => guard("Redo", async () => { const v = await post<SessionView & { done: boolean }>("/session/redo"); apply(v); set({ pointing: [], pointingStale: true }); }),
    skyContext: (time) => get<SkyContext>(`/sky/context?time=${encodeURIComponent(time)}`),
  };
});
