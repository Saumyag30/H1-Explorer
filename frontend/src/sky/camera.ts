/** Pure camera helpers for the full-page sky (drawing only). */
export const wrap360 = (l: number) => ((l % 360) + 360) % 360;

/** The angle equal to `to` (mod 360) that is nearest to `from`, so a flight takes the short way round. */
export const nearestTurn = (from: number, to: number) => from + (((to - from + 180) % 360 + 360) % 360) - 180;

/** Shift (px) for PerspectiveCamera.setViewOffset that puts the view centre in the middle of the uncovered area. */
export const viewShift = (i: { left: number; right: number; top: number; bottom: number }) => ({ x: (i.right - i.left) / 2, y: (i.bottom - i.top) / 2 });
