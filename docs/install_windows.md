# Install on Windows

You need Windows 10 or 11, Edge or Chrome, and about 1 GB of free disk space. After the installation the app works offline.

## 1. Python
Install Python 3.12 (64-bit) from [python.org](https://www.python.org/downloads/windows/) and tick "Add python.exe to PATH" in the installer.

## 2. The app
Open PowerShell and make a folder of its own for the app:

```
py -3.12 -m venv "$env:USERPROFILE\h1explorer-env"
```

Then install it from [PyPI](https://pypi.org/project/h1explorer/):

```
& "$env:USERPROFILE\h1explorer-env\Scripts\python.exe" -m pip install h1explorer
```

You do not need Node or Git.

## 3. The desktop icon
```
& "$env:USERPROFILE\h1explorer-env\Scripts\h1explorer.exe" shortcut
```

This puts an "H1 Explorer" icon on your desktop. It needs version 0.1.1 or newer.

## 4. Start
Double-click the icon. A black window opens, then the app in your browser. Keep the black window open while you work; closing it stops the app.

New here? Press "Try demo data" on the first screen, then open Export and press "Run every stage". The [user guide](guide.md) explains each step.

From PowerShell: `& "$env:USERPROFILE\h1explorer-env\Scripts\h1explorer.exe"`. Useful options:

| Option | What it does |
| --- | --- |
| `--data FOLDER` | offers this folder of recordings on the first screen |
| `--workspace FOLDER` | keeps new sessions here instead of `Documents\H1Explorer\sessions` |
| `--port NUMBER` | uses this port instead of a free one |
| `--no-browser` | only prints the address |
| `demo FOLDER` | writes the [demo recordings](demo.md) |
| `shortcut` | puts the icon on the desktop |

## Update or remove
To update, run the same command with `--upgrade` after `install`. To remove the app, delete the `h1explorer-env` folder and the desktop icon. Your sessions stay in `Documents\H1Explorer`.

## If something goes wrong
- **"py is not recognized"**: install Python again and tick "Add python.exe to PATH".
- **"No suitable Python runtime found"**: Python 3.12 is not installed. Install it, or use the version you have (3.11 or newer), for example `py -3.13`.
- **"invalid choice: 'shortcut'"**: the installed version is older than 0.1.1. Update it as above.
- **The browser says the page cannot be reached**: the black window was closed. Start the app again and use the page it opens.
- **The page asks for a token, or says 401**: open the full address printed in the black window, including `?token=`.
- **A file cannot be found although it is there**: Windows limits paths to 260 characters and SDRangel's file names are long. Move the recordings to a shorter folder, or turn on long paths in Windows.
- **No sky picture**: the browser needs WebGL2. Turn on hardware acceleration in its settings.
