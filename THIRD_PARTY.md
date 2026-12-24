# Third-party material bundled with H1 Explorer

The source code is MIT (see LICENSE). The items below are separate works with their own terms.

## Sky background images (`frontend/public/sky/`, shipped as `web/sky/`)
Made from the files named below with `tools/build_sky_textures.py` (plate carree, Galactic, 4096 x 2048); see `docs/sky_textures.md`.

### `milkyway.jpg` : optical Milky Way
- Source: ESA, Gaia DR2 all-sky brightness and colour map, equirectangular (Cartesian) projection, 4000 x 2000 PNG, from the ESA page "Gaia's sky in colour, equirectangular projection" (https://sci.esa.int/web/gaia/-/60196-gaia-s-sky-in-colour-equirectangular-projection).
- Credit: ESA/Gaia/DPAC. Acknowledgement on that page: Gaia Data Processing and Analysis Consortium (DPAC); A. Moitinho / A. F. Silva / M. Barros / C. Barata, University of Lisbon, Portugal; H. Savietto, Fork Research, Portugal.
- Licence: **CC BY-SA 3.0 IGO**. `milkyway.jpg` is a resampled and re-encoded adaptation, so it keeps that licence (attribution, share-alike, indication of changes). It is not covered by the MIT licence of the code.
- Changes: resampled from 4000 x 2000 to 4096 x 2048 and JPEG re-encoded.

### `hi4pi.png` : H I column density
- Source: HI4PI N_HI map, HEALPix (NSIDE 1024), file `NHI_HPX.fits` from the NASA LAMBDA page https://lambda.gsfc.nasa.gov/product/foreground/fg_hi4pi_get.html (same data as CDS J/A+A/594/A116).
- Citation: HI4PI Collaboration et al. 2016, A&A 594, A116.
- Acknowledgement requested by LAMBDA: the Parkes Radio Telescope (part of the Australia Telescope National Facility, managed by CSIRO); the Effelsberg 100-m telescope of the MPIfR for the EBHIS data; DFG funding under grants KE757/7-1 to 7-3.
- Terms: the LAMBDA product page states "Permission is granted for publication and reproduction of this material for scientific and educational purposes." It gives no explicit licence (the small abbreviated HI4PI file on Zenodo, record 5500447, is CC BY 4.0, but that is a different file). The image here is a log-stretched, colour-mapped resampling of the map. **Open point for the maintainers:** that sentence covers scientific and educational use; whether it is enough for unrestricted open-source redistribution should be confirmed with the HI4PI team, and the file removed or rebuilt by each user if it is not.
- Changes: HEALPix bilinear resampling to plate carree, log10 stretch from 19.93 to 22.22 (cm^-2), own colour map.

## Distance catalogues (`src/h1explorer/data/catalogues/`)
- `hmsfr_masers_xu2023_table1_mrt.txt`: Table 1 of Xu et al. 2023, "What Does the Milky Way Look Like?", ApJ 947, 54, doi:10.3847/1538-4357/acc45c; the journal's machine-readable table, unchanged. Licence: **CC BY 4.0** (statement on the article page).
- `method1_tracers.csv`: the 201 star-forming complexes with a stellar distance from Table 3 of Russeil 2003, A&A 397, 133, taken from VizieR J/A+A/397/133 (doi:10.26093/cds/vizier.33970133). Changes: only name, l, b, distance, distance error and velocity are kept. This research has made use of the VizieR catalogue access tool, CDS, Strasbourg. **Open point for the maintainers:** VizieR points to https://cds.unistra.fr/vizier-org/licences_vizier.html for the terms; that page could not be read when this file was added, so check it before a public release.

## Libraries
Front end and Python dependencies keep their own licences (see `package-lock.json` and `pyproject.toml`); Plotly (MIT), KaTeX (MIT, with its fonts), three.js (MIT), React (MIT), astropy (BSD-3), numpy and scipy (BSD-3), matplotlib (its own BSD-style licence), Pillow (MIT-CMU), FastAPI (MIT).

## Fonts (bundled by the front-end build from the `@fontsource` packages)
- Jost (Jost* Project Authors), IBM Plex Sans and IBM Plex Mono (IBM Corp.): SIL Open Font License 1.1.
