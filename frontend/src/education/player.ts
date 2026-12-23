import { useCallback, useEffect, useRef, useState } from "react";
import { clamp } from "./timeline";

export const prefersStill = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
/** Share of the particles to draw: lowered when frames take longer than 20 ms, never raised again within a chapter (spec 12). */
export const nextQuality = (q: number, frameMs: number) => (frameMs > 20 ? Math.max(0.2, q * 0.75) : q);

/** Clock of one chapter: advances t while playing, at the chosen speed, and stops at the end. */
export function usePlayer(duration: number, autoplay: boolean) {
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(autoplay);
  const [speed, setSpeed] = useState(1);
  const [quality, setQuality] = useState(1);
  const now = useRef(0); now.current = t;
  useEffect(() => {
    if (!playing) return;
    let raf = 0, last = 0, n = 0, sum = 0;
    const tick = (ms: number) => {
      const dt = last ? ms - last : 0; last = ms;
      if (dt > 0 && dt < 250) { sum += dt; if (++n === 45) { const mean = sum / n; setQuality((q) => nextQuality(q, mean)); n = 0; sum = 0; } }
      const next = Math.min(duration, now.current + (Math.min(dt, 100) / 1000) * speed);
      now.current = next; setT(next);
      if (next >= duration) setPlaying(false); else raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing, speed, duration]);
  const seek = useCallback((x: number) => { now.current = clamp(x, 0, duration); setT(now.current); }, [duration]);
  return { t, playing, speed, quality, setSpeed, seek, setPlaying };
}
