import { create } from "zustand";
import { ApiFailure, get, post } from "../api/client";
import type { LineView, ReferenceCurve, RotationMethod, RotationView } from "../api/types";

interface RotationState {
  methods: RotationMethod[]; curves: ReferenceCurve[];
  method: string | null;               // null until the pointings are known, then the method that fits most of them
  session: string | null;              // workspace the method and ticks belong to
  left: Record<string, boolean>;       // pointings the user unticked
  lines: Record<string, LineView>; loaded: boolean;
  result: RotationView | null; error: string | null; busy: boolean;
  load: (ids: string[]) => Promise<void>;
  run: (ids: string[]) => Promise<void>;
  /** Start on another session with what it was last run with (null: choose afresh). */
  adopt: (session: string, method: string | null, left: string[]) => void;
  setMethod: (m: string) => void;
  toggle: (ids: string[], on: boolean) => void;
}

const text = (e: unknown) => (e instanceof ApiFailure ? e.body.message : String(e));
let loadNo = 0, runNo = 0;             // only the newest answer counts

export const useRotation = create<RotationState>((set, getS) => ({
  methods: [], curves: [], method: null, session: null, left: {}, lines: {}, loaded: false, result: null, error: null, busy: false,
  load: async (ids) => {
    const no = ++loadNo;
    set({ loaded: false });
    try {
      if (!getS().methods.length) { const m = await get<{ methods: RotationMethod[]; curves: ReferenceCurve[] }>("/rotation/methods"); set(m); }
      const got = await Promise.allSettled(ids.map((id) => get<LineView>(`/line/${id}`)));
      if (no !== loadNo) return;
      const lines: Record<string, LineView> = {};
      got.forEach((r, i) => { if (r.status === "fulfilled") lines[ids[i]] = r.value; });
      set({ lines, loaded: true, error: null });
    } catch (e) { if (no === loadNo) set({ loaded: true, error: text(e) }); }
  },
  run: async (ids) => {
    const no = ++runNo, method = getS().method;
    if (!method || !ids.length) { set({ result: null, busy: false }); return; }
    set({ busy: true });
    try {
      const result = await post<RotationView>("/rotation/run", { method, file_ids: ids });
      if (no === runNo) set({ result, error: null, busy: false });
    } catch (e) { if (no === runNo) set({ result: null, error: text(e), busy: false }); }
  },
  adopt: (session, method, ids) => set({ session, method, left: Object.fromEntries(ids.map((i) => [i, true])), result: null }),
  setMethod: (method) => set({ method }),
  toggle: (ids, on) => set((s) => ({ left: { ...s.left, ...Object.fromEntries(ids.map((i) => [i, !on])) } })),
}));
