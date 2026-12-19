# 14 Open questions and decisions

## Decided by saumya (2026-12-19)
1. Name: H1 Explorer; package and repo `h1explorer` / `h1-explorer`.
2. Licence: MIT (left to Claude; chosen for simplicity and wide reuse).
3. Workspace: one central folder per session, `Documents\H1Explorer\sessions\<session name>\` with `session.json`, `cache\`, `exports\`. The data folder is never written to, so data on an external drive stays clean and a session is retrieved by name (left to Claude).
4. File names: always the existing convention (azimuth from north). No `degSouth` handling.
5. Sky background: ship both the H I map and the optical Milky Way, with a toggle.
6. Sun drift-scan pointing tool: later (backlog item, see below).
7. Work moves to a private GitHub repository.

## Backlog (after v1)
- Sun drift-scan pointing tool (port `hi_rotation_curve/pointing/sim.py`; reads SDRangel Radio Astronomy radiometer CSV; outputs horn offset and HPBW into the instrument profile).
- Frequency-switching calibration; hot/cold at start and end (linear gain in time).
- HI4PI forward-model comparison; beam-smearing correction.
- One-click Windows installer.

## For the developer to resolve before coding the affected module (no input from saumya needed)
- Exact Reid et al. 2019 rotation-curve form for the reference line (06 section 7).
- Licence and redistribution terms of each bundled asset (11 section 4; 13 section 5).
- edge_fraction at 4 MS/s (only verified at 2.4 MS/s).
- Default emission ranges for quadrants III and IV (05 section 3, marked unverified).
- History dates in 12 chapter 8 checked against sources.
