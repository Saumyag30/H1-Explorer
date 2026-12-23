import type { ReactNode } from "react";
import { useLearn } from "../store/learn";

/** Link from a step into a chapter of the 21 cm lesson (spec 10 step 3). */
export const LessonLink = ({ chapter, children }: { chapter: string; children: ReactNode }) => <p className="lessonlink"><button className="link" onClick={() => useLearn.getState().open(chapter)}>{children}</button></p>;
