import { create } from "zustand";
import { ApiFailure, finish, get, patch, post } from "../api/client";
import type { FileEntry, JobEvent, PointingResult, Selection, SessionView, SkyContext } from "../api/types";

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
  tryDemo: () => Promise<void>;
  relink: (dataDir: string) => Promise<void>;
  restore: () => Promise<void>;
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
  const history = async (kind: "undo" | "redo") => {
    await guard(kind === "undo" ? "Undoing" : "Redoing", async () => {
      apply(await post<SessionView & { done: boolean }>(`/session/${kind}`));
      set({ pointing: [], pointingStale: true });
    });
    if (!getS().error) await getS().runPointing();
  };
  return {
    view: null, pointing: [], pointingStale: true, selectedId: null, step: "session", busy: null, error: null,
    setStep: (step) => set({ step }),
    select: (selectedId) => set({ selectedId }),
    clearError: () => set({ error: null }),
    // Pointing is cheap, and the sky needs it to place the beams, so it runs as soon as a session is open.
    newSession: async (body) => {
      await guard("Reading the recordings", async () => {
        apply(await post<SessionView>("/session/new", body));
        set({ pointing: [], pointingStale: true, selectedId: null, step: "files" });
      });
      if (!getS().error) await getS().runPointing();
    },
    openSession: async (path) => {
      await guard("Opening the session", async () => {
        apply(await post<SessionView>("/session/open", { path }));
        set({ pointing: [], pointingStale: true, selectedId: null, step: "files" });
      });
      if (!getS().error) await getS().runPointing();
    },
    /** Makes the artificial recordings (kept if they exist) and opens them as a session. */
    tryDemo: async () => {
      let folder = "";
      await guard("Making demo recordings", async () => { folder = (await finish<{ folder: string }>(await post<JobEvent>("/demo"))).folder; });
      if (folder) await getS().newSession({ data_dir: folder, name: "Demo" });
    },
    relink: (data_dir) => guard("Looking for the recordings", async () => {
      const v = await post<SessionView & { still_missing: string[] }>("/session/relink", { data_dir });
      apply(v);
      if (v.still_missing.length) set({ error: { message: `${v.still_missing.length} recordings are not in that folder`, detail: v.still_missing.join("\n") } });
    }),
    /** After a page reload the server still holds the session; pick it up again silently. */
    restore: async () => {
      if (getS().view) return;
      try { apply(await get<SessionView>("/session")); } catch { return; }
      set({ step: "files" });
      await getS().runPointing();
    },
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
    undo: () => history("undo"),
    redo: () => history("redo"),
    skyContext: (time) => get<SkyContext>(`/sky/context?time=${encodeURIComponent(time)}`),
  };
});
