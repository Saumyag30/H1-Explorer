# H1 Explorer

An interactive, step-by-step app for analysing 21 cm neutral-hydrogen (H I) observations from small radio telescopes: from raw IQ recordings to calibrated H I spectra and the rotation curve of the Milky Way.

[![Moving preview of the H1 Explorer film: a hydrogen atom, the hydrogen sky, a horn antenna and the app](https://raw.githubusercontent.com/Saumyag30/H1-Explorer/main/docs/media/h1_explorer_opener.webp)](https://github.com/Saumyag30/H1-Explorer/blob/main/docs/media/h1_explorer_opener.mp4)

[Watch the film with sound](https://github.com/Saumyag30/H1-Explorer/blob/main/docs/media/h1_explorer_opener.mp4) (43 seconds) · [User guide](https://github.com/Saumyag30/H1-Explorer/blob/main/docs/guide.md) · [PyPI](https://pypi.org/project/h1explorer/)

## What it does
1. Choose a folder of recordings and check each file.
2. See where the telescope pointed, on the Milky Way in visible light or in hydrogen.
3. Learn how the 21 cm line is made and measured, in eight animated chapters.
4. Process: FFT, interference, masks, hot/cold calibration, baseline, hydrogen line.
5. Build the rotation curve with one of three methods and compare it with published curves.
6. Export tables, figures, the session, and a methods text with the source of every setting.

![The Rotation step](https://raw.githubusercontent.com/Saumyag30/H1-Explorer/main/docs/img/rotation.jpg)

It runs on your own computer, works offline, and never changes your recordings.

## Install on Windows
You need Windows 10 or 11, Edge or Chrome, and about 1 GB of free disk space. You do not need Git or Node.

1. Install **Python 3.12** (64-bit) from [python.org](https://www.python.org/downloads/windows/). In the installer, tick "Add python.exe to PATH".
2. Open **PowerShell** from the Start menu and paste these three lines. They put the app in a folder of its own, `h1explorer-env`, and an icon on your desktop:

```powershell
py -3.12 -m venv "$env:USERPROFILE\h1explorer-env"
& "$env:USERPROFILE\h1explorer-env\Scripts\python.exe" -m pip install h1explorer
& "$env:USERPROFILE\h1explorer-env\Scripts\h1explorer.exe" shortcut
```

3. Double-click **H1 Explorer** on the desktop. A black window opens, then the app in your browser. Keep the black window open while you work; closing it stops the app.

If something goes wrong, see the [Windows guide](https://github.com/Saumyag30/H1-Explorer/blob/main/docs/install_windows.md#if-something-goes-wrong).

## First steps
- **No telescope yet?** Press "Try demo data" on the first screen. It makes 8 artificial recordings (about 300 MB) with [known answers](https://github.com/Saumyag30/H1-Explorer/blob/main/docs/demo.md). Then open Export and press "Run every stage".
- **Your own recordings:** press "Choose data folder" and pick the folder with your `.sdriq` files. The [user guide](https://github.com/Saumyag30/H1-Explorer/blob/main/docs/guide.md) explains the file names and every step.
- Your sessions and exports are saved in `Documents\H1Explorer`.

## Update or remove
```powershell
& "$env:USERPROFILE\h1explorer-env\Scripts\python.exe" -m pip install --upgrade h1explorer
```
To remove the app, delete the `h1explorer-env` folder and the desktop icon. Your sessions stay.

## Linux and macOS
With Python 3.11 or newer. The app is tested on Windows and Linux, not on macOS.
```
python3 -m venv h1explorer-env
h1explorer-env/bin/python -m pip install h1explorer
h1explorer-env/bin/h1explorer
```

## Design
Transparent (every number shows its formula and inputs), flexible (every setting visible and editable), offline, local data only, Windows first.

Stack: Python (numpy, scipy, astropy, matplotlib) core library, local FastAPI server, React + TypeScript + three.js front end.

## Specification
Start with [docs/spec/00_overview.md](https://github.com/Saumyag30/H1-Explorer/blob/main/docs/spec/00_overview.md). One file per module; [docs/spec/14_open_questions.md](https://github.com/Saumyag30/H1-Explorer/blob/main/docs/spec/14_open_questions.md) lists decisions and the backlog.

## Licence
The code is MIT, see [LICENSE](https://github.com/Saumyag30/H1-Explorer/blob/main/LICENSE). The bundled images and catalogues are separate works with their own terms:

- Optical Milky Way image: ESA/Gaia/DPAC, [CC BY-SA 3.0 IGO](https://creativecommons.org/licenses/by-sa/3.0/igo/), resampled.
- Hydrogen image: made from the HI4PI survey (HI4PI Collaboration 2016, A&A 594, A116), which may be reproduced for scientific and educational purposes.
- Maser distances: Xu et al. 2023, ApJ 947, 54, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- The film uses the Milky Way image, so it is shared under [CC BY-SA 3.0 IGO](https://creativecommons.org/licenses/by-sa/3.0/igo/) as well.

[THIRD_PARTY.md](https://github.com/Saumyag30/H1-Explorer/blob/main/THIRD_PARTY.md) has the full credits, the changes we made and the sources of these terms.

## Running (development)
```
python -m pip install -e ".[dev]"
cd frontend && npm ci && npm run build && cd ..
h1explorer            # starts the local server and opens the browser
```
`npm run build` writes the UI into `src/h1explorer/web/`. Node is only needed to build it.

See [CONTRIBUTING.md](https://github.com/Saumyag30/H1-Explorer/blob/main/CONTRIBUTING.md) for the rules and the tests.
