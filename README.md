# H1 Explorer

An interactive, step-by-step app for analysing 21 cm neutral-hydrogen (H I) observations from small radio telescopes: from raw IQ recordings to calibrated H I spectra and the rotation curve of the Milky Way.

![The Rotation step](https://raw.githubusercontent.com/Saumyag30/H1-Explorer/main/docs/img/rotation.jpg)

1. Choose a folder of recordings and check each file.
2. See where the telescope pointed, on the Milky Way in visible light or in hydrogen.
3. Learn how the 21 cm line is made and measured, in eight animated chapters.
4. Process: FFT, interference, masks, hot/cold calibration, baseline, hydrogen line.
5. Build the rotation curve with one of three methods and compare it with published curves.
6. Export tables, figures, the session, and a methods text with the source of every setting.

No telescope yet? "Try demo data" on the first screen makes artificial recordings with known answers.

## Install
See [docs/install_windows.md](https://github.com/Saumyag30/H1-Explorer/blob/main/docs/install_windows.md), then the [user guide](https://github.com/Saumyag30/H1-Explorer/blob/main/docs/guide.md). Version 0.1.0 is not on PyPI yet.

Design goals: transparent (every number shows its formula and inputs), flexible (every setting visible and editable), offline, local data only, Windows first.

Stack: Python (numpy, scipy, astropy, matplotlib) core library, local FastAPI server, React + TypeScript + three.js front end.

## Specification
Start with [docs/spec/00_overview.md](https://github.com/Saumyag30/H1-Explorer/blob/main/docs/spec/00_overview.md). One file per module; [docs/spec/14_open_questions.md](https://github.com/Saumyag30/H1-Explorer/blob/main/docs/spec/14_open_questions.md) lists decisions and the backlog.

## Licence
The code is MIT, see [LICENSE](https://github.com/Saumyag30/H1-Explorer/blob/main/LICENSE). The bundled images and catalogues are separate works with their own terms:

- Optical Milky Way image: ESA/Gaia/DPAC, [CC BY-SA 3.0 IGO](https://creativecommons.org/licenses/by-sa/3.0/igo/), resampled.
- Hydrogen image: made from the HI4PI survey (HI4PI Collaboration 2016, A&A 594, A116), which may be reproduced for scientific and educational purposes.
- Maser distances: Xu et al. 2023, ApJ 947, 54, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Stellar distances: Russeil 2003, A&A 397, 133, through the VizieR catalogue access tool, CDS, Strasbourg.

[THIRD_PARTY.md](https://github.com/Saumyag30/H1-Explorer/blob/main/THIRD_PARTY.md) has the full credits, the changes we made and the sources of these terms.

## Running (development)
```
python -m pip install -e ".[dev]"
cd frontend && npm ci && npm run build && cd ..
h1explorer            # starts the local server and opens the browser
```
`npm run build` writes the UI into `src/h1explorer/web/`. Node is only needed to build it.

See [CONTRIBUTING.md](https://github.com/Saumyag30/H1-Explorer/blob/main/CONTRIBUTING.md) for the rules and the tests.
