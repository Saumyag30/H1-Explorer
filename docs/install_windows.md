# Install on Windows

You need Windows 10 or 11, Edge or Chrome, and about 1 GB of free disk space. After the installation the app works offline.

## 1. Python
Install Python 3.12 (64-bit) from [python.org](https://www.python.org/downloads/windows/) and tick "Add python.exe to PATH" in the installer.

## 2. The app
Open PowerShell and make a folder of its own for the app:

```
py -3.12 -m venv "$env:USERPROFILE\h1explorer-env"
```

Then install it. Version 0.1.0 is not on PyPI yet, so give the path of the wheel file (`h1explorer-0.1.0-py3-none-any.whl`):

```
& "$env:USERPROFILE\h1explorer-env\Scripts\python.exe" -m pip install "C:\path\to\h1explorer-0.1.0-py3-none-any.whl"
```

After the first PyPI release, `h1explorer` in place of the path will do. You do not need Node or Git.

## 3. Start
Save [start_h1explorer.bat](start_h1explorer.bat) to your Desktop and double-click it. A black window opens, then the app in your browser. Keep the window open while you work; closing it stops the app.

From PowerShell: `& "$env:USERPROFILE\h1explorer-env\Scripts\h1explorer.exe"`. Useful options:

| Option | What it does |
| --- | --- |
| `--data FOLDER` | offers this folder of recordings on the first screen |
| `--workspace FOLDER` | keeps new sessions here instead of `Documents\H1Explorer\sessions` |
| `--port NUMBER` | uses this port instead of a free one |
| `--no-browser` | only prints the address |
| `demo FOLDER` | writes the [demo recordings](demo.md) |

## Update or remove
Install a newer wheel with the same command. To remove the app, delete the `h1explorer-env` folder. Your sessions stay in `Documents\H1Explorer`.

## If something goes wrong
- **"py is not recognized"**: install Python again and tick "Add python.exe to PATH".
- **The browser says the page cannot be reached**: the black window was closed. Start the app again and use the page it opens.
- **The page asks for a token, or says 401**: open the full address printed in the black window, including `?token=`.
- **A file cannot be found although it is there**: Windows limits paths to 260 characters and SDRangel's file names are long. Move the recordings to a shorter folder, or turn on long paths in Windows.
- **No sky picture**: the browser needs WebGL2. Turn on hardware acceleration in its settings.
