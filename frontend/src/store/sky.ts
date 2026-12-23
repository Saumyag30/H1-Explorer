import { create } from "zustand";

/** View state of the full-page sky. The camera itself lives in SkyStage; this holds what the panels need to steer and read it. */
export interface Insets { left: number; right: number; top: number; bottom: number }
export interface CamGoal { l: number; b: number; fov: number }

interface SkyState {
  mode: "dome" | "flat";
  mix: number;                 // 0 = optical only, 1 = H I only
  image: boolean; grid: boolean; labels: boolean;
  landmark: string | null;     // name of the open landmark pop-up
  goal: CamGoal & { seq: number };
  readout: CamGoal;
  insets: Insets;              // page area covered by panels, so a pointing is centred in the part that is visible
  set: (p: Partial<Pick<SkyState, "mode" | "mix" | "image" | "grid" | "labels" | "landmark" | "insets" | "readout">>) => void;
  flyTo: (l: number, b: number, fov?: number) => void;
}

export const HOME_VIEW: CamGoal = { l: 0, b: 0, fov: 62 };

export const useSky = create<SkyState>((set) => ({
  mode: "dome", mix: 0, image: true, grid: true, labels: true, landmark: null,
  goal: { ...HOME_VIEW, seq: 0 }, readout: HOME_VIEW, insets: { left: 0, right: 0, top: 0, bottom: 0 },
  set: (p) => set(p),
  flyTo: (l, b, fov) => set((s) => ({ goal: { l, b, fov: fov ?? s.goal.fov, seq: s.goal.seq + 1 } })),
}));
