[← Übersicht](../../README.de.md)

# Entwicklung

[English](../en/development.md) · **Deutsch**

Diese Seite richtet sich an alle, die WebTray ändern oder bauen wollen. Die Regeln
für Beiträge stehen in [CONTRIBUTING.md](../../CONTRIBUTING.md) (englisch).

- [Einrichten](#einrichten)
- [Projektaufbau](#projektaufbau)
- [Das Debian-Paket bauen](#das-debian-paket-bauen)
- [Screenshots](#screenshots)
- [README-Vorschau](#readme-vorschau)

## Einrichten

```bash
git clone https://github.com/hifidom/webtray.git
cd webtray
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
webtray                # startet den Code der Arbeitskopie
ruff check src tools   # Lint
```

`./run-webtray.sh` startet WebTray aus dem Quelltextordner, ohne es zu
installieren.

## Projektaufbau

| Pfad | Inhalt |
|---|---|
| `src/webtray/app.py` | Hauptprogramm, Tray-Symbole, Fenster, Tastenkürzel, Befehlszeile |
| `src/webtray/store.py` | die Einstellungsdatei: lesen, schreiben, umwandeln |
| `src/webtray/config.py` | die Dialoge *Configure URLs* und *Edit URL* |
| `src/webtray/favicons.py` | Favicons laden und zwischenspeichern |
| `src/webtray/glcheck.py` | die Grafikprüfung vor dem Start |
| `src/webtray/about.py` | der About-Dialog |
| `debian/`, `build-deb.sh` | das Debian-Paket |
| `docs/` | diese Dokumentation auf Englisch und Deutsch, Bilder in `docs/images` |
| `tools/make_icons.py` | erzeugt die PNG-Symbole aus dem Logo |
| `tools/screenshots.py` | nimmt die Bilder dieser Dokumentation auf |
| `tools/readme-preview.sh` | zeigt die Dokumentation wie auf GitHub |

## Das Debian-Paket bauen

```bash
./build-deb.sh              # Version erhöhen und bauen
./build-deb.sh --no-bump    # die Version bauen, wie sie ist
```

Maßgeblich ist Debian trixie. Das Skript prüft die Bauwerkzeuge und die
Arbeitskopie, baut ein unsigniertes Paket und legt es in `pkg-out/` ab.

Ohne `--no-bump` erhöht es zuerst die letzte Stelle der Version, in
`debian/changelog` und in `webtray.__version__`, damit jedes Paket seine eigene
Version hat. Schlägt der Bau fehl, nimmt es die Änderung zurück. Die neue Version
steht danach in deiner Arbeitskopie; committe sie, um sie zu behalten.

Auch dpkg allein funktioniert; das Paket liegt dann im Ordner darüber:

```bash
dpkg-buildpackage -us -uc -b
```

Die CI baut das Paket im Job `deb-build` und bietet es als Artefakt an. Die Pakete
im apt-Repository von hifidom werden getrennt signiert; Signaturschlüssel gehören
nie zu diesem Projekt.

Das Paket hängt von den Qt-Bibliotheken von Debian ab: `python3-pyside6.qtcore`,
`.qtgui`, `.qtnetwork`, `.qtwidgets`, `.qtwebenginecore` und
`.qtwebenginewidgets`, dazu `python3-xlib` für scharfe Tray-Symbole unter X11.

## Screenshots

Ändert sich, was die Bilder zeigen, nimm sie neu auf:

```bash
sudo apt install xvfb openbox tint2 picom hsetroot xdotool imagemagick fonts-inter
pip install python-xlib pillow          # in der virtuellen Umgebung, neben PySide6

python tools/screenshots.py                    # alle
python tools/screenshots.py --only menu,hover  # nur diese
```

Die Bilder stammen von einem virtuellen Bildschirm mit eigenem Fenstermanager und
eigener Leiste, nicht von einem echten Desktop; bei dir sehen Rahmen, Farben und
Schriften anders aus. Das Skript nutzt ein temporäres Heimatverzeichnis und
die Demoseite in `tools/screenshots/demo`, ein Bild des hifidom music server mit
seiner Demo-Bibliothek. Deine eigenen Einstellungen und
Seiten erscheinen also nie im Bild, und ein laufendes WebTray wird nicht gestört.

## README-Vorschau

Zeigt die READMEs und die übrige Dokumentation so, wie GitHub sie zeigt:

```bash
sh tools/readme-preview.sh --serve                     # zeigen, bei Änderungen neu
sh tools/readme-preview.sh                             # nur rendern
sh tools/readme-preview.sh --serve docs/de/usage.md    # ab einer anderen Datei
```

Mit `--serve` steht die Vorschau unter <http://127.0.0.1:8098/> (`--port` ändert
den Port). Eine geänderte Datei wird neu gerendert, und die offene Seite lädt sich
selbst neu. Jede verlinkte Seite ist dabei, du kannst dich also durch die ganze
Dokumentation klicken. Die Seiten liegen auch als Dateien in
`build/readme-preview/`.

Gebraucht werden ein angemeldetes `gh`, Python 3 und Node.js. Den Text rendert
GitHub selbst über seine Markdown-API, er geht also an GitHub. Das Aussehen kommt
von `github-markdown-css`, das npm beim ersten Aufruf lädt; hell oder dunkel
richtet sich nach deinem System. Es fehlt nur der Rahmen der Seite auf GitHub.
