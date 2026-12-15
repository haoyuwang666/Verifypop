"""Start-with-Windows via HKCU\\...\\Run (per-user, no admin rights needed)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE = "VerifyPop"
RUN_SCRIPT = Path(__file__).resolve().parent.parent / "run.pyw"


def _pythonw() -> str:
    exe = Path(sys.executable)
    candidate = exe.with_name("pythonw.exe")
    return str(candidate if candidate.exists() else exe)


def command() -> str:
    return f'"{_pythonw()}" "{RUN_SCRIPT}" --background'


def is_enabled() -> bool:
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, VALUE)
            return True
    except OSError:
        return False


def set_enabled(on: bool) -> None:
    if sys.platform != "win32":
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, VALUE, 0, winreg.REG_SZ, command())
        else:
            try:
                winreg.DeleteValue(k, VALUE)
            except FileNotFoundError:
                pass
    # Remove the old Start-up folder launcher from earlier versions so it can't start twice.
    old = Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs\Startup\VerifyPop.bat"
    if old.exists():
        try:
            old.unlink()
        except OSError:
            pass


def refresh() -> None:
    """Keep the registered command pointing at this copy of the app (e.g. after moving the folder)."""
    if is_enabled():
        set_enabled(True)
