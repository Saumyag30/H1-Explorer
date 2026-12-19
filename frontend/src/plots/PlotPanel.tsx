import Plotly from "plotly.js-cartesian-dist-min";
import { useEffect, useRef } from "react";

const THEME = { paper_bgcolor: "#121826", plot_bgcolor: "#121826", font: { color: "#e6ebf5", size: 12 } };

/** Thin Plotly wrapper with the app theme (spec 09 'PlotPanel'). */
export function PlotPanel({ data, layout, height = 260, onPointClick }: {
  data: Plotly.Data[]; layout?: Partial<Plotly.Layout>; height?: number; onPointClick?: (customdata: unknown) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current!;
    Plotly.react(el, data, {
      ...THEME, height, margin: { l: 50, r: 16, t: 16, b: 40 },
      xaxis: { gridcolor: "#26304a" }, yaxis: { gridcolor: "#26304a" }, ...layout,
    }, { displaylogo: false, responsive: true });
    if (onPointClick) {
      (el as any).removeAllListeners?.("plotly_click");
      (el as any).on?.("plotly_click", (e: any) => onPointClick(e.points?.[0]?.customdata));
    }
  }, [data, layout, height, onPointClick]);
  useEffect(() => () => { if (ref.current) Plotly.purge(ref.current); }, []);
  return <div ref={ref} />;
}
