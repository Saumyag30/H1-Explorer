import type { RotationDetail, RotationPoint } from "../../api/types";
import { topDown } from "./curve";

const HALF = 15;      // kpc shown on each side of the Galactic centre
const at = (p: { x: number; y: number }) => ({ cx: p.x, cy: -p.y });

/** Top-down Milky Way: where the line of sight meets the gas that sets this point. */
export function Geometry({ l, r0, beam, points, detail, tangent }: { l: number; r0: number; beam: number; points: RotationPoint[]; detail?: RotationDetail; tangent: boolean }) {
  const sun = topDown(0, 0, r0), far = 40;
  const ray = (a: number) => { const p = topDown(a, far, r0); return `${p.x},${-p.y}`; };
  const tp = topDown(l, r0 * Math.cos((l * Math.PI) / 180), r0);
  const used = (detail?.objects ?? []).filter((o) => o.component !== null);
  return (
    <figure className="geometry">
      <svg viewBox={`${-HALF} ${-HALF} ${2 * HALF} ${2 * HALF}`} role="img" aria-label={`View from above the Galaxy with the line of sight at l = ${l.toFixed(1)} degrees`}>
        {[4, 8, 12].map((r) => <circle key={r} r={r} className="ring" />)}
        <circle r={r0} className="solar" />
        <polygon className="beamcone" points={`${sun.x},${-sun.y} ${ray(l - beam / 2)} ${ray(l + beam / 2)}`} />
        <polyline className="los" points={`${sun.x},${-sun.y} ${ray(l)}`} />
        {points.map((p, i) => <circle key={i} r={p.r_kpc} className="orbit" />)}
        {tangent && points.length > 0 && <><line className="radius" x1={0} y1={0} x2={tp.x} y2={-tp.y} /><circle {...at(tp)} r={0.38} className="target" /></>}
        {used.map((o, i) => <circle key={i} {...at(topDown(o.l_deg, o.d_kpc * Math.cos((o.b_deg * Math.PI) / 180), r0))} r={0.24} className={o.kind}><title>{`${o.name}: ${o.d_kpc.toFixed(1)} kpc`}</title></circle>)}
        <circle r={0.3} className="centre" /><text x={0.6} y={-0.5}>Galactic centre</text>
        <circle {...at(sun)} r={0.34} className="sun" /><text x={0.6} y={r0 + 1.2}>Sun</text>
        <path className="spin" d="M -3.4 -12.2 A 12.6 12.6 0 0 1 3.4 -12.2 m -1 -.75 l 1 .75 l -1.05 .65" />
      </svg>
      <figcaption>Seen from above the north Galactic pole; the disk turns clockwise. {tangent ? "The dot is the tangent point, where the gas moves straight along your line of sight." : "The dots are the catalogue objects that give the distance."}</figcaption>
    </figure>
  );
}
