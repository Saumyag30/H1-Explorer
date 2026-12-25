"""The desktop icon. On Windows the shortcut is really made and read back."""

import os
import subprocess
import sys
from importlib import resources

import pytest
from PIL import Image

from h1explorer.__main__ import main
from h1explorer.shortcut import make_shortcut


def test_the_icon_ships_in_every_size_windows_asks_for():
    with Image.open(str(resources.files("h1explorer") / "data" / "icons" / "h1explorer.ico")) as im:
        assert {16, 32, 48, 256} <= {w for w, _ in im.info["sizes"]}


@pytest.mark.skipif(sys.platform == "win32", reason="message for the other systems")
def test_other_systems_get_a_reason(capsys):
    with pytest.raises(SystemExit) as e:
        main(["shortcut"])
    assert e.value.code == 2 and "only made on Windows" in capsys.readouterr().err


@pytest.mark.skipif(sys.platform != "win32", reason="needs Windows")
def test_shortcut_points_at_this_installation(tmp_path):
    folder = tmp_path / "it's a Desktop $x"           # characters that PowerShell would read as code
    folder.mkdir()
    link = make_shortcut(folder)
    assert make_shortcut(folder) == link and [p.name for p in folder.iterdir()] == ["H1 Explorer.lnk"]
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK); $s.TargetPath; $s.IconLocation"],
                       env={**os.environ, "LNK": str(link)}, capture_output=True, text=True, check=True)
    target, icon = r.stdout.strip().splitlines()
    assert target.lower().endswith("h1explorer.exe") and "h1explorer.ico" in icon.lower()
