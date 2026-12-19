# H1 Explorer

An interactive, step-by-step app for analysing 21 cm neutral-hydrogen (H I) observations from small radio telescopes: from raw IQ recordings to calibrated H I spectra and the rotation curve of the Milky Way.

Status: **M0 (foundation) in progress.** Core file reading, constants, flags and the step graph exist; processing steps come in later milestones.

Planned workflow:
1. Choose a session of observations and check each file (header, roles, flags).
2. See where the telescope pointed: alt/az to RA/Dec and Galactic l, b, on an interactive sky.
3. Learn how the 21 cm line is emitted (animated chapters).
4. Process: FFT and waterfall, RFI rejection, masks, hot/cold calibration, final H I line.
5. Build the Galactic rotation curve: choose longitudes and method, compare with published curves.
6. Export tables, figures, the full session settings and a methods text.

Design goals: transparent (every number shows its formula and inputs), flexible (every setting visible and editable), offline, local data only, Windows first.

Stack (planned): Python (numpy, scipy, astropy) core library, local FastAPI server, React + TypeScript + three.js front end.

## Specification
Start with [docs/spec/00_overview.md](docs/spec/00_overview.md). One file per module; [docs/spec/14_open_questions.md](docs/spec/14_open_questions.md) lists decisions and the backlog.

## Licence
MIT, see [LICENSE](LICENSE). Bundled third-party data will keep their own licences (listed in THIRD_PARTY.md when added).

## Running (development)
```
python -m pip install -e ".[dev]"
cd frontend && npm ci && npm run build && cd ..
h1explorer            # starts the local server and opens the browser
```
`npm run build` writes the UI into `src/h1explorer/web/`. Node is only needed to build it.
