"""Mail sources: IMAP accounts and the classic Outlook desktop app.

Each source runs in its own thread and calls `on_finding(Finding)` for every
new email that looks like a verification email.
"""
from __future__ import annotations

import email
import imaplib
import logging
import select
import socket
import threading
import time
from email import policy

from .extractor import Finding, analyze, analyze_message

log = logging.getLogger("verifypop")

# Some Chinese providers (163/126/yeah) refuse to SELECT unless the client sends an IMAP ID first.
imaplib.Commands.setdefault("ID", ("AUTH", "SELECTED", "NONAUTH"))
NEEDS_ID = ("163.com", "126.com", "yeah.net", "188.com")


QUICK_CHECK = 2   # seconds between our own checks while the server is in IDLE (push) mode


try:
    from .msauth import SignInRequired as SignInExpired
except Exception:          # msal not installed
    class SignInExpired(Exception):
        pass


class Source(threading.Thread):
    def __init__(self, name: str, on_finding, on_status, poll_seconds: int = 5):
        super().__init__(daemon=True, name=f"source-{name}")
        self.label = name
        self.on_finding = on_finding
        self.on_status = on_status
        self.poll_seconds = max(2, int(poll_seconds))
        self.stop_event = threading.Event()
        self.paused = threading.Event()

    def stop(self):
        self.stop_event.set()

    def emit(self, finding: Finding):
        if self.paused.is_set():
            return
        finding.extra["account"] = self.label
        if finding.useful:
            delay = finding.extra.get("delay")
            log.info("[%s] code=%s link=%s subject=%r%s", self.label, finding.code,
                     bool(finding.link), finding.subject,
                     f" (shown {delay} s after the mail server received it)" if delay else "")
            self.on_finding(finding)
        else:
            log.info("[%s] skipped (not a code or verify link): %r", self.label, finding.subject)


class ImapSource(Source):
    def __init__(self, cfg: dict, password: str, on_finding, on_status, poll_seconds=5):
        super().__init__(cfg.get("name") or cfg["user"], on_finding, on_status, poll_seconds)
        self.host = cfg["host"]
        self.port = int(cfg.get("port", 993))
        self.user = cfg["user"]
        self.password = password
        self.folders = cfg.get("folders") or ["INBOX"]
        self.auth = cfg.get("auth", "password")
        self.last_uid: dict[str, int] = {}
        self.conn = None
        self.mode = None

    # -- connection helpers
    def _connect(self) -> imaplib.IMAP4_SSL:
        conn = imaplib.IMAP4_SSL(self.host, self.port, timeout=30)
        if self.auth == "microsoft":
            from . import msauth
            token = msauth.access_token(self.user)
            conn.authenticate("XOAUTH2", lambda _: f"user={self.user}\x01auth=Bearer {token}\x01\x01".encode())
        else:
            conn.login(self.user, self.password)
        if self.host.endswith(NEEDS_ID):
            try:
                conn._simple_command("ID", '("name" "VerifyPop" "version" "1.0" "vendor" "VerifyPop")')
            except Exception:
                pass
        return conn

    def _max_uid(self, conn) -> int:
        typ, data = conn.uid("SEARCH", None, "ALL")
        uids = [int(x) for x in (data[0] or b"").split()] if typ == "OK" else []
        return max(uids) if uids else 0

    def _new_uids(self, conn, folder) -> list[int]:
        last = self.last_uid[folder]
        typ, data = conn.uid("SEARCH", None, f"UID {last + 1}:*")
        if typ != "OK":
            return []
        return sorted(u for u in (int(x) for x in (data[0] or b"").split()) if u > last)

    def _fetch(self, conn, uid) -> email.message.Message | None:
        # BODY.PEEK so the message is NOT marked as read.
        typ, data = conn.uid("FETCH", str(uid), "(INTERNALDATE BODY.PEEK[])")
        if typ != "OK":
            return None
        for item in data:
            if isinstance(item, tuple) and len(item) > 1:
                msg = email.message_from_bytes(item[1], policy=policy.compat32)
                try:   # how long after the mail server received it did we see it?
                    t = imaplib.Internaldate2tuple(item[0])
                    if t:
                        msg["X-VerifyPop-Delay"] = f"{max(0.0, time.time() - time.mktime(t)):.1f}"
                except Exception:
                    pass
                return msg
        return None

    def test_login(self) -> None:
        conn = self._connect()
        conn.select(self.folders[0], readonly=True)
        conn.logout()

    # -- IMAP IDLE (server push)
    def _supports_idle(self, conn) -> bool:
        return "IDLE" in getattr(conn, "capabilities", ()) and len(self.folders) == 1

    def _idle_wait(self, conn) -> None:
        """Enter IDLE and return when the server pushes a change or after QUICK_CHECK seconds.

        Gmail's IDLE push can lag 10+ seconds behind delivery, so we also leave IDLE every
        QUICK_CHECK seconds and look for new mail ourselves. Each cycle is a few tiny commands.
        Nothing can be missed: every cycle ends with DONE and a fresh UID SEARCH.
        """
        tag = conn._new_tag()
        conn.tagged_commands.pop(tag, None)
        conn.send(tag + b" IDLE\r\n")
        while True:
            line = conn.readline()
            if not line:
                raise ConnectionError("server closed the connection")
            if line.startswith(b"+"):
                break
            if line.startswith(tag):
                raise imaplib.IMAP4.error(f"IDLE refused: {line!r}")
        # Wait for the server to say something, without a blocking read (select + TLS buffer check).
        deadline = time.monotonic() + QUICK_CHECK
        while not self.stop_event.is_set():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            sock = conn.sock
            if getattr(sock, "pending", lambda: 0)():
                break
            readable, _, _ = select.select([sock], [], [], min(remaining, 0.5))
            if readable:
                break
        conn.send(b"DONE\r\n")
        while True:
            line = conn.readline()
            if not line:
                raise ConnectionError("server closed the connection")
            if line.startswith(b"* BYE"):
                raise ConnectionError("server said BYE")
            if line.startswith(tag):
                return

    def stop(self):
        super().stop()
        conn = self.conn
        if conn is not None:          # wake a thread blocked in IDLE (it cleans up itself)
            try:
                conn.sock.shutdown(socket.SHUT_RDWR)
            except Exception:
                pass

    def _check_new(self, conn, reselect: bool):
        for folder in self.folders:
            if folder not in self.last_uid:
                continue
            if reselect:
                conn.select(f'"{folder}"', readonly=True)   # refreshes mailbox state when polling
            for uid in self._new_uids(conn, folder):
                self.last_uid[folder] = uid
                msg = self._fetch(conn, uid)
                if msg is not None:
                    try:
                        finding = analyze_message(msg)
                        finding.extra["delay"] = msg.get("X-VerifyPop-Delay")
                        self.emit(finding)
                    except Exception:
                        log.exception("[%s] failed to analyze uid %s", self.label, uid)

    def run(self):
        backoff = 5
        while not self.stop_event.is_set():
            conn = None
            try:
                conn = self.conn = self._connect()
                for folder in self.folders:
                    typ, _ = conn.select(f'"{folder}"', readonly=True)
                    if typ == "OK" and folder not in self.last_uid:
                        self.last_uid[folder] = self._max_uid(conn)
                idle = self._supports_idle(conn)
                self.mode = "push" if idle else "poll"
                self.on_status(self.label, "connected (instant)" if idle
                               else f"connected (checks every {self.poll_seconds} s)")
                log.info("[%s] connected to %s, %s", self.label, self.host,
                         "using IDLE push" if idle else f"polling every {self.poll_seconds}s")
                backoff = 1   # if a long-lived connection drops (token expiry etc.), reconnect at once
                self._check_new(conn, reselect=False)   # anything that arrived while reconnecting
                while not self.stop_event.is_set():
                    if idle:
                        self._idle_wait(conn)
                    else:
                        self.stop_event.wait(self.poll_seconds)
                    if self.stop_event.is_set():
                        break
                    self._check_new(conn, reselect=True)   # a fresh EXAMINE makes Gmail show new mail sooner
            except SignInExpired as e:
                log.error("[%s] %s", self.label, e)
                self.on_status(self.label, "error: sign in again (remove and re-add this account)")
                backoff = 300
            except imaplib.IMAP4.error as e:
                msg = str(e)
                log.error("[%s] IMAP error: %s", self.label, msg)
                self.on_status(self.label, f"error: {msg}")
                if "auth" in msg.lower() or "login" in msg.lower() or "password" in msg.lower():
                    backoff = 300   # don't hammer the server with a bad password
            except Exception as e:
                if self.stop_event.is_set():
                    break
                log.warning("[%s] connection problem: %s", self.label, e)
                self.on_status(self.label, f"reconnecting ({e.__class__.__name__})")
            finally:
                self.conn = None
                if conn is not None:
                    try:
                        conn.logout()
                    except Exception:
                        pass
            self.stop_event.wait(backoff)
            backoff = min(backoff * 2, 300)
