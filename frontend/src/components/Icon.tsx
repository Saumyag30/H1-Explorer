/** Line icons drawn for this app (24 px grid, stroke follows the text colour). */
const P: Record<string, JSX.Element> = {
  session: <><path d="M3 19h18" /><path d="M6 19c0-6 3-9 6-9s6 3 6 9" /><path d="M12 10l5-6" /><circle cx="17.6" cy="3.6" r="1.1" /></>,
  files: <><path d="M4 7h16M4 12h16M4 17h16" /><circle cx="8" cy="7" r="1.8" fill="currentColor" /><circle cx="15" cy="12" r="1.8" fill="currentColor" /><circle cx="10" cy="17" r="1.8" fill="currentColor" /></>,
  pointing: <><circle cx="12" cy="12" r="6.5" /><path d="M12 2v5M12 17v5M2 12h5M17 12h5" /><circle cx="12" cy="12" r="1" fill="currentColor" /></>,
  learn: <><circle cx="12" cy="12" r="2" fill="currentColor" /><ellipse cx="12" cy="12" rx="10" ry="4.5" transform="rotate(-28 12 12)" /><circle cx="20.2" cy="7.2" r="1.5" fill="currentColor" /></>,
  process: <path d="M2 17h4l2-2 2 3 2.5-13L15 19l2-4 1.500 2H22" />,
  rotation: <><path d="M12 12c0-3 4-4 6-1.500 2.500 3.500-1 8.500-6 8.500-6 0-9.500-5-8-10" /><path d="M12 12c0 3-4 4-6 1.500C3.500 10 7 5 12 5c6 0 9.500 5 8 10" /></>,
  export: <><path d="M12 15V3M8 7l4-4 4 4" /><path d="M4 14v6h16v-6" /></>,
  folder: <path d="M3 6h6l2 2h10v11H3z" />,
  drive: <><rect x="3" y="7" width="18" height="10" rx="2" /><path d="M7 12h6" /><circle cx="17" cy="12" r=".8" fill="currentColor" /></>,
  home: <path d="M4 11l8-7 8 7v9H4zM10 20v-6h4v6" />,
  close: <path d="M6 6l12 12M18 6L6 18" />,
  up: <path d="M12 19V5M6 11l6-6 6 6" />,
  play: <path d="M7 4.500l12 7.500-12 7.500z" fill="currentColor" />, pause: <path d="M8 5v14M16 5v14" strokeWidth={3} />,
  left: <path d="M15 5l-7 7 7 7" />, right: <path d="M9 5l7 7-7 7" />,
  undo: <path d="M8 5L4 9l4 4M4 9h10a5 5 0 010 10h-4" />, redo: <path d="M16 5l4 4-4 4M20 9H10a5 5 0 000 10h4" />,
  flag: <path d="M6 21V4h11l-2.500 4L17 12H6" />,
  grid: <><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c-5 5-5 13 0 18M12 3c5 5 5 13 0 18" /></>,
  tag: <><path d="M4 4h8l8 8-8 8-8-8z" /><circle cx="8.500" cy="8.500" r="1.200" fill="currentColor" /></>,
  map: <><ellipse cx="12" cy="12" rx="10" ry="6" /><path d="M2 12h20M12 6v12" /></>,
  sliders: <><path d="M4 8h9M17 8h3M4 16h3M11 16h9" /><circle cx="15" cy="8" r="2" /><circle cx="9" cy="16" r="2" /></>,
  table: <><rect x="3" y="5" width="18" height="14" rx="1.500" /><path d="M3 10h18M9 10v9" /></>,
  sigma: <path d="M18 5H6l6 7-6 7h12" />,
  target: <><circle cx="12" cy="12" r="3" /><path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5" /></>,
  hide: <path d="M5 5l7 7-7 7M13 5l7 7-7 7" />, show: <path d="M19 5l-7 7 7 7M11 5l-7 7 7 7" />,
  hot: <path d="M12 3c1 4 5 5 5 10a5 5 0 01-10 0c0-2 1-3 2-4 0 2 1 3 2 3 1-3-1-5 1-9z" />,
  cold: <path d="M12 3v18M4.200 7.500l15.600 9M4.200 16.500l15.600-9" />,
};
export type IconName = keyof typeof P;

export function Icon({ name, size = 20 }: { name: string; size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{P[name]}</svg>;
}
