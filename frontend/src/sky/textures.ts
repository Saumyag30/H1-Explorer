/** Sky background layers made by tools/build_sky_textures.py (spec 11 section 4).
 *  Convention (also in manifest.json): plate carree, Galactic, l = 0 at the image centre, l increases to the LEFT,
 *  top row b = +90. Nothing here is fetched from outside: the files are served by the local server from sky/. */

export interface SkyLayer { id: "hi" | "optical"; label: string; file: string; width: number; height: number; credit: string }
export interface SkyManifest { version: number; convention: string; layers: SkyLayer[] }

export const layerUrl = (file: string) => new URL(`sky/${file}`, document.baseURI).toString();

export async function loadManifest(): Promise<SkyManifest | null> {
  try {
    const res = await fetch(layerUrl("manifest.json"));
    if (!res.ok) return null;
    const m = (await res.json()) as SkyManifest;
    return m.version === 1 && Array.isArray(m.layers) ? m : null;
  } catch { return null; }
}

/** Texture coordinates of a direction: u = 0.5 - l/360 with l in (-180, 180], v = (b + 90)/180 (v = 0 at the bottom row). */
export function lbToUV(l: number, b: number): { u: number; v: number } {
  const lw = ((((l + 180) % 360) + 360) % 360) - 180;          // (-180, 180]
  return { u: 0.5 - lw / 360, v: (b + 90) / 180 };
}

/** Nearest-pixel sample of an ImageData in the convention above. Returns [r, g, b]. */
export function sampleLB(img: { width: number; height: number; data: Uint8ClampedArray | Uint8Array }, l: number, b: number): [number, number, number] {
  const { u, v } = lbToUV(l, b);
  const x = Math.min(img.width - 1, Math.max(0, Math.floor(u * img.width)));
  const y = Math.min(img.height - 1, Math.max(0, Math.floor((1 - v) * img.height)));
  const i = 4 * (y * img.width + x);
  return [img.data[i], img.data[i + 1], img.data[i + 2]];
}

export async function loadImageData(layer: SkyLayer): Promise<ImageData> {
  const img = new Image();
  img.src = layerUrl(layer.file);
  await img.decode();
  const c = document.createElement("canvas");
  c.width = img.naturalWidth; c.height = img.naturalHeight;
  const g = c.getContext("2d", { willReadFrequently: true })!;
  g.drawImage(img, 0, 0);
  return g.getImageData(0, 0, c.width, c.height);
}

/** Weights of the background layers: with both layers the slider crossfades (0 = optical only, 1 = H I only). */
export function layerWeights(layers: SkyLayer[], mix: number): { layer: SkyLayer; opacity: number }[] {
  const hi = layers.find((l) => l.id === "hi"), opt = layers.find((l) => l.id === "optical");
  if (hi && opt) return [{ layer: opt, opacity: 1 - mix }, { layer: hi, opacity: mix }].filter((x) => x.opacity > 0);
  return layers.map((layer) => ({ layer, opacity: 1 }));
}
