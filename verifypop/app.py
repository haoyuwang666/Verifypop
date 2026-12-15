"""VerifyPop: watches your inbox and pops up verification codes and sign-in links."""
from __future__ import annotations

import logging
import queue
import socket
import sys
import threading
import tkinter as tk
from logging.handlers import RotatingFileHandler

from . import config
from .extractor import Finding
from .popup import PopupManager
from . import autostart
from .sources import ImapSource

log = logging.getLogger("verifypop")


def setup_logging():
    config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(config.LOG_PATH, maxBytes=500_000, backupCount=1, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    if sys.stderr:
        log.addHandler(logging.StreamHandler())
    log.setLevel(logging.INFO)


IPC_PORT = 48731   # local-only socket used to talk to an already running copy


def ask_running_copy_to_show() -> bool:
    """If VerifyPop is already running, tell it to open Settings and return True."""
    try:
        with socket.create_connection(("127.0.0.1", IPC_PORT), timeout=1) as c:
            c.sendall(b"VERIFYPOP show\n")
            return c.recv(16).startswith(b"ok")
    except OSError:
        return False


def single_instance() -> bool:
    if sys.platform != "win32":
        return True
    import ctypes
    ctypes.windll.kernel32.CreateMutexW(None, False, "VerifyPopSingleInstance")
    return ctypes.windll.kernel32.GetLastError() != 183   # ERROR_ALREADY_EXISTS


class App:
    def __init__(self):
        self.cfg = config.load()
        import customtkinter
        customtkinter.ScalingTracker.activate_high_dpi_awareness()   # sharp text on scaled displays
        self.root = tk.Tk()
        self.root.withdraw()
        self.popups = PopupManager(self.root, self.cfg)
        self.events: queue.Queue = queue.Queue()
        self.sources = []
        self.status: dict[str, str] = {}
        self.paused = False
        self.last: Finding | None = None
        self.tray = None
        self.settings_win = None

    # -- thread-safe callbacks from mail sources
    def on_finding(self, f: Finding):
        self.events.put(("finding", f))

    def on_status(self, name, text):
        self.events.put(("status", (name, text)))

    def pump(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "finding":
                    self.last = payload
                    self.popups.show(payload)
                elif kind == "status":
                    self.status[payload[0]] = payload[1]
                    self.update_tray_title()
                elif kind == "call":
                    payload()
        except queue.Empty:
            pass
        self.root.after(250, self.pump)

    def call_in_ui(self, fn):
        self.events.put(("call", fn))

    # -- sources
    def start_sources(self):
        for s in self.sources:
            s.stop()
        self.sources = []
        self.status = {}
        self.cfg.update({k: v for k, v in config.load().items() if k != "accounts"})
        poll = self.cfg.get("poll_seconds", 5)
        for acct in self.cfg.get("accounts", []):
            try:
                if acct.get("auth") == "microsoft":
                    src = ImapSource(acct, None, self.on_finding, self.on_status, poll)
                else:
                    pwd = config.get_password(acct)
                    if not pwd:
                        log.error("No password stored for %s", acct.get("user"))
                        continue
                    src = ImapSource(acct, pwd, self.on_finding, self.on_status, poll)
            except Exception:
                log.exception("Could not start source for %s", acct)
                continue
            if self.paused:
                src.paused.set()
            src.start()
            self.sources.append(src)
        self.update_tray_title()

    # -- tray icon
    def update_tray_title(self):
        if not self.tray:
            return
        if not self.sources:
            title = "VerifyPop: no accounts set up"
        else:
            lines = [f"{n}: {s}" for n, s in self.status.items()] or ["starting..."]
            title = ("VerifyPop (paused)\n" if self.paused else "VerifyPop\n") + "\n".join(lines)
        self.tray.title = title[:127]

    def make_tray(self):
        try:
            import pystray
            import PIL  # noqa: F401
        except ImportError:
            log.warning("pystray/Pillow not installed: running without a tray icon")
            return

        from .icon import make_image
        img = make_image(64)

        def ui(fn):
            return lambda icon, item: self.call_in_ui(fn)

        menu = pystray.Menu(
            pystray.MenuItem("Show last code", ui(self.show_last), default=True),
            pystray.MenuItem("Settings...", ui(self.open_settings)),
            pystray.MenuItem("Test pop-up", ui(self.test_popup)),
            pystray.MenuItem("Pause", ui(lambda: self.set_paused(not self.paused)),
                             checked=lambda item: self.paused),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", ui(self.quit)),
        )
        self.tray = pystray.Icon("VerifyPop", img, "VerifyPop", menu)
        self.tray.run_detached()

    # -- actions
    def show_last(self):
        if self.last:
            self.popups.show(self.last, copy=False, sound=False)
            return
        if not self.sources:
            text = "No email accounts set up yet. Right-click the tray icon and choose Settings..."
        else:
            states = "\n".join(f"{n}: {s}" for n, s in self.status.items()) or "Connecting..."
            text = "No verification codes received yet.\n\n" + states
        self.popups.show_info("VerifyPop", text)

    def test_popup(self, note=None):
        self.popups.show(Finding(
            sender="VerifyPop test", subject=note or "Your verification code is 482913",
            code="482913", link="https://example.com/verify?token=demo", link_label="Verify email",
            is_verification=True), copy=False)   # sound follows the setting

    def set_paused(self, paused: bool):
        self.paused = paused
        for s in self.sources:
            (s.paused.set if paused else s.paused.clear)()
        self.update_tray_title()
        if self.tray:
            self.tray.update_menu()

    def open_settings(self):
        from .setup_window import SettingsWindow
        if self.settings_win and self.settings_win.exists():
            self.settings_win.bring_to_front()
            return
        self.settings_win = SettingsWindow(self)

    def quit(self):
        for s in self.sources:
            s.stop()
        if self.tray:
            self.tray.stop()
        self.root.destroy()

    def listen(self):
        """Accept 'show' requests from a second launch (e.g. the desktop shortcut)."""
        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.bind(("127.0.0.1", IPC_PORT))
            srv.listen(2)
        except OSError as e:
            log.warning("IPC listener unavailable: %s", e)
            return

        def loop():
            while True:
                try:
                    conn, _ = srv.accept()
                    with conn:
                        conn.settimeout(2)
                        if conn.recv(64).startswith(b"VERIFYPOP show"):
                            conn.sendall(b"ok")
                            self.call_in_ui(self.open_settings)
                except OSError:
                    pass
        threading.Thread(target=loop, daemon=True, name="ipc").start()

    def run(self, background: bool = False):
        self.listen()
        try:
            autostart.refresh()   # keep the startup entry pointing at this folder
        except Exception:
            log.exception("autostart refresh failed")
        self.make_tray()
        self.start_sources()
        if not background or not self.cfg.get("accounts"):
            self.open_settings()
        self.root.after(250, self.pump)
        self.root.mainloop()


def main():
    setup_logging()
    if "--test" in sys.argv:
        app = App()
        app.root.after(300, app.test_popup)
        app.root.after(300, app.pump)
        app.root.after(20000, app.root.destroy)
        app.root.mainloop()
        return
    if ask_running_copy_to_show():
        return            # the running copy opens its Settings window
    if not single_instance():
        log.info("VerifyPop is already running")
        return
    App().run(background="--background" in sys.argv)


if __name__ == "__main__":
    main()
