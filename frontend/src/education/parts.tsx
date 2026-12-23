import katex from "katex";
import "katex/dist/katex.min.css";
import { useMemo, type ComponentType, type ReactNode } from "react";
import type { StepId } from "../store/app";
import type { Numbers } from "./numbers";
import type { RefKey } from "./references";
import type { Caption } from "./timeline";

export type Params = Record<string, number | string | undefined>;
export interface SceneProps { t: number; n: Numbers; p: Params; playing: boolean }
export interface ControlProps extends SceneProps { set: (p: Params, seek?: number) => void; play: (from: number) => void }
export interface DataLink { label: string; step: StepId; tab?: string }
export interface Chapter {
  id: string; title: string; duration: number;
  captions: Caption[];
  Scene: ComponentType<SceneProps>;
  Backdrop?: ComponentType<SceneProps & { quality: number }>;   // three.js layer behind the scene
  Controls?: ComponentType<ControlProps>;
  auto?: string[];                        // parameters the timeline drives again once Play is pressed
  text: (n: Numbers) => ReactNode[];
  deepDives: { title: string; body: (n: Numbers) => ReactNode }[];
  link: DataLink;
  refs: RefKey[];
  uses?: (n: Numbers) => { own: boolean; what: string; perPointing?: boolean };       // which numbers of the session the chapter shows
}

export function Tex({ children, block = false }: { children: string; block?: boolean }) {
  const html = useMemo(() => katex.renderToString(children, { displayMode: block, throwOnError: true }), [children, block]);
  return block ? <div className="tex" dangerouslySetInnerHTML={{ __html: html }} /> : <span dangerouslySetInnerHTML={{ __html: html }} />;
}

export const Svg = ({ children, label }: { children: ReactNode; label: string }) => <svg className="scene" viewBox="0 0 1000 620" role="img" aria-label={label}>{children}</svg>;

export function Arrow({ x1, y1, x2, y2, color = "currentColor", width = 3, head = 11 }: { x1: number; y1: number; x2: number; y2: number; color?: string; width?: number; head?: number }) {
  const len = Math.hypot(x2 - x1, y2 - y1);
  if (len < 1) return null;
  const ux = (x2 - x1) / len, uy = (y2 - y1) / len, h = Math.min(head, len * 0.7), bx = x2 - ux * h, by = y2 - uy * h;
  return <g stroke={color} fill={color} strokeWidth={width} strokeLinecap="round"><line x1={x1} y1={y1} x2={bx} y2={by} /><path strokeWidth={1} d={`M${x2} ${y2}L${bx - uy * h * 0.5} ${by + ux * h * 0.5}L${bx + uy * h * 0.5} ${by - ux * h * 0.5}Z`} /></g>;
}

export const pathOf = (xs: number[], ys: number[]) => xs.map((x, i) => `${i ? "L" : "M"}${x.toFixed(1)} ${ys[i].toFixed(1)}`).join("");
/** 10^e in SVG text. */
export const Pow = ({ e }: { e: number }) => <>10<tspan dy="-0.45em" fontSize="0.7em">{e}</tspan><tspan dy="0.32em"> </tspan></>;
export const NEAR = "#6aa5ff", FAR = "#ff7d5c", GOLD = "#ffe2b8", CYAN = "#7fe9ff";
export const Tag = ({ own, x, y, anchor = "start" }: { own: boolean; x: number; y: number; anchor?: "start" | "end" | "middle" }) => <text className="s dim" x={x} y={y} textAnchor={anchor}>{own ? "from your session" : "example values"}</text>;
