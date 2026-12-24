# Demo data

"Try demo data" on the first screen makes eight artificial recordings and opens them as a session. `h1explorer demo FOLDER` writes the same files from the command line. They take about 300 MB, are generated on your computer, and are kept for next time.

They are not observations. Their value is that the right answers are known:

| Files | What went in | What the app should find |
| --- | --- | --- |
| 3 "inner" pointings, l about 40°, 47°, 54° | a 40 K plateau with an edge at v_LSR = +60 km/s, 7 km/s wide | terminal velocity within 1 km/s of +60 |
| 3 "outer" pointings, l about 105°, 120°, 135° | Gaussians at 0, −50 and −95 km/s (35, 12 and 5 K) | components within 1 km/s of 0 and −50 |
| hot load, cold sky | 270 K; 15 K with 3 K of local hydrogen | receiver temperature near 60 K |

They also contain the faults of a real receiver: a constant offset that makes a spike at the centre frequency, a burst of interference in one file, a rippled band, and a fine ripple around +810 kHz. That ripple falls on the faint component at −95 km/s and at the edge of the band, so its width and height come out wrong. This is what a spur does to real data.

The edge is at +60 km/s at every inner longitude. The Galaxy does not do that, so the points do not follow a published curve, and exports are marked as demo data.
