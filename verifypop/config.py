"""Settings stored in %APPDATA%\\VerifyPop\\config.json. Passwords go to Windows Credential Manager."""
from __future__ import annotations

import json
import os
from pathlib import Path

APP_NAME = "VerifyPop"
CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home() / ".config")) / APP_NAME
CONFIG_PATH = CONFIG_DIR / "config.json"
LOG_PATH = CONFIG_DIR / "verifypop.log"

# Provider presets for the setup window. "help" is shown to the user.
PRESETS = {
    "Gmail": {
        "host": "imap.gmail.com",
        "help": "Turn on 2-Step Verification, then create an App Password at "
                "myaccount.google.com/apppasswords and paste it below (not your normal password).",
        "url": "https://myaccount.google.com/apppasswords",
    },
    "Outlook / Microsoft account": {
        "type": "microsoft",
        "help": "Works with Outlook.com, Hotmail, Live and Microsoft 365 school or work accounts. "
                "Click \u201cSign in with Microsoft\u201d, pick your account in the browser and allow access. "
                "No password is stored.",
    },
}

DEFAULTS = {
    "accounts": [],
    "poll_seconds": 5,
    "popup_seconds": 90,
    "auto_copy_code": True,
    "play_sound": True,
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, encoding="utf-8") as fh:
            cfg.update(json.load(fh))
    # The classic-Outlook (COM) source was replaced by "Sign in with Microsoft".
    cfg["accounts"] = [a for a in cfg.get("accounts", []) if a.get("type") != "outlook"]
    return cfg


def save(cfg: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=2)


def get_password(account: dict) -> str | None:
    if account.get("password"):
        return account["password"]
    try:
        import keyring
        return keyring.get_password(APP_NAME, account["user"])
    except Exception:
        return None


def set_password(account: dict, password: str) -> None:
    """Store in Windows Credential Manager when possible, else in the config file."""
    try:
        import keyring
        keyring.set_password(APP_NAME, account["user"], password)
        account.pop("password", None)
    except Exception:
        account["password"] = password
