# Contributing

Bug reports, recordings from other telescopes and corrections of the science are all welcome. Open an issue first for anything larger than a small fix.

## Set up
You need Python 3.11 or newer and Node 20.
```
python -m pip install -e ".[dev]"
cd frontend && npm ci && npm run build && cd ..
h1explorer
```

## Rules
- **Science first.** Every default and formula needs a source, in the setting's description or in `docs/spec`. Do not add a default without one.
- Core functions (`src/h1explorer/core`) are pure and typed. Only `cache.py`, `session.py`, `demo.py` and `export.py` write files.
- Frequencies are in Hz, velocities in km/s (radio definition, positive is receding), temperatures in K, distances in kpc. Masks are True where data are usable.
- No network access and no telemetry. A test fails on any connection to another machine.
- Never write into the user's data folder.
- New bundled data needs an entry in `THIRD_PARTY.md` with its licence.

## Check
```
python -m pytest -q
cd frontend && npm test && npm run build && npm run check-offline
```
`python tools/smoke_test.py PATH_TO_H1EXPLORER` runs an installed copy from demo data to an export. The docs build with `pip install -e ".[docs]"` and `mkdocs serve`.

## Other receivers
A reader for a new file format implements `IQReader` (`core/io/base.py`) and is registered in `core/io/scan.py`. The telescope itself is described by a TOML profile in `src/h1explorer/data/profiles`.

By contributing you agree that your work is released under the MIT licence. Please follow the [code of conduct](CODE_OF_CONDUCT.md).
