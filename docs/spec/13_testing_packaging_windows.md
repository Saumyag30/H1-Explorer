# 13 Testing, demo data, packaging, Windows, offline

## 1. Tests
| Level | Tool | Content |
| --- | --- | --- |
| Core unit | pytest | Every function in 01-06 with the acceptance values given in those files |
| Regression vs notebooks | pytest | Synthetic files from `tests/synthetic_test.py`, `observation2/tests/make_synthetic_obs2.py`, `observation3/tests/make_synthetic_obs3.py` (and `_fc` variant at 4 MS/s, 1421.5 MHz). Outputs must match `hi_rotation.py` and the v3 / obs3 v2 notebooks |
| Real-data check (local only, not CI) | pytest marker `realdata` | Points at saumya's folders via env var `HI_REAL_DATA`; compares with recorded results in memory (e.g. Observation3 pointing table) |
| Server | pytest + httpx | Full flow on synthetic session; token; loopback only |
| UI unit | Vitest + Testing Library | Settings panel generation, flag list, timeline, projections |
| End-to-end | Playwright (Chromium and Edge) | New session -> Step 6 export on demo data; screenshots of sky views |
| No network | pytest fixture | Monkeypatch `socket.connect` to fail for any non-loopback address during the whole test session |
| Performance | pytest-benchmark | 66 s, 2.4 MS/s, 16-bit file spectra in < 30 s on a 4-core laptop; cached < 0.5 s |

CI: GitHub Actions on windows-latest (primary) and ubuntu-latest. Python 3.11 and 3.12. Node 20 LTS for the front-end build.

## 2. Demo data
- `h1explorer demo` generates a small synthetic session (about 8 files x 4 s, 16-bit, 2.4 MS/s) into a chosen folder, with known answers (edge at +60 km/s, components at 0, -50, -95 km/s, a DC offset, an RFI burst, the +810 kHz ripple). Size about 300 MB, so generated, not shipped.
- "Try demo data" on the welcome screen runs it.
- Real data are never bundled.

## 3. Packaging
Phase 1 (M5): Python package.
- `pip install h1explorer` (wheel contains the built front end in `h1explorer/web/` and all data assets). Then `h1explorer` opens the browser.
- Windows instructions: install Python 3.12 from python.org (tick "Add to PATH"), `py -m venv %USERPROFILE%\h1explorer-env`, activate, `pip install h1explorer`. Then `h1explorer shortcut` for the desktop icon (0.1.1).
- Users never need Node; only developers do.
Phase 2 (after M5, optional): one-click Windows installer.
- PyInstaller one-folder build of the server plus web assets, wrapped by Inno Setup into `H1Explorer-Setup.exe`; Start menu shortcut launches the server and the default browser. Unsigned at first, so Windows SmartScreen will warn; code signing is a later decision.
- Alternative later: Tauri shell for a native window (needs Rust toolchain; not in v1).

## 4. Windows specifics
- Paths with spaces and drive letters (e.g. `D:\RadioAstronomy Observations\RotationCurve`) must work everywhere; tests include such a path.
- Long paths: use `pathlib`; document enabling long paths if file names exceed 260 characters (SDRangel names are long).
- File locking: always close memmaps and file handles; never keep a file open between requests.
- Multiprocessing uses spawn: worker functions top-level, `freeze_support()` in `__main__`.
- Bind to 127.0.0.1 only, so Windows Firewall does not prompt.
- Open folder: `os.startfile(path)`.
- RAM: 24-bit files are about 1.3 GB; streaming keeps use under 500 MB per worker. Default workers = min(4, cpus - 1); setting available.
- Browser: Edge or Chrome (WebGL2). Firefox supported. No Internet Explorer.

## 5. Offline rules (the catches, answered)
1. No sky survey tiles from the internet: textures are bundled (11 section 4). This is why Aladin Lite is not used.
2. astropy time data (IERS): auto-download disabled; bundled tables used; negligible effect (04 section 4). Manual update button is the only network action, and it is user-triggered.
3. Sun and Moon: astropy built-in ephemeris (offline).
4. All JS, CSS, fonts (Inter, JetBrains Mono), KaTeX and Plotly are bundled; no CDN links. A build check fails if `index.html` or any bundle references `http`.
5. Catalogues (Xu 2023, Russeil 2003, Clemens 1985) bundled with citations; redistribution licences checked before the public release.
6. HI4PI comparison spectra (later method) need the user to download tiles; the app explains how and works without them.
7. No update checks, no telemetry, no crash reporting.

## 6. Open-source release checklist (M5)
LICENSE (MIT, to confirm), THIRD_PARTY.md listing every bundled asset and its licence, CITATION.cff, CONTRIBUTING.md, code of conduct, docs site (MkDocs, built offline into the repo), example screenshots, issue templates, version tag, PyPI release.

## 7. As built (M5)
- CI builds the wheel with the front end inside, installs it on a fresh Windows runner as in `docs/install_windows.md`, and runs `tools/smoke_test.py` from demo data to an export in a path with spaces.
- `tests/conftest.py` makes any connection to another machine fail the test that opens it.
- Demo recordings hold nine blocks of 2^20 samples (3.93 s of the nominal 4 s), 302 MB in all.
- Desktop icon (0.1.1): `h1explorer shortcut` writes "H1 Explorer.lnk" to the Windows desktop; CI makes it on Windows and reads it back.
- Not done: Playwright in CI, the performance benchmark, the Windows installer (phase 2).
- Version 0.1.0 was published on PyPI on 2026-12-24. `.github/workflows/release.yml` publishes a tagged version after the owner approves it (`docs/releasing.md`). The terms of the bundled data were checked on 2026-12-24; the Russeil 2003 table is left out of 0.1.0, because neither VizieR nor A&A says whether an extract may be redistributed in a package, and permission was asked for. To bring it back, revert the commit "Leave the Russeil 2003 table out of 0.1.0".
