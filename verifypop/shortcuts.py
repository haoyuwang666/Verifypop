"""Create Desktop and Start Menu shortcuts. Run once: python -m verifypop.shortcuts"""
from __future__ import annotations

import sys
from pathlib import Path

from .autostart import RUN_SCRIPT, _pythonw
from .icon import ICO_PATH, write_ico

NAME = "VerifyPop.lnk"


def _folders():
    import win32com.client
    shell = win32com.client.Dispatch("WScript.Shell")
    # SpecialFolders follows OneDrive-redirected desktops.
    return shell, [Path(shell.SpecialFolders("Desktop")), Path(shell.SpecialFolders("Programs"))]


def create() -> list[Path]:
    try:
        write_ico()
    except Exception as e:
        print(f"Could not create icon: {e}")
    shell, folders = _folders()
    made = []
    for folder in folders:
        path = folder / NAME
        lnk = shell.CreateShortcut(str(path))
        lnk.TargetPath = _pythonw()
        lnk.Arguments = f'"{RUN_SCRIPT}"'
        lnk.WorkingDirectory = str(RUN_SCRIPT.parent)
        if ICO_PATH.exists():
            lnk.IconLocation = str(ICO_PATH)
        lnk.Description = "VerifyPop - verification code pop-ups"
        lnk.Save()
        made.append(path)
    return made


def remove() -> None:
    _, folders = _folders()
    for folder in folders:
        (folder / NAME).unlink(missing_ok=True)


if __name__ == "__main__":
    if "--remove" in sys.argv:
        remove()
        print("Shortcuts removed.")
    else:
        for p in create():
            print(f"Created {p}")
