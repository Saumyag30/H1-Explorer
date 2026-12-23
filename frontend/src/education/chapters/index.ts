import type { Chapter } from "../parts";
import { column } from "./column";
import { curve } from "./curve";
import { doppler } from "./doppler";
import { galaxy } from "./galaxy";
import { history } from "./history";
import { hydrogen } from "./hydrogen";
import { receiver } from "./receiver";
import { spinflip } from "./spinflip";

export const CHAPTERS: Chapter[] = [hydrogen, spinflip, column, doppler, galaxy, receiver, curve, history];
