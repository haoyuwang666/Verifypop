"""Sign in with Microsoft (Outlook.com, Hotmail, Microsoft 365 school/work accounts).

Uses MSAL's browser sign-in, then reads mail over IMAP with an OAuth token
(XOAUTH2), so push (IMAP IDLE) keeps working. Tokens are cached in
%APPDATA%\\VerifyPop\\ms_tokens.bin, encrypted with Windows DPAPI.

The app needs one Microsoft Entra "app registration" (done once by whoever
distributes VerifyPop, not by each user); see MICROSOFT_SETUP.md. Its
Application (client) ID goes in CLIENT_ID below, or in config.json as
"ms_client_id".
"""
from __future__ import annotations

import sys
import threading

from . import config

# Paste the Application (client) ID of your app registration here (see MICROSOFT_SETUP.md).
CLIENT_ID = ""

AUTHORITY = "https://login.microsoftonline.com/common"   # personal + work/school accounts
SCOPES = ["https://outlook.office.com/IMAP.AccessAsUser.All"]  # MSAL adds offline_access itself
IMAP_HOST = "outlook.office365.com"
CACHE_PATH = config.CONFIG_DIR / "ms_tokens.bin"

_lock = threading.Lock()
_app = None
_cache = None


class SignInRequired(Exception):
    pass


def client_id() -> str:
    return (config.load().get("ms_client_id") or CLIENT_ID).strip()


def is_configured() -> bool:
    return bool(client_id())


# -- encrypted token cache
def _protect(data: bytes) -> bytes:
    if sys.platform == "win32":
        import win32crypt
        return win32crypt.CryptProtectData(data, "VerifyPop", None, None, None, 0)
    return data


def _unprotect(data: bytes) -> bytes:
    if sys.platform == "win32":
        import win32crypt
        return win32crypt.CryptUnprotectData(data, None, None, None, 0)[1]
    return data


def _get_app():
    global _app, _cache
    import msal
    if _app is None:
        _cache = msal.SerializableTokenCache()
        if CACHE_PATH.exists():
            try:
                _cache.deserialize(_unprotect(CACHE_PATH.read_bytes()).decode("utf-8"))
            except Exception:
                pass   # unreadable cache: the user simply signs in again
        _app = msal.PublicClientApplication(client_id(), authority=AUTHORITY, token_cache=_cache)
    return _app


def _save():
    if _cache is not None and _cache.has_state_changed:
        config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CACHE_PATH.write_bytes(_protect(_cache.serialize().encode("utf-8")))


def sign_in() -> str:
    """Open the browser for Microsoft sign-in. Returns the signed-in email address."""
    if not is_configured():
        raise RuntimeError("Microsoft sign-in isn't set up yet (no client ID). See MICROSOFT_SETUP.md.")
    with _lock:
        app = _get_app()
        result = app.acquire_token_interactive(SCOPES, prompt="select_account", timeout=300)
        _save()
    if "access_token" not in result:
        raise RuntimeError(result.get("error_description") or result.get("error") or "sign-in was cancelled")
    claims = result.get("id_token_claims") or {}
    return claims.get("preferred_username") or claims.get("email") or ""


def access_token(username: str) -> str:
    """A fresh access token for this account, refreshed silently. Raises SignInRequired if that fails."""
    with _lock:
        app = _get_app()
        accounts = app.get_accounts(username=username) or []
        result = app.acquire_token_silent(SCOPES, account=accounts[0]) if accounts else None
        _save()
    if not result or "access_token" not in result:
        raise SignInRequired(f"Sign in again for {username}")
    return result["access_token"]


def sign_out(username: str) -> None:
    with _lock:
        app = _get_app()
        for acct in app.get_accounts(username=username) or []:
            app.remove_account(acct)
        _save()
