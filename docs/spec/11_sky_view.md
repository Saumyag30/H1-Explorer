# 11 UI: sky views (three.js)

Folder: `frontend/src/sky/`. Library: three.js via @react-three/fiber and drei. All astronomy maths is done in Python (04); the front end only draws coordinates it receives. Exception: converting (l, b) or (RA, Dec) to a 3D unit vector for drawing.

## 1. Views
| View | What it shows | Camera |
| --- | --- | --- |
| Galactic sky (default) | Milky Way texture in galactic coordinates, l/b grid, the Galactic plane, your beams | Inside the sphere (planetarium). Drag to look, wheel to zoom (field of view 15-110 deg). Button "Centre on pointing" |
| Flat map | Same content in Hammer-Aitoff projection, l = 0 at centre, l increasing to the left (astronomy convention) | 2D pan/zoom |
| Equatorial sky | Same texture rotated to RA/Dec, RA/Dec grid | Inside the sphere |
| Local horizon | Dome above your site: ground disc, compass N/E/S/W, alt rings at 0/30/60, the horn direction arrows, Sun, Moon, bright stars, Galactic plane arc and the Milky Way texture as it sits in your sky at the chosen time | Inside, looking up/out from the site |

Switching views animates the camera and texture rotation (600 ms).

## 2. Layers (each toggleable in a layer menu)
1. Background texture: "Optical Milky Way" and "Hydrogen (H I column density)", both shipped (decided). A toggle and a crossfade slider between them; the last choice is remembered.
2. Grid: galactic (l every 30 deg, b every 15 deg) or equatorial; labels on the grid.
3. Galactic plane line (b = 0) and Galactic centre marker; labels for named regions: Galactic centre, Cygnus X (l 80), Cas A (l 111.7, b -2.1), Perseus arm direction (l about 100-140), anticentre (l 180).
4. Beams: for each sky pointing, a filled translucent disc of radius HPBW/2 (accent colour, 25 % opacity) and an outline; dashed outer ring at first null (approximate). Centre dot. Label "l 47.2, b -1.0". Selected pointing highlighted and pulsing slowly (respects reduced motion).
5. Drift tracks: thin arc showing how the beam moved during the file.
6. Cold field: blue disc with label "cold reference". Hot load (ground) appears only in the horizon view, as an arrow into the ground.
7. Horizon: on the galactic and equatorial views, the part of the sky below your horizon at the selected time is dimmed (shader using a horizon polyline from /api/sky/context).
8. Sun and Moon markers with HPBW-radius warning rings when close.
9. Constellation lines and bright stars (optional, off by default on the galactic view, on in horizon view).
10. Tangent-point helper (galactic view only): ticks along b = 0 for l = 0-90 coloured by whether the tangent method is usable, plus the recommended 25-75 band.

## 3. Interactions
- Click a beam: selects that pointing everywhere in the app (shared store) and shows a popover: file name, time (UTC and IST), alt/az, RA/Dec, l/b, flags, buttons "Show calculation", "Show spectrum".
- Hover: tooltip with l, b, RA, Dec of the cursor.
- Time slider under the view: covers the session time span; scrubbing moves the horizon mask, Sun/Moon and shows beams appearing as each recording starts (playback speed 60x, 300x, 1800x). The server returns horizon polylines and body positions sampled every 1 min over the session span in one request, and the front end interpolates.
- "Fly through the session" button: camera visits each pointing in time order, 2 s each, with captions.
- Screenshot button: saves PNG of the current view.

## 4. Textures and data (bundled, offline)
| Asset | Candidate source | Licence (must be verified before bundling) | Build |
| --- | --- | --- | --- |
| Optical Milky Way, equirectangular, galactic | ESA/Gaia/DPAC all-sky colour map (plate carree version) | CC BY-SA 3.0 IGO (verify) | Reproject to galactic plate carree 8192 x 4096 and 4096 x 2048 (low-end GPUs), JPEG quality 85 |
| H I column density | HI4PI N_H HEALPix map, CDS J/A+A/594/A116 | Free for research with citation (verify redistribution terms) | `tools/build_sky_textures.py`: read HEALPix with astropy-healpix, log stretch, colour map, write galactic plate carree PNG. Run once by developers, output shipped |
| Bright stars | Yale Bright Star Catalogue (V < 5) | Public domain | CSV of RA, Dec, Vmag |
| Constellation lines | d3-celestial data files | BSD-3 (verify) | JSON |
| Named regions | hand-written JSON in repo | MIT | |
Avoid Stellarium data (GPL) and Aladin Lite (GPL, needs network for tiles) to keep the MIT licence and offline use. Attribution for each texture is shown in a small corner credit and in THIRD_PARTY.md.

## 5. Rendering details
- Sphere: `SphereGeometry(1, 128, 64)` with `side: BackSide`, texture mapped so u = l/360 (with flip for inside view), v = (b + 90)/180. Equatorial view = same mesh with a fixed rotation matrix (galactic to ICRS), supplied by the server once (`/api/health` includes the 3x3 matrix) so the front end never hardcodes it.
- Beam discs: build on the sphere as a triangle fan from the footprint polygon the server sends (72 points), lifted to radius 0.999 to avoid z-fighting.
- Flat map: a plane with a fragment shader doing inverse Hammer-Aitoff sampling of the same texture; overlays projected with the same formula in JS (unit-tested).
- Labels: drei `Html` or troika text, scaled with zoom, collision-avoided (hide labels that overlap).
- Performance: 60 fps on integrated GPU at 1080p; fall back to the 4096 texture if `MAX_TEXTURE_SIZE` < 8192. If WebGL2 is not available, show the flat map rendered with 2D canvas and a message.

## 6. Tests
- Unit: l,b -> vector -> l,b round trip; Hammer-Aitoff forward/inverse.
- Visual regression (Playwright screenshots) for the four views with the synthetic Observation3 session.
- Click on a beam selects the same pointing in the Step 2 table.
