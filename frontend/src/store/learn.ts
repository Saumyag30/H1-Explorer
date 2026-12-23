import { create } from "zustand";
import { useApp } from "./app";

interface LearnState { chapter: string; open: (chapter: string) => void }

/** Which chapter of the lesson is open. `open` also switches to the lesson, so any step can link into it. */
export const useLearn = create<LearnState>((set) => ({
  chapter: "hydrogen",
  open: (chapter) => { set({ chapter }); useApp.getState().setStep("learn"); },
}));
