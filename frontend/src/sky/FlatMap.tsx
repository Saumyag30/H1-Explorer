import { useEffect, useRef, useState } from "react";
import { COLOURS, REGIONS, pickBeam, type Beam } from "./beams";
import { hammerAitoff, inverseHammerAitoff, splitAtWrap } from "./projection";
import { sampleLB } from "./textures";

const XR = 2 * Math.SQRT2;

export function FlatMap({ beams, selectedId, onSelect, images = [] }: { beams: Beam[]; selectedId: string | null; onSelect: (id: string | null) => void; images?: { data: ImageData; opacity: number }[] }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const [hover, setHover] = useState<{ l: number; b: number } | null>(null);
  const W = 900, H = 450;
  const toPx = (p: { x: number; y: number }) => [W / 2 + (p.x * W) / (2 * XR), H / 2 - (p.y * H) / (2 * Math.SQRT2)] as const;

  useEffect(() => {
    const c = ref.current!, g = c.getContext("2d")!;
    const dpr = window.devicePixelRatio || 1;
    c.width = W * dpr; c.height = H * dpr; g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.fillStyle = "#05070c"; g.fillRect(0, 0, W, H);
    if (images.length) {            // inverse Hammer-Aitoff for every pixel, then the same texture lookup the sphere uses
      const bg = g.createImageData(W * dpr, H * dpr);
      for (let py = 0; py < bg.height; py++) for (let px = 0; px < bg.width; px++) {
        const p = inverseHammerAitoff(((px + 0.5) / bg.width - 0.5) * 2 * XR, (0.5 - (py + 0.5) / bg.height) * 2 * Math.SQRT2);
        if (!p) continue;
        let r = 0, gg = 0, bb = 0;
        for (const im of images) { const c = sampleLB(im.data, p.l, p.b); r += c[0] * im.opacity; gg += c[1] * im.opacity; bb += c[2] * im.opacity; }
        const o = 4 * (py * bg.width + px);
        bg.data[o] = Math.min(255, r * 0.85); bg.data[o + 1] = Math.min(255, gg * 0.85); bg.data[o + 2] = Math.min(255, bb * 0.85); bg.data[o + 3] = 255;
      }
      g.setTransform(1, 0, 0, 1, 0, 0); g.putImageData(bg, 0, 0); g.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    const path = (segs: { x: number; y: number }[][], close = false) => {
      g.beginPath();
      for (const s of segs) s.forEach((p, i) => { const [x, y] = toPx(p); i ? g.lineTo(x, y) : g.moveTo(x, y); });
      if (close) g.closePath();
    };
    const line = (ls: number[], bs: number[], colour: string, w: number, dash: number[] = []) => {
      g.strokeStyle = colour; g.lineWidth = w; g.setLineDash(dash); path(splitAtWrap(ls, bs, false)); g.stroke(); g.setLineDash([]);
    };
    const steps = (a: number, b: number, n: number) => Array.from({ length: n + 1 }, (_, i) => a + ((b - a) * i) / n);
    // outline and grid; meridians stop just short of l = 180 so they do not wrap across the map
    g.strokeStyle = COLOURS.grid; g.lineWidth = 2; g.beginPath(); g.ellipse(W / 2, H / 2, W / 2 - 1, H / 2 - 1, 0, 0, 2 * Math.PI); g.stroke();
    for (let l = 30; l < 180; l += 30) for (const s of [l, 360 - l]) line(steps(s, s, 60), steps(-90, 90, 60), COLOURS.grid, 1);
    line(steps(0, 0, 60), steps(-90, 90, 60), COLOURS.grid, 1);
    for (let b = -75; b <= 75; b += 15) line(steps(180.001, 539.999, 180), steps(b, b, 180), COLOURS.grid, 1);
    line(steps(180.001, 539.999, 360), steps(0, 0, 360), COLOURS.plane, 2);
    g.fillStyle = COLOURS.plane; g.font = "15px sans-serif";
    for (const r of REGIONS) { const [x, y] = toPx(hammerAitoff(r.l, r.b)); g.fillRect(x - 2, y - 2, 4, 4); g.fillText(r.name, x + 5, y - 5); }
    for (const b of beams) {
      const sel = b.id === selectedId;
      const colour = sel ? COLOURS.selected : b.role === "cold" ? COLOURS.cold : COLOURS.sky;
      const segs = splitAtWrap(b.ringL, b.ringB, true);
      g.strokeStyle = colour; g.lineWidth = sel ? 3 : 1.5; path(segs); g.stroke();
      if (segs.length === 1) { g.globalAlpha = sel ? 0.3 : 0.18; g.fillStyle = colour; path(segs, true); g.fill(); g.globalAlpha = 1; }
      if (b.trackL) line(b.trackL, b.trackB!, colour, 1, [4, 3]);
      const [x, y] = toPx(hammerAitoff(b.l, b.b));
      g.fillStyle = colour; g.beginPath(); g.arc(x, y, 3, 0, 7); g.fill();
      if (sel) { g.font = "bold 18px sans-serif"; g.fillText(b.label, x + 10, y - 12); }
    }
  }, [beams, selectedId, images]);

  const lbAt = (e: React.MouseEvent) => {
    const r = ref.current!.getBoundingClientRect();
    const x = (((e.clientX - r.left) / r.width) * W - W / 2) * (2 * XR) / W;
    const y = -(((e.clientY - r.top) / r.height) * H - H / 2) * (2 * Math.SQRT2) / H;
    return inverseHammerAitoff(x, y);
  };
  return (
    <div style={{ position: "relative" }}>
      <canvas ref={ref} style={{ width: "100%", aspectRatio: "2 / 1", borderRadius: 8, display: "block" }}
        onMouseMove={(e) => setHover(lbAt(e))} onMouseLeave={() => setHover(null)}
        onClick={(e) => { const p = lbAt(e); onSelect(p ? pickBeam(beams, p.l, p.b) : null); }} />
      <div className="muted" style={{ position: "absolute", left: 8, bottom: 6, fontSize: 12 }}>
        Hammer-Aitoff, l = 0 at the centre, l increases to the left {hover && `· l ${hover.l.toFixed(1)}, b ${hover.b.toFixed(1)}`}
      </div>
    </div>
  );
}
