# Elgrande TopBar

🇬🇧 English · 🇩🇪 [Deutsch](README.de.md)

A modern, minimalist top bar for Windows 11, built with Python and PySide6. It sits at the top edge of your screen and shows the time, the current music, your volume and more. One click expands it into a control-center dashboard.

> The app interface is in German.

## Features

- **Music**: cover art, title and artist of whatever is playing (Spotify, YouTube, …), with previous / play-pause / next and a seekable timeline
- **Volume**: slider for the Windows system volume, with mute toggle and mouse-wheel support
- **Dashboard**: live CPU, RAM, disk and network stats, plus quick actions (empty recycle bin, Task Manager, audio output, top process)
- **Apps**: installed apps are detected automatically. Pin them to the bar, or add your own programs and websites
- **Tools**: focus timer, lock screen, screenshot, ping test, monitor off
- **Notes**: quick notes, saved automatically
- **Themes**: 8 presets (including Glass and Invisible), custom colors, transparency, corner radius, blur
- **Customizable bar**: turn 13 modules on or off and place the bar left, center or right
- **Local account**: sign in on launch, with profile picture and display name. The password is stored only as a PBKDF2 hash
- **Autostart** with Windows (optional)

## Download

Grab the ready-to-run `.exe` from [Releases](../../releases). No Python required.

> Windows SmartScreen may show a warning because the file isn't signed. Click **More info → Run anyway**.

## Run from source

Requirements: Windows 10 or 11 and Python 3.10+

```powershell
git clone https://github.com/sera-root/elgrande-topbar.git
cd elgrande-topbar
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python topbar.py
```

On first launch you'll create a local account.

## macOS

There's a separate macOS version: `topbar_mac.py`.

```bash
git clone https://github.com/sera-root/elgrande-topbar.git
cd elgrande-topbar
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements_mac.txt
python topbar_mac.py
```

- Music info works with **Spotify** and **Apple Music**. On first launch macOS asks for permission to control these apps. Click **OK**.
- "Lock screen" needs Accessibility access: *System Settings → Privacy & Security → Accessibility*.
- The bar sits just below the macOS menu bar. Blur is Windows-only.

## Usage

| Action | How |
|---|---|
| Open / close dashboard | Grid icon on the left, or `Esc` |
| Settings | ⚙ in the dashboard, or right-click the bar |
| Pin / unpin an app | Right-click the app in the dashboard's "Apps" tab |
| Quit | Power icon in the dashboard, or right-click → Beenden |

## Data

All data stays on your PC, in `%APPDATA%\ElgrandeTopBar`:

- `profile.json`: username, display name, password hash
- `settings.json`: theme, modules, apps
- `notes.txt`, `avatar.png`

Forgot your password? Delete `profile.json` and create a new account on the next launch.

## Build the .exe yourself

```powershell
pip install pyinstaller
pyinstaller --onefile --windowed --name ElgrandeTopBar --collect-all winrt topbar.py
```

The file ends up in `dist\ElgrandeTopBar.exe`.

## License

[MIT](LICENSE)
