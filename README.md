# VerifyPop

![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?logo=windows) ![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white) ![License: MIT](https://img.shields.io/badge/License-MIT-green)

**A Windows tray app that watches your inbox and pops up login verification codes and sign-in links the moment they arrive, with the code already copied.**

VerifyPop runs quietly in the Windows system tray and watches your Gmail or Outlook inbox. When a
verification or sign-in email arrives, it shows a pop-up with the code copied to your clipboard and a
button for any sign-in link. It works with English and Chinese emails, and skips login alerts and
promotions. It never changes, moves, deletes or marks your mail as read.

<p align="center"><img src="docs/demo.gif" alt="VerifyPop demo: a code email arrives, the pop-up shows the code already copied, and it is pasted into the sign-in page" width="720"></p>

## Features

- **Instant pop-ups.** The mail server pushes new mail to VerifyPop (IMAP IDLE), and VerifyPop also
  double-checks every 2 seconds, so codes show up within a couple of seconds.
- **Code already on your clipboard.** Just paste it. Click the code or *Copy code* to copy it again.
- **One-click sign-in links.** "Verify email", "Sign in" and magic-link buttons open in your browser.
- **Only real verification emails.** Login alerts ("New sign-in", "成功登录"), promo codes, order
  numbers, addresses, dates and phone numbers are ignored.
- **English and Chinese** (验证码, 校验码, 动态码, 登录, 激活 ...).
- **Modern settings window** with accounts, *Start with Windows*, auto-copy, sound and pop-up duration.
- **Private.** Everything runs on your PC. Passwords go to Windows Credential Manager; Microsoft
  sign-in tokens are encrypted with Windows DPAPI.

![Settings](docs/settings-accounts.png)

## Requirements

- Windows 10 or 11
- Python 3.10 or newer with tkinter (the python.org installer or Anaconda both work)

## Install

1. Download this repository and put the folder somewhere permanent (the shortcuts point to it),
   for example `D:\Apps\VerifyPop`. Either use the green **Code** button > *Download ZIP*, or run:

   ```
   git clone https://github.com/haoyuwang666/Verifypop.git VerifyPop
   ```
2. Double-click **`install.bat`**. It runs once and:
   - installs the Python packages from `requirements.txt`,
   - adds a **VerifyPop** shortcut to your Desktop and Start Menu,
   - starts VerifyPop and opens the Settings window.

   If `python` is not found, open an *Anaconda Prompt* (or a terminal where Python works), `cd` into
   the folder and run `install.bat` from there.
3. In **Settings > Accounts**, click **Add account** (see below).
4. Optional: in **Settings > General**, turn on **Start with Windows** so VerifyPop starts by itself
   after every reboot.

## Adding an account

### Gmail

Gmail needs an **App Password** (a 16-letter password just for VerifyPop), not your normal password:

1. Turn on 2-Step Verification for your Google account.
2. Go to <https://myaccount.google.com/apppasswords>, create an app password named "VerifyPop" and copy it.
3. In VerifyPop: **Add account** > **Gmail**, enter your address and the app password, click **Test & add**.

### Outlook / Microsoft account

Works with Outlook.com, Hotmail, Live and Microsoft 365 school or work accounts:

1. **Add account** > **Outlook / Microsoft account** > **Sign in with Microsoft**.
2. Pick your account in the browser and allow access.

> **Note for people building from source:** Microsoft sign-in needs a one-time, free app
> registration by whoever distributes VerifyPop. Follow [MICROSOFT_SETUP.md](MICROSOFT_SETUP.md) and
> put the Application (client) ID in `verifypop/msauth.py`. School and work accounts may also need
> their IT department to allow the app.

## Using it

- **Tray icon** (blue envelope; click `^` next to the clock if you don't see it):
  - **Left-click**: show the last code again
  - **Right-click**: Settings, Test pop-up, Pause, Quit
- **Desktop shortcut**: starts VerifyPop, or opens Settings if it's already running.
- **Pop-ups** close after the time set in Settings (or stay until closed). Hovering keeps them open.

## Settings

| Setting | What it does |
|---|---|
| Start with Windows | Starts VerifyPop quietly in the tray when you sign in to Windows |
| Copy the code automatically | Puts the code on your clipboard as soon as it arrives |
| Play a sound | Plays the Windows notification sound with each pop-up |
| Keep the pop-up open for | 15 s, 30 s, 1 min, 90 s, or until closed |
| Backup check interval | Only used if a mail server doesn't support push |

Settings are stored in `%APPDATA%\VerifyPop\config.json`.

## Troubleshooting

- **No pop-up for an email:** open **Settings > About > Open log**. Every new email is listed as
  caught (with how many seconds it took) or skipped.
- **Gmail login failed:** make sure you used an App Password, not your normal password.
- **Microsoft sign-in problems:** see the notes at the end of [MICROSOFT_SETUP.md](MICROSOFT_SETUP.md).
- **Want to see what a pop-up looks like:** right-click the tray icon > **Test pop-up**.

## Uninstall

1. Run **`uninstall.bat`**. It turns off *Start with Windows* and removes the shortcuts.
2. Quit VerifyPop from the tray icon.
3. Delete the VerifyPop folder and `%APPDATA%\VerifyPop`. Saved app passwords are under "VerifyPop"
   in Windows Credential Manager.

## Development

```
pip install -r requirements.txt pytest
python run.pyw            # run from source
python -m pytest tests    # code/link detection tests
```

| File | Purpose |
|---|---|
| `verifypop/app.py` | Tray icon, main loop, single-instance handling |
| `verifypop/sources.py` | IMAP connection with IDLE push and quick checks |
| `verifypop/extractor.py` | Decides whether an email is a verification email and finds the code or link |
| `verifypop/popup.py` | The pop-up card |
| `verifypop/setup_window.py` | The Settings window |
| `verifypop/msauth.py` | Sign in with Microsoft (MSAL) |
| `verifypop/autostart.py`, `shortcuts.py` | Start with Windows, Desktop/Start Menu shortcuts |

## License

MIT. See [LICENSE](LICENSE).
