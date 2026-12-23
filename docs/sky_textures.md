# Sky background images (H I map and optical Milky Way)

The two textures are bundled in `frontend/public/sky/` (sources, licences and the open point on the H I terms are in `THIRD_PARTY.md`). The rest of this page is for rebuilding them, for example at 8192 pixels or from other maps.

The app draws the Galactic grid, plane and your beams without any image. To add the two background layers (with the
crossfade slider and the corner credit), build them once from files you download yourself. The app is offline and the
build script downloads nothing; it assumes no file name, column name, orientation or licence.

## 1. Download (needs internet, on your own machine)
| Layer | What | Where | Licence |
| --- | --- | --- | --- |
| H I column density | the HI4PI N_HI all-sky map as a HEALPix FITS table (HI4PI Collaboration 2016, A&A 594, A116) | CDS catalogue `J/A+A/594/A116` (https://cdsarc.cds.unistra.fr/viz-bin/cat/J/A+A/594/A116), the HEALPix N_HI file | check the CDS / HI4PI terms for redistribution before committing the result |
| Optical Milky Way | a full-sky equirectangular (plate carree) image, for example the ESA Gaia DPAC "Gaia's sky in colour" map | ESA Gaia image gallery | check the licence on the image page (spec 11 lists CC BY-SA 3.0 IGO as "to verify") |

Neither could be downloaded from the build environment of this project, so file names and licences are for you to confirm.

## 2. Build
```
pip install "h1explorer[tools]"        # astropy-healpix and pillow (or: pip install -e ".[tools]" in the repo)
python tools/build_sky_textures.py ^
    --hi4pi D:\downloads\<the HEALPix file>.fits ^
    --hi-credit "HI4PI Collaboration 2016, A&A 594, A116" ^
    --optical D:\downloads\<the sky image>.png ^
    --optical-frame galactic --optical-centre-l 0 --optical-increases left ^
    --optical-credit "<credit required by the image's licence>" ^
    --width 4096
```
- If the HEALPix table has several columns, the script lists them and stops; pass the N_HI one with `--hi-column`.
- The three `--optical-*` orientation options are required because image orientations differ. Look at the image: `--optical-frame`
  is `galactic` or `equatorial`, `--optical-centre-l` is the longitude at the middle of the picture (0 for a map centred on the
  Galactic centre), `--optical-increases` is the direction in which it grows across the picture. A wrong choice shows up at once:
  the bright Galactic bulge will not sit on the "Galactic centre" label of the flat map.
- Output goes to `frontend/public/sky/` (`hi4pi.png`, `milkyway.jpg`, `manifest.json`). The files are git-ignored until you have
  checked the licences; then delete the two lines in `.gitignore` that mention `frontend/public/sky`, add each source to
  `THIRD_PARTY.md`, and commit.
- Rebuild the front end (`cd frontend && npm run build`) so the images are copied into the app, or, for an installed copy, put the
  three files in the `web/sky/` folder of the package.

## 3. Output convention
Plate carree, Galactic, l = 0 at the image centre, l increasing to the left, top row b = +90. The same convention is written
to `manifest.json`, and the dome and flat map use one shared lookup (`frontend/src/sky/textures.ts`), so both views agree with
the overlays.
