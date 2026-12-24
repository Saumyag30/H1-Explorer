# User guide

The buttons on the left are the steps. Every setting has a default, a short explanation, and a "reset" link once you change it.

## 1. Session
Choose the folder with your `.sdriq` recordings. The app reads the file names and headers and keeps everything it computes in a separate folder, `Documents\H1Explorer\sessions\NAME`. If the folder holds several observing runs, pick one. Sessions save themselves; reopen them from the first screen.

If you moved the recordings since, open the session, press "Find them" in Recordings and show the new folder.

## 2. Recordings
Check that each file has the right role (sky, hot, cold) and the right altitude and azimuth. These come from file names such as `Observation3_30deg_44degNorth_7_14pmIST.2026-10-27T13_44_48_263.sdriq`, with the azimuth counted from north through east. One hot and one cold recording are needed for calibration.

## 3. Sky
Your beams on the Milky Way, in visible light or in hydrogen. Circles show the half-power beam.

## 4. The 21 cm line
Eight short animated chapters, from the hydrogen atom to the rotation curve.

## 5. Spectra
"Run everything" goes through all stages. The tabs show each one: FFT, interference, masks, calibration, hydrogen line.

![The Spectra step](img/spectra.jpg)

Two things to look at first:
- **Load temperatures.** The defaults (270 K and 15 K) are estimates. The brightness scale is only as good as they are.
- **The baseline.** It is measured in the shaded windows and extended under the line. With only one short window, brightness and broad, faint components are uncertain, while the velocity of a clear peak is much less affected.

## 6. Rotation
Choose a method that fits your longitudes, the constants R0 and V0, and the pointings to use. Compare your points only with a curve that uses the same constants. Hollow points carry a warning; click one to see why.

![The Rotation step](img/rotation.jpg)

## 7. Export
Tick what you want and press Export. Each export goes into a new folder, so nothing is overwritten.

![The Export step](img/export.jpg)

| File | Content |
| --- | --- |
| `summary.csv` | one row per pointing: position, noise, edges, R and Θ, flags. The edge columns always use your tangent-point settings |
| `rotation_points.csv` | the points of the last rotation curve, with errors and the difference from each published curve |
| `outer_objects.csv` | outer-Galaxy method: one row per catalogue object |
| `sky_map`, `calibration`, `spectrum_...`, `rotation_curve` | figures, as PNG (300 dpi) and SVG |
| `methods.md`, `references.bib` | a methods text with every setting and where its value comes from, and the papers it cites |
| `session.json` | the session; open it on another computer to repeat the analysis. It contains the folder names of your computer |
| `provenance.json` | function, settings, inputs and references of every result, and the library versions |

If you change a setting after a result was made, the app asks you to run that step again before it exports. The files and the methods text therefore always describe the same analysis.
