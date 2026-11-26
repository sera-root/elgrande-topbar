# Elgrande TopBar

🇬🇧 [English](README.md) · 🇩🇪 Deutsch

Eine moderne, minimalistische Top-Bar für Windows 11, gebaut mit Python und PySide6. Sie sitzt oben am Bildschirmrand und zeigt Uhrzeit, aktuelle Musik, Lautstärke und mehr. Mit einem Klick klappt sie zu einem Control-Center-Dashboard auf.

## Features

- **Musik**: Cover, Titel und Artist des aktuell laufenden Mediums (Spotify, YouTube, …), mit Zurück, Play/Pause, Weiter und spulbarer Zeitleiste
- **Lautstärke**: Regler für die Windows-Systemlautstärke, mit Mute-Klick und Mausrad
- **Dashboard**: Live-Werte für CPU, RAM, Speicher und Netzwerk, dazu Schnellaktionen (Papierkorb, Task-Manager, Audio-Ausgang, Top-Prozess)
- **Apps**: installierte Apps werden erkannt. Du kannst sie an die Leiste anpinnen und eigene Programme oder Websites hinzufügen
- **Tools**: Fokus-Timer, Bildschirm sperren, Screenshot, Ping-Test, Monitor aus
- **Notizen**: Schnellnotizen, die automatisch gespeichert werden
- **Design**: 8 Vorlagen (u. a. Glas und Unsichtbar), eigene Farben, Transparenz, Eckenradius, Blur
- **Leiste anpassen**: 13 Module einzeln ein- und ausschaltbar, Position links, mittig oder rechts
- **Lokales Konto**: Anmeldung beim Start, Profilbild und Anzeigename. Das Passwort wird nur als PBKDF2-Hash gespeichert
- **Autostart** mit Windows (optional)

## Voraussetzungen

- Windows 10 oder 11
- Python 3.10 oder neuer

## Download

Die fertige `.exe` findest du unter [Releases](../../releases). Einfach herunterladen und starten, Python ist nicht nötig.

> Windows SmartScreen kann eine Warnung anzeigen, weil die Datei nicht signiert ist. Klick auf **Weitere Informationen → Trotzdem ausführen**.

## Installation aus dem Quellcode

```powershell
git clone https://github.com/sera-root/elgrande-topbar.git
cd elgrande-topbar
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python topbar.py
```

Beim ersten Start legst du ein lokales Konto an.

## macOS

Für den Mac gibt es eine eigene Version: `topbar_mac.py`.

```bash
git clone https://github.com/sera-root/elgrande-topbar.git
cd elgrande-topbar
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements_mac.txt
python topbar_mac.py
```

- Die Musik-Anzeige funktioniert mit **Spotify** und **Apple Music**. Beim ersten Start fragt macOS, ob die Top-Bar diese Apps steuern darf. Klick auf **OK**.
- Für „Sperren“ braucht die App Zugriff auf die Bedienungshilfen: *Systemeinstellungen → Datenschutz & Sicherheit → Bedienungshilfen*.
- Die Leiste sitzt direkt unter der macOS-Menüleiste. Blur gibt es nur unter Windows.

## Bedienung

| Aktion | So geht's |
|---|---|
| Dashboard öffnen/schliessen | Grid-Symbol links oder `Esc` |
| Einstellungen | ⚙ im Dashboard oder Rechtsklick auf die Leiste |
| App an-/abpinnen | Rechtsklick auf die App im Dashboard-Tab „Apps“ |
| Beenden | Power-Symbol im Dashboard oder Rechtsklick → Beenden |

## Daten

Alle Daten bleiben lokal auf deinem PC, in `%APPDATA%\ElgrandeTopBar`:

- `profile.json`: Benutzername, Anzeigename, Passwort-Hash
- `settings.json`: Design, Module, Apps
- `notes.txt`, `avatar.png`

Passwort vergessen? Lösch `profile.json` und leg beim nächsten Start ein neues Konto an.

## Lizenz

MIT
