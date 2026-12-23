# H1 Explorer: build specification

Status: draft v1, 2026-12-19. Planning only. Nothing here may be coded until saumya approves.

This folder is the hand-off spec for a coding agent. Each file is one module. A module file says what the module must do, its inputs and outputs, its defaults, its flags, how it must look (for UI modules), and its acceptance tests. The agent should build in the order given in section 8 and must not invent science: every formula and default below comes from the existing, tested code in `hi_rotation_curve/` or from a cited source. Where a value is unverified, the spec says so, and the app must show it as unverified.

| File | Module |
| --- | --- |
| 00_overview.md | This file: goals, repo layout, stack, conventions, shared data contracts, build order |
| 01_core_io.md | Readers for IQ files, file-name parsing, instrument profile, session scan, file roles |
| 02_core_spectra.md | FFT spectra, RFI rejection, masks (DC, band edges, spurs), cache, instrument diagnostic |
| 03_core_calibration.md | Hot/cold calibration, cold-field H I removal, T_rx |
| 04_core_coords_lsr.md | Alt/az to RA/Dec and l,b, LSR correction, beam footprint, Sun/Moon, offline time data |
| 05_core_line.md | Velocity axis, baseline, smoothing, rms, Gaussian components, line flags |
| 06_core_rotation.md | Tangent-point methods, outer-Galaxy tracer method, Monte Carlo, constants, reference curves |
| 07_core_pipeline.md | Step graph, provenance records, caching, session file, exports |
| 08_server_api.md | FastAPI endpoints, background jobs, progress events, errors |
| 09_ui_shell.md | App shell, design system, shared components, state, plots |
| 10_ui_steps.md | Screen-by-screen spec of every wizard step |
| 11_sky_view.md | Three.js sky and horizon views |
| 12_education.md | The "21 cm line" learning section and its animations |
| 13_testing_packaging_windows.md | Tests, demo data, packaging, Windows specifics, offline rules |
| 14_open_questions.md | Questions still open for saumya |

## 1. Goal
A local app that replaces the notebooks with a step-by-step, very visual workflow:

0. Session setup: data folder, instrument profile, constants.
1. Observations: choose files, see header data, roles and flags.
2. Pointing: alt/az to RA/Dec and l,b with the calculation shown; interactive sky with the beam drawn.
3. The 21 cm line: learning section with animations (can be opened at any time).
4. Processing: FFT and waterfall, RFI, masks, calibration, final H I line per pointing.
5. Rotation curve: choose pointings or l range and a method; compare with reference curves.
6. Export: tables, figures, session file, methods text.

Principles, which every module must follow:
- Transparent: every number on screen can be expanded to show the formula, the inputs and the code function that produced it.
- Flexible: every default is a visible, editable setting with a reset button, a unit and a one-line explanation.
- Honest: problems are shown as flags (info, warning, error) with a reason and a suggested action. The app never silently drops data.
- Reproducible: the whole state is a `session.json` that reproduces every result exactly.
- Offline: no network access at run time (see 13).
- Data stays local: the server binds to 127.0.0.1 only.

## 2. Users and scope
- Version 1: saumya, with the 750 x 600 mm horn, SDRplay RSP1B via SDRangel `.sdriq`, site Patiala.
- Later: amateur radio astronomers. So instrument specifics live in an instrument profile and file readers are plugins (01). The processing maths applies to any complex baseband IQ recording with a known centre frequency, sample rate and start time.

## 3. Stack (decided: option B)
| Layer | Choice | Notes |
| --- | --- | --- |
| Core science | Python 3.11 or 3.12, numpy, scipy, astropy (with `astropy-iers-data`), pydantic v2 | Pure library `h1explorer.core`, no web imports |
| Server | FastAPI, uvicorn | Local only, 127.0.0.1, random free port |
| Front end | TypeScript, React 18, Vite | Built to static files and shipped inside the Python package |
| State | Zustand | One store per step plus a session store |
| Plots | Plotly.js (`plotly.js-dist-min`), bundled | Zoom, hover, export PNG/SVG. uPlot allowed for the waterfall if Plotly is slow |
| 3D sky and animations | three.js with @react-three/fiber and @react-three/drei | Sky sphere, horizon dome, galaxy-geometry animation |
| 2D animations | SVG/Canvas driven by a custom timeline (09, section 6) | No GSAP (its licence is not OSI open source) |
| Styling | CSS modules or Tailwind; one theme file of design tokens | Dark theme default, light theme available |
| Tests | pytest (core, server), Vitest + React Testing Library (UI), Playwright (end-to-end) | |
| Licence | MIT for the app's own code (decided) | Bundled data keep their own licences, listed in `THIRD_PARTY.md` |

## 4. Repository layout
```
h1explorer/                      repo root
  pyproject.toml                 package "h1explorer", console script "h1explorer"
  README.md  LICENSE  THIRD_PARTY.md  CITATION.cff  CHANGELOG.md
  src/h1explorer/
    __init__.py  __main__.py     "python -m h1explorer" starts the server and opens the browser
    core/
      constants.py               physical constants, galactic constant sets, LSR apex
      models.py                  pydantic data contracts (section 6)
      flags.py                   Flag model and the flag code registry
      provenance.py              Provenance record helpers
      io/                        readers: base.py, sdriq.py, raw_iq.py, sigmf.py, wav_iq.py; filename.py; profile.py; scan.py
      spectra.py                 02
      masks.py                   02
      diagnostics.py             02 (instrument diagnostic)
      calibration.py             03
      coords.py  lsr.py  sky.py  04
      line.py  components.py     05
      rotation/                  tangent.py, outer.py, montecarlo.py, references.py   06
      pipeline.py  cache.py  session.py  export.py   07
    server/
      app.py  routes/*.py  jobs.py  events.py         08
    data/
      profiles/horn_rsp1b_patiala.toml
      catalogues/  (Xu 2023 masers, Russeil 2003, Clemens 1985 Table 3 as CSV with README per file)
      sky/  (Milky Way textures, constellation and plane line data)
    web/  (built front end, generated; not edited by hand)
  frontend/
    package.json  vite.config.ts  index.html
    src/ app/ steps/ components/ sky/ education/ plots/ store/ api/ theme/
  tests/  core/ server/ data_synthetic/
  tools/  make_synthetic.py  build_sky_textures.py  build_frontend.ps1
  docs/   user guide, methods, developer guide
```

## 5. Conventions (the agent must follow exactly)
- Units: frequency in Hz inside the core, shown as MHz or kHz in the UI. Velocity in km/s. Angles in degrees at module boundaries. Temperature in K. Distances in kpc. Times are astropy `Time` in UTC inside the core, ISO 8601 strings with "Z" at the API.
- Velocity convention: radio definition, v = c (f0 - f) / f0, positive = receding. f0 = 1420.405751768 MHz, c = 299792.458 km/s.
- Azimuth: from geographic north through east (confirmed by saumya). If the file name elevation is above 90, true altitude = 180 - elevation and the azimuth in the name is the direction the horn faces (confirmed).
- Galactic longitude in [0, 360).
- Spectra are fftshifted with ascending frequency, so velocity is descending along the array. Plots always show velocity increasing to the right.
- Masks: boolean arrays where True means "usable". Never use NaN as a mask inside the core; NaN only for "no result".
- Every core function is pure (no globals, no file writes except in cache.py and export.py), typed, and has a docstring with the formula and the source reference.
- Every core function that produces a result used on screen returns a result object with `.data`, `.flags: list[Flag]` and `.provenance: Provenance` (07).
- Settings are pydantic models with field descriptions, units and bounds. The UI settings panels are generated from these models (09, section 4), so a description written once appears in the UI.
- Windows paths: use `pathlib.Path` everywhere; never build paths with string concatenation; handle spaces in paths.
- No network calls anywhere in core or server. A test enforces this (13).

## 6. Shared data contracts (pydantic, in core/models.py)
```
Flag:
  code: str              e.g. "DC_IN_FIT_WINDOW" (registry in core/flags.py, each with title, explanation, suggested action)
  level: "info" | "warning" | "error"
  message: str           filled-in human sentence with numbers
  step: str              "observations" | "pointing" | "spectra" | "calibration" | "line" | "rotation"
  target: str | None     file id or pointing id
  data: dict             numbers behind the message

Provenance:
  function: str          dotted path, e.g. "h1explorer.core.spectra.dynamic_spectrum"
  version: str           package version
  settings: dict         the exact settings used
  inputs: dict           ids and content hashes of inputs
  formula: str | None    LaTeX string shown in the UI
  references: list[str]  citation keys from docs/references.bib
  started, finished: datetime

FileEntry:
  id: str                stable hash of (absolute path, size, mtime)
  path: str
  reader: str            "sdriq" | "raw_iq" | "sigmf" | "wav_iq"
  header: IQHeader
  name_fields: dict      parsed alt, az, role, utc, session prefix
  role: "sky" | "hot" | "cold" | "excluded" | "unknown"
  alt_deg, az_deg: float     after the el>90 rule and any user override
  user_overrides: dict
  flags: list[Flag]

IQHeader:
  sample_rate: float  center_freq: float  start_time: str  duration_s: float
  n_samples: int  bits: int  crc_ok: bool | None  time_source: "header" | "filename" | "user"

Session:
  schema_version: int
  app_version: str
  data_dir: str
  workspace_dir: str     where cache and outputs go (default: %USERPROFILE%\Documents\H1Explorer\sessions\<session name>; the data folder is never written to)
  profile: InstrumentProfile
  files: list[FileEntry]
  settings: dict[str, dict]   one settings model per step (02-06)
  results_index: dict         step -> cache keys of current results
```

## 7. Flag code registry (initial list; each step file adds detail)
OBSERVATIONS: CRC_FAIL, NAME_UNPARSED, TIME_MISMATCH (header vs name > 2 s), SHORT_FILE (< min duration), CENTER_FREQ_DIFFERS, SAMPLE_RATE_DIFFERS, NO_HOT, NO_COLD, MULTIPLE_HOT, MULTIPLE_COLD, CAL_FAR_IN_TIME (> 30 min from sky files), ELEVATION_OVER_90_APPLIED, TRUNCATED_FILE.
POINTING: LOW_ALTITUDE (< 20 deg), SUN_IN_BEAM, MOON_IN_BEAM, OFF_PLANE (|b| > 10), COLD_FIELD_LOW_LAT (|b| < 30 for cold), IERS_STALE (info).
SPECTRA: RFI_HIGH (> 10 % cells clipped), RFI_ROWS_DROPPED, DC_IN_EMISSION, SPUR_IN_BAND, CLIPPING (ADC samples at full scale > 0.01 %).
CALIBRATION: GAIN_NONPOSITIVE, TRX_OUTLIER, COLD_STEP_AT_DC, RIPPLE_DETECTED, LOAD_TEMPS_ASSUMED (info, always shown until the user enters measured values).
LINE: BASELINE_TOO_SHORT (< 20 km/s), BASELINE_OPPOSITE_SIDE_OF_DC, BAND_CUTS_LINE, SIGMA_AT_BOUND, LOW_COVERAGE (< 90 % of +/-2 sigma usable).
ROTATION: OUTSIDE_TANGENT_RANGE, DC_IN_FIT_WINDOW, EDGE_FIT_FAILED, THRESHOLD_ERFC_DISAGREE (> 10 km/s), BEAM_SMEARING (info: 20 deg beam, effective l uncertain), NEAR_L90 (info: little leverage), OUTSIDE_OUTER_RANGE (outer method used outside 90 < l < 270), NO_ASSOCIATION (info: no catalogue object matches a component).

## 8. Build order and milestones
| Milestone | Modules | Done when |
| --- | --- | --- |
| M0 Foundation | repo, 00, 07 skeleton, 01 sdriq reader, constants, tests with synthetic data | `pytest` passes; synthetic test from `hi_rotation_curve/tests` ported and passing |
| M1 Observations and sky | 01, 04, 08 (session, files, pointing routes), 09, 10 steps 0-2, 11 | Real Observation2 folder loads; table and sky show correct l,b (match REVIEW_AND_CONSTANTS.md table to 0.1 deg) |
| M2 Processing | 02, 03, 05, 10 step 4 | Same spectra as `rotationNew_v3.ipynb` on the same files (max difference < 1 % of rms) |
| M3 Rotation | 06, 10 step 5 | Tangent points equal v3 notebook values; outer method equals `outer_rotation_v2.ipynb` |
| M4 Learning | 12 | All chapters play, scrub and use real session numbers where available |
| M5 Release | 07 export, 13 | Windows install from a clean machine works offline; docs; demo data; CI green |

M4 does not depend on M2/M3 and can be built in parallel.

## 9. Rules for the coding agent
1. Port, do not rewrite, the science. Start each core function from the matching function in `hi_rotation_curve/hi_rotation.py`, `observation2/rotationNew_v3.ipynb` or `observation3/outer_rotation_v2.ipynb`, and keep the same defaults. Write a test that compares the new output with the old on synthetic data.
2. Never add a default that is not in this spec. If something is missing, stop and ask.
3. Every setting gets: name, unit, default, bounds, one-line help, longer help (markdown), and a reference if the value came from a paper.
4. No network calls. No telemetry.
5. Keep UI text plain and short; no emojis.
