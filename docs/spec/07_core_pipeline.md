# 07 Core: pipeline, provenance, cache, session, export

Modules: `core/pipeline.py`, `core/provenance.py`, `core/cache.py`, `core/session.py`, `core/export.py`

## 1. Step graph
```
scan (01) -> pointing (04) -> spectra (02) -> diagnostic (02) -> calibration (03) -> line (05) -> rotation (06) -> export (07)
```
- Each node: `key`, `depends_on`, `settings_model`, `run(inputs, settings, progress, cancel) -> StepResult`.
- `StepResult = {data, flags, provenance, status}` where status is "ok" | "warning" | "error" | "stale".
- Changing a setting marks that node and everything downstream "stale". Nothing reruns until the user presses Run (or "auto-run" is on for cheap steps: pointing, calibration, line, rotation). Spectra never auto-run (slow).
- Per-pointing granularity: spectra and line run per file, so editing one pointing's baseline reruns only that pointing.

## 2. Provenance
Every StepResult carries Provenance (00 section 6). The UI "How was this computed?" drawer renders: function name, formula (LaTeX via KaTeX, bundled), settings with changed values highlighted, input hashes, references, run time.

## 3. Cache (cache.py)
- Location: `<workspace>/cache/<step>/<key>.npz` plus a JSON sidecar with provenance.
- Key: sha256 of (step key, app version major.minor, input content keys, the subset of settings that step declares as affecting it).
- File content key = (absolute path, size, mtime_ns); full hashing of GB files is too slow.
- "Clear cache" button per step and global; show cache size.

## 4. Session file (session.py)
- `session.json` in the workspace: the Session model (00 section 6). Saved automatically after every change (debounced 1 s), with the previous 20 versions kept as `session.<n>.json` for undo.
- Load: validate schema_version; migrations live in `session_migrations.py`.
- If a data file moved, offer "relink folder".

## 5. Export (export.py)
Writes into `<workspace>/exports/<timestamp>/`:
- `summary.csv` (one row per pointing; same columns as current `run_analysis.py` plus flags), `rotation_points.csv` (06 section 9), `obs3_outer_results.csv`-style per-object table for the outer method.
- Figures as PNG (300 dpi) and SVG: sky map, calibration, each spectrum, rotation curve. Server renders them with matplotlib so they match across machines (the UI also offers Plotly's own PNG save).
- `session.json` copy, `provenance.json` (all steps), `methods.md`: an auto-written methods paragraph with every setting and its source, plus reference list (BibTeX in `references.bib`).
- Optional: a self-contained HTML report (static Plotly figures) for sharing.

## 6. Tests
- Changing baseline_order marks line and rotation stale but not spectra.
- Same session.json on a second machine gives identical CSVs.
