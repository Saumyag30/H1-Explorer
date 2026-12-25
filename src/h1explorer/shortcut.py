"""`h1explorer shortcut`: an icon on the Windows desktop that starts this installed copy."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import sysconfig
from importlib import resources
from pathlib import Path

# Paths travel as environment variables, so no path is ever read as PowerShell code. GetFolderPath also finds a Desktop kept in OneDrive.
SCRIPT = """
$ErrorActionPreference = 'Stop'
$folder = $env:H1_FOLDER
if (-not $folder) { $folder = [Environment]::GetFolderPath('Desktop') }
$link = Join-Path $folder 'H1 Explorer.lnk'
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$s.TargetPath = $env:H1_TARGET
$s.IconLocation = $env:H1_ICON
$s.WorkingDirectory = $env:USERPROFILE
$s.Description = 'H1 Explorer: 21 cm hydrogen analysis'
$s.Save()
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Write-Output $link
"""


def program() -> Path:
    """The h1explorer.exe that belongs to the Python running now."""
    exe = Path(sysconfig.get_path("scripts")) / "h1explorer.exe"
    if exe.is_file():
        return exe
    found = shutil.which("h1explorer")
    if not found:
        raise FileNotFoundError(f"h1explorer.exe was not found in {exe.parent}")
    return Path(found)


def make_shortcut(folder: Path | None = None) -> Path:
    """Writes "H1 Explorer.lnk" to `folder` (default: the desktop), replacing an older one, and returns its path."""
    if sys.platform != "win32":
        raise OSError("the desktop icon is only made on Windows; elsewhere start the app with the command h1explorer")
    icon = Path(str(resources.files("h1explorer") / "data" / "icons" / "h1explorer.ico"))
    env = {**os.environ, "H1_TARGET": str(program()), "H1_ICON": str(icon), "H1_FOLDER": str(folder.resolve()) if folder else ""}
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", SCRIPT], env=env, capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise OSError(f"Windows could not make the icon: {r.stderr.strip()}")
    return Path(r.stdout.strip())
