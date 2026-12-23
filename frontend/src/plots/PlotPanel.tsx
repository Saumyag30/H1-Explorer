import Plotly from "plotly.js-cartesian-dist-min";
import { useEffect, useRef } from "react";

const THEME = { paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,.28)", font: { color: "#dfe5f2", size: 13, family: "IBM Plex Sans, sans-serif" }, hoverlabel: { bgcolor: "#0a0e18", bordercolor: "#7fe9ff", font: { color: "#eef2fa" } } };

/** Thin Plotly wrapper with the app theme (spec 09 'PlotPanel'). */
export function PlotPanel({ data, layout, height = 260, onPointClick }: {
  data: Plotly.Data[]; layout?: Partial<Plotly.Layout>; height?: number; onPointClick?: (customdata: unknown) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current!;
    Plotly.react(el, data, {
      ...THEME, height, margin: { l: 50, r: 16, t: 24, b: 44 },
      xaxis: { gridcolor: "rgba(255,255,255,.09)" }, yaxis: { gridcolor: "rgba(255,255,255,.09)" }, legend: { orientation: "h", y: 1.02, yanchor: "bottom", x: 0 }, ...layout,
    }, { displaylogo: false, responsive: true });
    if (onPointClick) {
      (el as any).removeAllListeners?.("plotly_click");
      (el as any).on?.("plotly_click", (e: any) => onPointClick(e.points?.[0]?.customdata));
    }
  }, [data, layout, height, onPointClick]);
  useEffect(() => {                      // the panel can change width without a window resize
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => { const el = ref.current; if (el?.clientWidth && (el as any).data) void Plotly.Plots.resize(el); });
    ro.observe(ref.current!); return () => ro.disconnect();
  }, []);
  useEffect(() => () => { if (ref.current) Plotly.purge(ref.current); }, []);
  return <div ref={ref} style={{ height }} />;      // Plots.resize drops layout.height and reads the element, so the element must have it
}
