"""The Settings window (tray icon > Settings): accounts, startup and pop-up options."""
from __future__ import annotations

import os
import threading
import webbrowser

import customtkinter as ctk

from . import __version__, autostart, config
from .sources import ImapSource

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

BG = "#0f1219"
SIDEBAR = "#151923"
CARD = "#1b2030"
CARD_HOVER = "#232a3d"
BORDER = "#262d40"
TEXT = "#e9ecf3"
MUTED = "#8b93a7"
ACCENT = "#4c8dff"
ACCENT_HOVER = "#3a78e8"
GREEN = "#3ecf8e"
AMBER = "#f5b545"
RED = "#ff6b6b"

FONT = "Segoe UI"
POPUP_CHOICES = {"15 s": 15, "30 s": 30, "1 min": 60, "90 s": 90, "Until closed": 0}
POLL_CHOICES = {"3 seconds": 3, "5 seconds": 5, "10 seconds": 10, "30 seconds": 30}


def f(size=13, weight="normal"):
    return ctk.CTkFont(family=FONT, size=size, weight=weight)


def status_color(text: str) -> str:
    if text.startswith("connected"):
        return GREEN
    if text.startswith("error"):
        return RED
    return AMBER


class SettingsWindow:
    def __init__(self, app):
        self.app = app
        self.cfg = app.cfg
        self.win = ctk.CTkToplevel(app.root, fg_color=BG)
        self.win.title("VerifyPop Settings")
        self.win.geometry("860x580")
        self.win.minsize(760, 520)
        self.win.after(150, self.bring_to_front)

        self.win.grid_columnconfigure(1, weight=1)
        self.win.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self.pages = {
            "Accounts": self._build_accounts(),
            "General": self._build_general(),
            "About": self._build_about(),
        }
        self.show_page("Accounts")
        self._tick()

    # ------------------------------------------------------------ window helpers
    def exists(self) -> bool:
        try:
            return bool(self.win.winfo_exists())
        except Exception:
            return False

    def bring_to_front(self):
        self.win.deiconify()
        self.win.lift()
        self.win.attributes("-topmost", True)
        self.win.after(300, lambda: self.win.attributes("-topmost", False))
        self.win.focus_force()

    def _tick(self):
        """Refresh live account status every 2 s while the window is open."""
        if not self.exists():
            return
        for name, (dot, lbl) in self.status_widgets.items():
            st = self.app.status.get(name, "starting...")
            dot.configure(text_color=status_color(st))
            lbl.configure(text=st if len(st) < 60 else st[:57] + "...")
        self._update_sidebar_status()
        self.win.after(2000, self._tick)

    # ------------------------------------------------------------ sidebar
    def _build_sidebar(self):
        side = ctk.CTkFrame(self.win, width=210, corner_radius=0, fg_color=SIDEBAR)
        side.grid(row=0, column=0, sticky="nsw")
        side.grid_propagate(False)
        side.grid_rowconfigure(5, weight=1)
        side.grid_columnconfigure(0, weight=1)

        brand = ctk.CTkFrame(side, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=20, pady=(26, 28))
        ctk.CTkLabel(brand, text="✉", font=f(26), text_color=ACCENT, width=34).pack(side="left")
        txt = ctk.CTkFrame(brand, fg_color="transparent")
        txt.pack(side="left", padx=(6, 0))
        ctk.CTkLabel(txt, text="VerifyPop", font=f(18, "bold"), text_color=TEXT,
                     anchor="w").pack(anchor="w")
        ctk.CTkLabel(txt, text="codes, instantly", font=f(11), text_color=MUTED,
                     anchor="w").pack(anchor="w")

        self.nav = {}
        for i, (name, icon) in enumerate([("Accounts", "＠"), ("General", "⚙"), ("About", "ⓘ")]):
            b = ctk.CTkButton(side, text=f"  {icon}   {name}", anchor="w", height=40, corner_radius=10,
                              font=f(14), fg_color="transparent", hover_color=CARD,
                              text_color=MUTED, command=lambda n=name: self.show_page(n))
            b.grid(row=1 + i, column=0, sticky="ew", padx=12, pady=2)
            self.nav[name] = b

        foot = ctk.CTkFrame(side, fg_color="transparent")
        foot.grid(row=6, column=0, sticky="ew", padx=20, pady=20)
        row = ctk.CTkFrame(foot, fg_color="transparent")
        row.pack(fill="x")
        self.side_dot = ctk.CTkLabel(row, text="●", font=f(12), text_color=GREEN, width=14)
        self.side_dot.pack(side="left")
        self.side_status = ctk.CTkLabel(row, text="", font=f(12), text_color=MUTED, anchor="w")
        self.side_status.pack(side="left", padx=(6, 0))
        self.pause_switch = ctk.CTkSwitch(foot, text="Pause pop-ups", font=f(12), text_color=MUTED,
                                          progress_color=AMBER, command=self._toggle_pause)
        self.pause_switch.pack(anchor="w", pady=(12, 0))
        if self.app.paused:
            self.pause_switch.select()

    def _toggle_pause(self):
        self.app.set_paused(bool(self.pause_switch.get()))
        self._update_sidebar_status()

    def _update_sidebar_status(self):
        n = len(self.cfg.get("accounts", []))
        if bool(self.pause_switch.get()) != self.app.paused:   # paused from the tray menu
            (self.pause_switch.select if self.app.paused else self.pause_switch.deselect)()
        if self.app.paused:
            self.side_dot.configure(text_color=AMBER)
            self.side_status.configure(text="Paused")
        elif n == 0:
            self.side_dot.configure(text_color=RED)
            self.side_status.configure(text="No accounts yet")
        else:
            ok = sum(1 for s in self.app.status.values() if s.startswith("connected"))
            self.side_dot.configure(text_color=GREEN if ok == n else AMBER)
            self.side_status.configure(text=f"Watching {ok} of {n} account{'s' if n != 1 else ''}")

    def show_page(self, name):
        for n, page in self.pages.items():
            page.grid_remove()
            self.nav[n].configure(fg_color="transparent", text_color=MUTED)
        self.pages[name].grid()
        self.nav[name].configure(fg_color=CARD, text_color=TEXT)

    # ------------------------------------------------------------ shared building blocks
    def _page(self, title, subtitle):
        page = ctk.CTkScrollableFrame(self.win, fg_color=BG, corner_radius=0,
                                      scrollbar_button_color=BG, scrollbar_button_hover_color=BORDER)
        page.grid(row=0, column=1, sticky="nsew")
        page.grid_columnconfigure(0, weight=1)
        head = ctk.CTkFrame(page, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=32, pady=(28, 18))
        head.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(head, text=title, font=f(24, "bold"), text_color=TEXT,
                     anchor="w").grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(head, text=subtitle, font=f(13), text_color=MUTED,
                     anchor="w").grid(row=1, column=0, sticky="w", pady=(2, 0))
        page.head = head
        page.next_row = 1
        return page

    def _card(self, page, title=None):
        card = ctk.CTkFrame(page, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)
        card.grid(row=page.next_row, column=0, sticky="ew", padx=32, pady=(0, 16))
        card.grid_columnconfigure(0, weight=1)
        page.next_row += 1
        card.next_row = 0
        if title:
            ctk.CTkLabel(card, text=title.upper(), font=f(11, "bold"), text_color=MUTED,
                         anchor="w").grid(row=0, column=0, columnspan=2, sticky="w", padx=20, pady=(16, 4))
            card.next_row = 1
        return card

    def _setting_row(self, card, title, subtitle, widget_factory, last=False):
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.grid(row=card.next_row, column=0, columnspan=2, sticky="ew", padx=20,
                 pady=(10, 16 if last else 4))
        row.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(row, text=title, font=f(14), text_color=TEXT, anchor="w").grid(
            row=0, column=0, sticky="w")
        if subtitle:
            ctk.CTkLabel(row, text=subtitle, font=f(12), text_color=MUTED, anchor="w",
                         justify="left", wraplength=380).grid(row=1, column=0, sticky="w")
        w = widget_factory(row)
        w.grid(row=0, column=1, rowspan=2, sticky="e", padx=(16, 0))
        card.next_row += 1
        return w

    def _save(self, key, value, restart=False):
        self.cfg[key] = value
        config.save(self.cfg)
        if restart:
            self.app.start_sources()

    # ------------------------------------------------------------ Accounts page
    def _build_accounts(self):
        page = self._page("Email accounts", "VerifyPop watches these inboxes for codes and sign-in links.")
        ctk.CTkButton(page.head, text="＋  Add account", font=f(13, "bold"), height=36, corner_radius=10,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER, command=self._show_add).grid(
            row=0, column=1, rowspan=2, sticky="e")

        self.list_frame = ctk.CTkFrame(page, fg_color="transparent")
        self.list_frame.grid(row=page.next_row, column=0, sticky="ew", padx=32)
        self.list_frame.grid_columnconfigure(0, weight=1)
        page.next_row += 1

        self.add_card = self._build_add_form(page)
        self._render_accounts()
        if self.cfg.get("accounts"):
            self.add_card.grid_remove()
        return page

    def _render_accounts(self):
        for w in self.list_frame.winfo_children():
            w.destroy()
        self.status_widgets = {}
        accounts = self.cfg.get("accounts", [])
        if not accounts:
            empty = ctk.CTkFrame(self.list_frame, fg_color=CARD, corner_radius=14,
                                 border_width=1, border_color=BORDER)
            empty.grid(row=0, column=0, sticky="ew", pady=(0, 16))
            ctk.CTkLabel(empty, text="No accounts yet", font=f(15, "bold"), text_color=TEXT).pack(pady=(22, 2))
            ctk.CTkLabel(empty, text="Add an email account below to start catching codes.",
                         font=f(12), text_color=MUTED).pack(pady=(0, 22))
            return
        for i, acct in enumerate(accounts):
            name = acct.get("name") or acct.get("user") or "?"
            is_outlook = acct.get("auth") == "microsoft"
            card = ctk.CTkFrame(self.list_frame, fg_color=CARD, corner_radius=14,
                                border_width=1, border_color=BORDER)
            card.grid(row=i, column=0, sticky="ew", pady=(0, 10))
            card.grid_columnconfigure(1, weight=1)

            avatar = ctk.CTkLabel(card, text=("O" if is_outlook else name[:1].upper()), width=42, height=42,
                                  corner_radius=21, fg_color="#0a5fd8" if is_outlook else "#2c3550",
                                  text_color="white", font=f(17, "bold"))
            avatar.grid(row=0, column=0, rowspan=2, padx=(16, 14), pady=14)
            ctk.CTkLabel(card, text=name, font=f(14, "bold"), text_color=TEXT, anchor="w").grid(
                row=0, column=1, sticky="sw", pady=(14, 0))
            sub = ctk.CTkFrame(card, fg_color="transparent")
            sub.grid(row=1, column=1, sticky="nw", pady=(0, 14))
            kind = "Microsoft account" if is_outlook else ("Gmail" if acct.get("host") == "imap.gmail.com"
                                                            else acct.get("host", ""))
            ctk.CTkLabel(sub, text=kind + "   ·", font=f(12), text_color=MUTED).pack(side="left")
            dot = ctk.CTkLabel(sub, text="●", font=f(11), text_color=AMBER, width=14)
            dot.pack(side="left", padx=(6, 2))
            lbl = ctk.CTkLabel(sub, text="starting...", font=f(12), text_color=MUTED)
            lbl.pack(side="left")
            self.status_widgets[name] = (dot, lbl)

            ctk.CTkButton(card, text="Remove", width=84, height=32, corner_radius=8, font=f(12),
                          fg_color="transparent", border_width=1, border_color=BORDER,
                          hover_color="#3a2228", text_color=MUTED,
                          command=lambda a=acct: self._remove(a)).grid(row=0, column=2, rowspan=2, padx=16)

    def _remove(self, acct):
        if acct.get("auth") == "microsoft":
            try:
                from . import msauth
                msauth.sign_out(acct["user"])
            except Exception:
                pass
        self.cfg["accounts"] = [a for a in self.cfg["accounts"] if a is not acct]
        config.save(self.cfg)
        self.app.start_sources()
        self._render_accounts()
        if not self.cfg["accounts"]:
            self._show_add()

    # -- add form
    def _build_add_form(self, page):
        card = self._card(page, "Add an account")
        card.grid_columnconfigure(1, weight=1)
        body = ctk.CTkFrame(card, fg_color="transparent")
        body.grid(row=1, column=0, columnspan=2, sticky="ew", padx=20, pady=(4, 18))
        body.grid_columnconfigure(1, weight=1)

        def label(r, text):
            l = ctk.CTkLabel(body, text=text, font=f(13), text_color=MUTED, anchor="w", width=120)
            l.grid(row=r, column=0, sticky="w", pady=6)
            return l

        label(0, "Provider")
        self.provider = ctk.StringVar(value=list(config.PRESETS)[0])
        ctk.CTkOptionMenu(body, values=list(config.PRESETS), variable=self.provider, height=36,
                          corner_radius=8, font=f(13), dropdown_font=f(13), fg_color="#262d40",
                          button_color="#2f3750", button_hover_color="#3a4360",
                          command=lambda _v: self._refresh_form()).grid(row=0, column=1, sticky="ew", pady=6)

        self.help = ctk.CTkLabel(body, text="", font=f(12), text_color=MUTED, anchor="w",
                                 justify="left", wraplength=400)
        self.help.grid(row=1, column=1, columnspan=2, sticky="w", pady=(0, 2))
        self.help_link = ctk.CTkButton(body, text="", font=f(12, "bold"), fg_color="transparent",
                                       hover_color=CARD_HOVER, text_color=ACCENT, height=24, anchor="w",
                                       command=self._open_help)
        self.help_link.grid(row=2, column=1, sticky="w")

        self.email = ctk.StringVar()
        self.password = ctk.StringVar()
        self.host = ctk.StringVar()
        self.fields = []

        def entry(r, text, var, show="", placeholder=""):
            l = label(r, text)
            e = ctk.CTkEntry(body, textvariable=var, show=show, height=36, corner_radius=8,
                             font=f(13), fg_color="#141822", border_color=BORDER,
                             placeholder_text=placeholder)
            e.grid(row=r, column=1, sticky="ew", pady=6)
            self.fields.append((l, e))
            return e

        entry(3, "Email address", self.email, placeholder="you@example.com")
        self.pw_entry = entry(4, "App password", self.password, show="•")
        self.show_pw = ctk.CTkCheckBox(body, text="Show", font=f(12), text_color=MUTED, width=60,
                                       checkbox_width=18, checkbox_height=18,
                                       command=lambda: self.pw_entry.configure(
                                           show="" if self.show_pw.get() else "•"))
        self.show_pw.grid(row=4, column=2, padx=(10, 0))
        entry(5, "IMAP server", self.host)
        self.client_id = ctk.StringVar(value=self.cfg.get("ms_client_id", ""))
        entry(6, "Client ID", self.client_id, placeholder="Application (client) ID from MICROSOFT_SETUP.md")

        bar = ctk.CTkFrame(body, fg_color="transparent")
        bar.grid(row=7, column=0, columnspan=3, sticky="ew", pady=(14, 0))
        self.add_status = ctk.CTkLabel(bar, text="", font=f(12), text_color=MUTED, anchor="w")
        self.add_status.pack(side="left")
        self.add_btn = ctk.CTkButton(bar, text="Test & add", font=f(13, "bold"), height=36, width=130,
                                     corner_radius=10, fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                     command=self._add)
        self.add_btn.pack(side="right")
        self.cancel_btn = ctk.CTkButton(bar, text="Cancel", font=f(13), height=36, width=90,
                                        corner_radius=10, fg_color="transparent", border_width=1,
                                        border_color=BORDER, hover_color=CARD_HOVER, text_color=MUTED,
                                        command=lambda: self.add_card.grid_remove())
        self.cancel_btn.pack(side="right", padx=8)
        self._refresh_form()
        return card

    def _show_add(self):
        self.add_card.grid()
        self.add_status.configure(text="")

    def _preset(self):
        return config.PRESETS[self.provider.get()]

    def _open_help(self):
        if self._preset().get("url"):
            webbrowser.open(self._preset()["url"])

    def _refresh_form(self):
        p = self._preset()
        self.help.configure(text=p["help"])
        if p.get("url"):
            self.help_link.configure(text="Open setup page  ↗")
            self.help_link.grid()
        else:
            self.help_link.grid_remove()
        is_ms = p.get("type") == "microsoft"
        from . import msauth
        need_client_id = is_ms and not msauth.is_configured()
        for i, (l, e) in enumerate(self.fields):
            if i < 3:
                hide = is_ms or (i == 2 and p.get("host"))   # server is fixed for known providers
            else:
                hide = not need_client_id                    # one-time developer setup only
            (l.grid_remove if hide else l.grid)()
            (e.grid_remove if hide else e.grid)()
        (self.show_pw.grid_remove if is_ms else self.show_pw.grid)()
        if need_client_id:
            self.help.configure(text="Microsoft sign-in needs a one-time app registration. Follow "
                                     "MICROSOFT_SETUP.md in the VerifyPop folder and paste the Client ID below.")
        self.host.set(p.get("host", ""))
        self.add_btn.configure(text="Sign in with Microsoft" if is_ms else "Test & add",
                               width=190 if is_ms else 130)

    def _set_add_status(self, text, color=MUTED):
        self.add_status.configure(text=text, text_color=color)

    def _add(self):
        p = self._preset()
        if p.get("type") == "microsoft":
            self._add_microsoft()
            return

        user = self.email.get().strip()
        acct = {"type": "imap", "name": user, "user": user, "host": self.host.get().strip(),
                "port": 993, "folders": ["INBOX"]}
        pwd = self.password.get().replace(" ", "")   # Google shows app passwords with spaces
        if not (user and acct["host"] and pwd):
            self._set_add_status("Fill in the email, app password and server.", RED)
            return
        self._set_add_status("Testing login...")
        self.add_btn.configure(state="disabled")

        def work():
            try:
                ImapSource(acct, pwd, None, None).test_login()
                err = None
            except Exception as e:
                err = str(e) or e.__class__.__name__
            self.win.after(0, lambda: self._after_test(acct, pwd, err))
        threading.Thread(target=work, daemon=True).start()

    def _add_microsoft(self):
        from . import msauth
        if not msauth.is_configured():
            cid = self.client_id.get().strip()
            if not cid:
                self._set_add_status("Paste the Client ID first.", RED)
                return
            self.cfg["ms_client_id"] = cid
            config.save(self.cfg)
            msauth._app = None
        self._set_add_status("Finish signing in in your browser...")
        self.add_btn.configure(state="disabled")

        def work():
            acct, err = None, None
            try:
                user = msauth.sign_in()
                acct = {"type": "imap", "auth": "microsoft", "name": user, "user": user,
                        "host": msauth.IMAP_HOST, "port": 993, "folders": ["INBOX"]}
                ImapSource(acct, None, None, None).test_login()
            except Exception as e:
                err = str(e) or e.__class__.__name__
                if "AUTHENTICATE failed" in err:
                    err = ("Signed in, but the mailbox refused IMAP access. Your school or work may have "
                           "IMAP turned off; ask IT to enable it.")
            self.win.after(0, lambda: self._after_ms(acct, err))
        threading.Thread(target=work, daemon=True).start()

    def _after_ms(self, acct, err):
        if not self.exists():
            return
        self.add_btn.configure(state="normal")
        if err:
            self._set_add_status(f"Sign-in failed: {err[:110]}", RED)
            return
        self.cfg["accounts"] = [a for a in self.cfg["accounts"] if a.get("user") != acct["user"]]
        self.cfg["accounts"].append(acct)
        self._added()
        self._refresh_form()

    def _after_test(self, acct, pwd, err):
        if not self.exists():
            return
        self.add_btn.configure(state="normal")
        if err:
            self._set_add_status(f"Login failed: {err[:90]}", RED)
            return
        config.set_password(acct, pwd)
        self.cfg["accounts"] = [a for a in self.cfg["accounts"] if a.get("user") != acct["user"]]
        self.cfg["accounts"].append(acct)
        self.password.set("")
        self.email.set("")
        self._added()

    def _added(self):
        config.save(self.cfg)
        self.app.start_sources()
        self._render_accounts()
        self.add_card.grid_remove()

    # ------------------------------------------------------------ General page
    def _build_general(self):
        page = self._page("General", "Startup, pop-up behaviour and how often mail is checked.")

        card = self._card(page, "Startup")

        def startup_switch(parent):
            sw = ctk.CTkSwitch(parent, text="", width=46, progress_color=ACCENT,
                               command=lambda: self._set_autostart(sw))
            if autostart.is_enabled():
                sw.select()
            return sw
        self._setting_row(card, "Start with Windows",
                          "Run VerifyPop in the tray automatically when you sign in.",
                          startup_switch, last=True)

        card = self._card(page, "When a code arrives")
        self._bool_row(card, "Copy the code automatically", "The code is on your clipboard before you even look.",
                       "auto_copy_code")
        self._bool_row(card, "Play a sound", "Plays the Windows notification sound with each pop-up.", "play_sound")

        def popup_choice(parent):
            cur = int(self.cfg.get("popup_seconds", 90))
            label = next((k for k, v in POPUP_CHOICES.items() if v == cur), "90 s")
            seg = ctk.CTkSegmentedButton(parent, values=list(POPUP_CHOICES), font=f(12), height=32,
                                         selected_color=ACCENT, selected_hover_color=ACCENT_HOVER,
                                         unselected_color="#262d40",
                                         command=lambda v: self._save("popup_seconds", POPUP_CHOICES[v]))
            seg.set(label)
            return seg
        self._setting_row(card, "Keep the pop-up open for", "Hovering over a pop-up always keeps it open.",
                          popup_choice, last=True)

        card = self._card(page, "Checking mail")

        def poll_choice(parent):
            cur = int(self.cfg.get("poll_seconds", 5))
            label = next((k for k, v in POLL_CHOICES.items() if v == cur), "5 seconds")
            om = ctk.CTkOptionMenu(parent, values=list(POLL_CHOICES), width=140, height=32, corner_radius=8,
                                   font=f(13), fg_color="#262d40", button_color="#2f3750",
                                   button_hover_color="#3a4360",
                                   command=lambda v: self._save("poll_seconds", POLL_CHOICES[v], restart=True))
            om.set(label)
            return om
        self._setting_row(card, "Backup check interval",
                          "Gmail and Outlook push new mail instantly, so this is only used if a server "
                          "doesn't support push. Each check is a tiny request.",
                          poll_choice, last=True)

        card = self._card(page, "Try it")

        def test_btn(parent):
            return ctk.CTkButton(parent, text="Show test pop-up", font=f(13, "bold"), height=34,
                                 corner_radius=10, fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                 command=self.app.test_popup)
        self._setting_row(card, "Preview", "See what a pop-up looks like. Nothing is copied.", test_btn, last=True)
        return page

    def _bool_row(self, card, title, subtitle, key):
        def factory(parent):
            sw = ctk.CTkSwitch(parent, text="", width=46, progress_color=ACCENT,
                               command=lambda: self._save(key, bool(sw.get())))
            if self.cfg.get(key, True):
                sw.select()
            return sw
        return self._setting_row(card, title, subtitle, factory)

    def _set_autostart(self, sw):
        try:
            autostart.set_enabled(bool(sw.get()))
        except Exception as e:
            (sw.deselect if sw.get() else sw.select)()
            from tkinter import messagebox
            messagebox.showerror("VerifyPop", f"Could not change the startup setting:\n{e}", parent=self.win)

    # ------------------------------------------------------------ About page
    def _build_about(self):
        page = self._page("About", f"VerifyPop {__version__}")
        card = self._card(page)
        ctk.CTkLabel(card, text=(
            "VerifyPop reads new emails in your inbox, finds verification codes and sign-in links, "
            "and shows them in a pop-up so you never have to dig through your mail.\n\n"
            "Everything runs on this PC. Emails are only read, never marked as read, moved or deleted. "
            "App passwords are stored in Windows Credential Manager."),
            font=f(13), text_color=TEXT, justify="left", anchor="w", wraplength=540).grid(
            row=0, column=0, sticky="w", padx=20, pady=20)

        card = self._card(page, "Files")

        def btn(text, cmd):
            return lambda parent: ctk.CTkButton(parent, text=text, font=f(13), height=34, width=130,
                                                corner_radius=10, fg_color="#262d40", hover_color="#323a52",
                                                command=cmd)
        def make_shortcuts():
            from tkinter import messagebox
            try:
                from .shortcuts import create
                create()
                messagebox.showinfo("VerifyPop", "Shortcuts added to your Desktop and Start Menu.", parent=self.win)
            except Exception as e:
                messagebox.showerror("VerifyPop", f"Could not create shortcuts:\n{e}", parent=self.win)
        self._setting_row(card, "Desktop shortcut", "Add VerifyPop to your Desktop and Start Menu again.",
                          btn("Create", make_shortcuts))
        self._setting_row(card, "Settings folder", str(config.CONFIG_DIR),
                          btn("Open folder", lambda: os.startfile(config.CONFIG_DIR)))
        self._setting_row(card, "Activity log", "Shows every email that was caught or skipped.",
                          btn("Open log", lambda: os.startfile(config.LOG_PATH)), last=True)

        card = self._card(page)
        self._setting_row(card, "Quit VerifyPop", "Stops watching your mail until you start it again.",
                          lambda parent: ctk.CTkButton(parent, text="Quit", font=f(13), height=34, width=130,
                                                       corner_radius=10, fg_color="#3a2228",
                                                       hover_color="#4d2a31", text_color=RED,
                                                       command=self.app.quit), last=True)
        return page
