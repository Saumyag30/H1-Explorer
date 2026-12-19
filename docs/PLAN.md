# H1 Explorer: project plan (draft v1, planning only, no code written)

Update 2026-12-19: stack B chosen. The detailed module-by-module spec is in `spec/` (start with spec/00_overview.md) and supersedes this plan where they differ. Aladin Lite was dropped in favour of a bundled three.js sky, for offline use and licence reasons.

## 1. Vision
A local, open-source app that replaces the notebook cells. You pick a session, then walk through numbered steps. Every step shows its inputs, its settings, the calculation, the flags, and a plot. Nothing is hidden, and every setting can be changed and the step re-run.

Steps (the wizard):
0. Session: choose folder, constants (R0, V0, T_hot, T_cold, LSR frame), instrument profile.
1. Observations: file table with parsed header, alt/az, UTC, detected role (sky / hot / cold), flags.
2. Pointing: alt/az to RA/Dec to l,b, with the calculation shown, plus an interactive sky view.
3. Meet the line: educational section with animations.
4. Processing: spectra (FFT), RFI rejection, calibration plots, final H I line per pointing.
5. Rotation curve: choose l range and method, see the curve against Clemens and Reid.
6. Export: CSV, PNG, a reproducible "session.json" of every setting, and a methods paragraph.

## 2. Step detail
**Step 1, Observations.** Table of files: name, alt, az, UTC start, duration, centre frequency, sample rate, bit depth, header CRC result. Flags are shown per row with a reason (CRC fail, filename not parsed, centre frequency differs from the rest, time outside session, no hot/cold). You can override a role, exclude a file, or fix a typo in alt/az. This reuses `read_header` and `parse_name`.

**Step 2, Pointing and sky.** Side-by-side: the formula chain (alt/az, site, time, to ICRS, to Galactic), with numbers per file, and a sky view.
- Sky view in Galactic coordinates with the Milky Way image behind it, your beam drawn as a circle at the real HPBW (about 20 deg), one marker per pointing, hot/cold marked differently, and the Galactic plane, centre and l grid. Click a pointing to see its numbers. A slider for time to show how the beam sweeps.
- Optional second view: local horizon (alt/az dome) with the Sun, Moon, Cas A and Galactic plane, useful for spotting Sun or Moon in the beam.
- Pointing offset setting (default 0) so the horn mechanical offset from your planned Sun drift scan can be applied and its effect on l,b seen.

**Step 3, Educational section.** Short, skippable chapters, each with an animation you can pause and scrub:
1. Hydrogen atom, proton and electron spin, the spin-flip and the 21.106 cm photon (rest frequency 1420.405751768 MHz).
2. Why it is rare (about 10 million years per atom) yet visible (many atoms along the line of sight).
3. Doppler shift: gas moving toward or away from us shifts the line; the frequency to velocity conversion with your numbers.
4. Galactic rotation geometry: lines of sight at several l, the tangent point, why the terminal velocity gives the rotation speed (V_t = Theta(R) - V0 sin l).
5. A spectrum is built up as the beam slides along l (the "clouds along the ray" picture).
Each chapter links to the exact formula used later in the app.

**Step 4, Processing.** One sub-step per stage, each with its own settings panel and a before/after plot:
- Reading and FFT: nfft, window, chunk length; waterfall (time vs frequency) so RFI bursts are visible.
- RFI: per-second rejection and MAD clipping thresholds, with a count of what was dropped.
- DC spike and band edges: mask width, trim fraction; show what was interpolated.
- Calibration: hot, cold, sky raw spectra; gain G and T_rx against frequency; smoothing width; T_hot and T_cold sliders; cold-field H I removal on or off.
- Final line: calibrated T_B against v_LSR, baseline window and order, smoothing, with the LSR correction shown as a number.
Flags appear inline (for example, DC inside the emission window, band edge cuts the line, cold/hot step at DC, comb spur in band).

**Step 5, Rotation curve.** Choose pointing(s) or l range, and a method:
- Tangent point, threshold edge (Clemens-style).
- Tangent point, erfc edge fit (McClure-Griffiths and Dickey 2016).
- Outer Galaxy (l > 90): tracer-distance method with the masers and Russeil catalogue (your observation3 notebook), shown with its flags.
- Later: HI4PI forward model comparison (needs the person to supply tiles).
Per method: edge-finding plot, the numbers (v_t, R, Theta, errors), and the comparison curves (Clemens 8.5/220, Reid 2019, Eilers 2019). Constants switchable live.

## 3. Architecture
- `hi_core` (pure Python package, no UI): the existing `hi_rotation.py` split into modules (io, spectra, calibration, coords, lsr, baseline, edges, rotation, reference curves) plus the observation3 tracer code. Every function returns data plus a "provenance" record (inputs, parameters, flags). This is what makes each step transparent and testable, and the library is usable without the app.
- `hi_server` (local backend, FastAPI): runs steps as cached jobs keyed by (file hash, settings). Streams progress, because a 1.3 GB file takes time. Data never leaves the machine.
- `hi_ui` (browser UI, opened by `h1explorer` on localhost): wizard, sky view, animations, plots.
- Session file `session.json`: all settings and file hashes, so any result can be reproduced and shared.
- Tests: the existing synthetic generators become the regression suite and a bundled demo dataset, so a stranger can try the app without our data.
- Open-source hygiene: MIT or BSD licence, CI, docs, citations file listing every reference and constant source.

## 4. Stack options
| Option | What it is | For | Against |
| --- | --- | --- | --- |
| A. Streamlit or Panel | Python-only app | Fastest start; reuses code directly | Custom animation and a polished sky view are awkward; reruns on every click; wizard state is clumsy |
| B. FastAPI backend plus web UI (Svelte or React) with Plotly/uPlot, Canvas/Three.js, Aladin Lite | Local server plus a real front end | Best visuals and animations; clean separation; easy to open-source and later package | More work; two languages |
| C. Desktop (PyQt/PySide) | Native app | Offline, fast plots | Hard to make animations pretty; packaging pain; fewer contributors |
| D. Solara or Voila | Notebook-in-app | Closest to current workflow | Same visual limits as A |

**Recommendation: B**, with the compute kept in a Python library so a thin Streamlit front end could be bolted on as a fallback if the front end slips. The sky view uses Aladin Lite (supports Galactic frame and all-sky surveys, but needs internet for tiles) with a bundled offline Milky Way image (Planck or HI4PI map rendered once) as fallback. Animations are hand-built in Canvas/SVG so they are scrubbable and have no heavy dependency. Packaging: `pip install` and a `h1explorer` command first; a one-click installer (PyInstaller or Tauri) only if wanted later.

## 5. Milestones
1. M0, foundation: repo, licence, package skeleton, `hi_core` split from current code with provenance records, existing synthetic test passing. 
2. M1, steps 0 to 2: session and observation table with flags; pointing table with the conversion shown; first sky view with beam circles.
3. M2, step 4: spectra, RFI, calibration and final line with all settings; match current notebook numbers on the same data (acceptance test).
4. M3, step 5: tangent-point methods, curve against Clemens and Reid; then outer-Galaxy methods ported from observation3.
5. M4, step 3: educational animations (can run in parallel with M2/M3 since they are independent).
6. M5, polish: export, session reload, demo dataset, docs, tests in CI, public release.
Suggested order if you want visible results early: M0, M1 (sky view, the "wow" piece), M2, M3, then M4 and M5.

## 6. Risks
- Large files: need streaming and caching so settings changes do not reread 1.3 GB.
- Aladin Lite offline: needs the bundled fallback.
- Scientific scope creep: the instrument has known limits (DC spike, comb spur, beam 20 deg), so the app must show flags rather than hide them.
- Open-sourcing: data files, the Russeil and Xu tables, and any figures need licence and citation checks.

## 7. Open questions for you
1. Stack: go with B (FastAPI plus web UI), or start simpler with A?
2. Who is the audience: only you, students, or the wider amateur radio-astronomy community? This sets how much explanation and how much instrument flexibility (other SDRs, other file formats than .sdriq).
3. Should it handle only your horn and RSP, or have an instrument-profile file (beam, site, hot/cold temperatures)?
4. Offline use: must everything work without internet, including the sky background?
5. Educational section: which depth (school level or physics undergraduate), and do you want the animations to use your real numbers?
6. Repo: new GitHub repo name and licence (MIT, BSD, GPL)? Should the repository be public from the start or later?
7. Platforms: Windows only (you use D:\ paths), or also Mac and Linux?
8. Should the l>90 outer-Galaxy methods be in the first release, or after the tangent-point flow works?
9. Do you want the pointing offset and Sun drift-scan calibration as a built-in tool?
