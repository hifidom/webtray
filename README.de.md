# WebTray

[English](README.md) · **Deutsch**

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![CI](https://github.com/hifidom/webtray/actions/workflows/ci.yml/badge.svg)](https://github.com/hifidom/webtray/actions/workflows/ci.yml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)

**WebTray** hält deine liebsten Web-Anwendungen griffbereit. Jede eingerichtete
Seite bekommt ein eigenes Symbol im Infobereich (Tray). Ein Klick öffnet die
Seite in einem schlanken eigenen Fenster, ein weiterer Klick blendet es wieder
aus. Keine Tabs, keine Adresszeile: Deine Web-Anwendungen verhalten sich wie
gewöhnliche Programme.

![Eine Web-Anwendung im eigenen Fenster, zwei Symbole im Tray](docs/images/desktop.webp)

## Highlights

- **Ein Tray-Symbol je Seite:** Ein Linksklick zeigt das Fenster oder blendet es
  aus. Ruht der Mauszeiger auf dem Symbol, nennt ein Hinweis Name und Adresse
  der Seite.

  ![Der Hinweis über einem Tray-Symbol mit Name und Adresse der Seite](docs/images/hover.webp)

- **Ein Fenster je Seite:** Seiten bleiben nebeneinander offen. Jedes Fenster
  merkt sich Größe, Position und Zoom.

- **Alles im Tray-Menü:** Ein Rechtsklick auf ein beliebiges Symbol führt zu den
  Einstellungen, startet WebTray bei der Anmeldung oder hält die Fenster im
  Vordergrund.

  ![Das Menü eines Tray-Symbols](docs/images/menu.webp)

- **Alle Seiten in einer Liste:** hinzufügen, bearbeiten, entfernen und
  umsortieren. `https://` ergänzt WebTray selbst.

  ![Der Dialog „Configure URLs“ mit zwei Seiten](docs/images/configure.webp)

- **Eigener Titel und eigenes Symbol:** für jede Seite möglich. Ohne sie gelten
  der Titel der Seite und ihr Favicon.

  ![Der Dialog „Edit URL“ mit Adresse, Titel, Symbol und der Option zum Neuladen](docs/images/editor.webp)

- **Scharfe Symbole:** Favicons werden in der besten Auflösung geladen, die die
  Seite anbietet, und sind auch auf HiDPI-Bildschirmen klar.

- **Anmeldungen bleiben erhalten:** Cookies und Sitzungen liegen auf der
  Festplatte, nach einem Neustart bist du weiter angemeldet.

- **Auch für Skripte:** `webtray open`, `close` und `toggle` steuern das laufende
  Programm aus jeder Shell, und eine Datei mit einer Adresse in einem Ordner wird
  sofort zum Tray-Symbol.

- **Robust:** Stürzt der Prozess einer Webseite ab, lädt sie sich neu, statt ein
  weißes Fenster zu hinterlassen.

Mehr dazu unter [Bedienung](docs/de/usage.md).

## Voraussetzungen

- Ein Linux-Desktop mit Infobereich (Tray):
  - **X11:** KDE Plasma, XFCE, LXQt, Cinnamon, MATE, …
  - **GNOME:** mit der Erweiterung *AppIndicator and KStatusNotifierItem*
  - **Wayland:** ein Desktop mit StatusNotifier-Unterstützung, etwa KDE oder
    GNOME mit der genannten Erweiterung
- Python 3.9 oder neuer mit [PySide6](https://pypi.org/project/PySide6/) 6.5
  oder neuer; darin ist QtWebEngine (Chromium) enthalten. Das Debian-Paket
  bringt mit, was es braucht.

## Dokumentation

| | |
|---|---|
| [Installation](docs/de/installation.md) | Debian-Paket, aus dem Quelltext, Start bei der Anmeldung, Entfernen |
| [Bedienung](docs/de/usage.md) | erste Seite, Fenster, Tray-Menü, Titel und Symbole, Tasten, Befehlszeile |
| [Konfiguration](docs/de/configuration.md) | Speicherorte, Einstellungsdatei, URL-Dateien, Umgebungsvariablen |
| [Problemlösung](docs/de/troubleshooting.md) | fehlendes Tray-Symbol, abgebrochener Start |
| [Entwicklung](docs/de/development.md) | Projektaufbau, Paket bauen, Screenshots |

Die Oberfläche ist englisch. Was sich je Version geändert hat, steht im
[Changelog](CHANGELOG.md) (englisch).

## Mitmachen

Fehler und Ideen gern als
[Issue](https://github.com/hifidom/webtray/issues); für Änderungen siehe
[CONTRIBUTING.md](CONTRIBUTING.md) (englisch).

## Lizenz

Apache License 2.0, siehe [LICENSE](LICENSE) und [NOTICE](NOTICE).
