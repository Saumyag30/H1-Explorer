/** False where three.js cannot draw (no WebGL, or a test environment); the scene then shows its drawing without the backdrop. */
let known: boolean | null = null;
export function hasWebGL(): boolean {
  if (known === null) {
    try { known = typeof WebGLRenderingContext !== "undefined" && !!document.createElement("canvas").getContext("webgl2"); } catch { known = false; }
  }
  return known;
}
