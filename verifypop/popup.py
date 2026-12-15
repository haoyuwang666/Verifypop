"""The pop-up card shown in the bottom-right corner when a code or link arrives."""
from __future__ import annotations

import sys
import tkinter as tk
import webbrowser

import customtkinter as ctk

from .extractor import Finding

BG = "#1f2430"
FG = "#e8eaf0"
MUTED = "#9aa3b5"
ACCENT = "#4c8dff"
OK = "#3ecf8e"
WIDTH = 380


def work_area(root: tk.Tk) -> tuple[int, int, int, int]:
    """(left, top, right, bottom) of the desktop, excluding the taskbar."""
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes
            rect = wintypes.RECT()
            ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0)  # SPI_GETWORKAREA
            return rect.left, rect.top, rect.right, rect.bottom
        except Exception:
            pass
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight() - 48


def play_notification_sound():
    """Play the standard Windows notification sound (Settings > Sound > Notification)."""
    if sys.platform != "win32":
        return
    import winsound
    try:
        winsound.PlaySound("Notification.Default",
                           winsound.SND_ALIAS | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except Exception:
        try:
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except Exception:
            pass


def _flat_button(parent, text, command, primary=False):
    return ctk.CTkButton(
        parent, text=text, command=command, height=32, corner_radius=8, cursor="hand2",
        width=0, border_spacing=10, font=ctk.CTkFont(family="Segoe UI", size=13,
                                                     weight="bold" if primary else "normal"),
        fg_color=ACCENT if primary else "#2e3546", hover_color="#3a78e8" if primary else "#3a4357",
        text_color="white", bg_color=BG,
    )


def _round_corners(win):
    """Windows 11 rounded corners + shadow (ignored on older Windows)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        pref = ctypes.c_int(2)  # DWMWCP_ROUND
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref))
    except Exception:
        pass


def _fade_in(win, step=0):
    try:
        win.attributes("-alpha", min(1.0, 0.2 + step * 0.16))
        if step < 5:
            win.after(16, lambda: _fade_in(win, step + 1))
    except tk.TclError:
        pass


class PopupManager:
    def __init__(self, root: tk.Tk, settings: dict):
        self.root = root
        self.settings = settings
        self.cards: list[tk.Toplevel] = []
        self.scale = max(1.0, root.winfo_fpixels("1i") / 96.0)   # follow Windows display scaling
        self.width = int(WIDTH * self.scale)

    def copy(self, text: str):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()   # keep it on the clipboard after the card closes

    def _card(self, title: str):
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=BG, highlightthickness=1, highlightbackground="#39415a")
        win.attributes("-alpha", 0.0)
        tk.Frame(win, bg=ACCENT, height=max(3, int(3 * self.scale))).pack(fill="x")

        pad = tk.Frame(win, bg=BG, padx=int(16 * self.scale), pady=int(12 * self.scale))
        pad.pack(fill="both", expand=True)

        head = tk.Frame(pad, bg=BG)
        head.pack(fill="x")
        tk.Label(head, text=title[:40], bg=BG, fg=FG, font=("Segoe UI", 11, "bold"),
                 anchor="w").pack(side="left")
        close = tk.Label(head, text="✕", bg=BG, fg=MUTED, font=("Segoe UI", 11), cursor="hand2")
        close.pack(side="right")
        close.bind("<Button-1>", lambda e: self.close(win))
        return win, pad

    def _place(self, win, secs):
        win.update_idletasks()
        self.cards.append(win)
        self.restack()
        _round_corners(win)
        _fade_in(win)
        if secs > 0:
            self._countdown(win, secs * 1000)

    def _countdown(self, win, remaining_ms, step=250):
        """Close after the configured time; the clock stops while the mouse is over the card."""
        try:
            if not win.winfo_exists():
                return
            px, py = win.winfo_pointerxy()
            x, y = win.winfo_rootx(), win.winfo_rooty()
            hovered = x <= px < x + win.winfo_width() and y <= py < y + win.winfo_height()
        except tk.TclError:
            return
        if hovered:
            remaining_ms = max(remaining_ms, 5000)   # give 5 s after the mouse leaves
        else:
            remaining_ms -= step
        if remaining_ms <= 0:
            self.close(win)
        else:
            win.after(step, lambda: self._countdown(win, remaining_ms, step))

    def show_info(self, title: str, text: str):
        """A plain message card (no code, no sound, nothing copied)."""
        win, pad = self._card(title)
        tk.Label(pad, text=text, bg=BG, fg=MUTED, font=("Segoe UI", 10), anchor="w",
                 justify="left", wraplength=self.width - int(36 * self.scale)).pack(fill="x", pady=(6, 2))
        self._place(win, 10)

    def show(self, f: Finding, copy: bool | None = None, sound: bool | None = None):
        """copy/sound default to the user's settings; pass False to skip (re-showing, previews)."""
        auto_copy = self.settings.get("auto_copy_code", True) if copy is None else copy
        if f.code and auto_copy:
            self.copy(f.code)
        if self.settings.get("play_sound", True) if sound is None else sound:
            play_notification_sound()

        win, pad = self._card(f.sender or f.extra.get("account", "New email"))

        subject = f.subject if len(f.subject) <= 60 else f.subject[:57] + "..."
        tk.Label(pad, text=subject, bg=BG, fg=MUTED, font=("Segoe UI", 9), anchor="w",
                 justify="left", wraplength=self.width - int(36 * self.scale)).pack(fill="x", pady=(2, 8))

        status = tk.Label(pad, text="", bg=BG, fg=OK, font=("Segoe UI", 9), anchor="w")

        if f.code:
            code_lbl = ctk.CTkLabel(pad, text=f.code, fg_color="#151922", bg_color=BG, corner_radius=10,
                                    text_color="white", cursor="hand2", height=56,
                                    font=ctk.CTkFont(family="Consolas", size=30, weight="bold"))
            code_lbl.pack(fill="x")

            def do_copy(_e=None):
                self.copy(f.code)
                status.config(text="Code copied to clipboard ✓")
            code_lbl.bind("<Button-1>", do_copy)
            if auto_copy:
                status.config(text="Code copied to clipboard ✓")

        btns = tk.Frame(pad, bg=BG)
        btns.pack(fill="x", pady=(10, 0))
        if f.code:
            _flat_button(btns, "Copy code", do_copy, primary=not f.link).pack(side="left", padx=(0, 8))
        if f.link:
            def open_link():
                webbrowser.open(f.link)
                self.close(win)

            def copy_link():
                self.copy(f.link)
                status.config(text="Link copied to clipboard ✓")
            label = (f.link_label or "Open link").strip()
            label = label if 0 < len(label) <= 24 else "Open link"
            _flat_button(btns, label, open_link, primary=True).pack(side="left", padx=(0, 8))
            _flat_button(btns, "Copy link", copy_link).pack(side="left")
        status.pack(fill="x", pady=(8, 0))

        self._place(win, int(self.settings.get("popup_seconds", 90)))

    def close(self, win):
        if win in self.cards:
            self.cards.remove(win)
        try:
            win.destroy()
        except tk.TclError:
            pass
        self.restack()

    def restack(self):
        left, top, right, bottom = work_area(self.root)
        gap = int(12 * self.scale)
        y = bottom - gap
        for win in reversed(self.cards):   # newest at the bottom
            h = win.winfo_reqheight()
            y -= h
            win.geometry(f"{self.width}x{h}+{right - self.width - gap}+{max(top, y)}")
            y -= gap
