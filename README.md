# H1 Explorer

An interactive, step-by-step app for analysing 21 cm neutral-hydrogen (H I) observations from small radio telescopes: from raw IQ recordings to calibrated H I spectra and the rotation curve of the Milky Way.

![The Rotation step](docs/img/rotation.jpg)

1. Choose a folder of recordings and check each file.
2. See where the telescope pointed, on the Milky Way in visible light or in hydrogen.
3. Learn how the 21 cm line is made and measured, in eight animated chapters.
4. Process: FFT, interference, masks, hot/cold calibration, baseline, hydrogen line.
5. Build the rotation curve with one of three methods and compare it with published curves.
6. Export tables, figures, the session, and a methods text with the source of every setting.

No telescope yet? "Try demo data" on the first screen makes artificial recordings with known answers.

## Install
See [docs/install_windows.md](docs/install_windows.md), then the [user guide](docs/guide.md). Version 0.1.0 is not on PyPI yet.

Design goals: transparent (every number shows its formula and inputs), flexible (every setting visible and editable), offline, local data only, Windows first.

Stack: Python (numpy, scipy, astropy, matplotlib) core library, local FastAPI server, React + TypeScript + three.js front end.

## Specification
Start with [docs/spec/00_overview.md](docs/spec/00_overview.md). One file per module; [docs/spec/14_open_questions.md](docs/spec/14_open_questions.md) lists decisions and the backlog.

## Licence
MIT, see [LICENSE](LICENSE). Bundled third-party data keep their own licences (see [THIRD_PARTY.md](THIRD_PARTY.md)).

## Running (development)
```
python -m pip install -e ".[dev]"
cd frontend && npm ci && npm run build && cd ..
h1explorer            # starts the local server and opens the browser
```
`npm run build` writes the UI into `src/h1explorer/web/`. Node is only needed to build it.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the rules and the tests.
