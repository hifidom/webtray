[← Übersicht](../../README.de.md)

# Installation

[English](../en/installation.md) · **Deutsch**

Diese Seite beschreibt, wie du WebTray installierst, startest und entfernst. Was
dein Desktop dafür braucht, steht unter
[Voraussetzungen](../../README.de.md#voraussetzungen).

- [Debian-Paket](#debian-paket)
- [Aus dem Quelltext](#aus-dem-quelltext)
- [Ausprobieren ohne Installation](#ausprobieren-ohne-installation)
- [Start bei der Anmeldung](#start-bei-der-anmeldung)
- [Menüeintrag bei Installation aus dem Quelltext](#menüeintrag-bei-installation-aus-dem-quelltext)
- [Entfernen](#entfernen)

## Debian-Paket

Die Pakete liegen im apt-Repository von hifidom (`http://sw.hifidom.com`,
trixie/multiverse) und sind mit dem Schlüssel des Repositorys signiert. Ist es
auf deinem Rechner eingerichtet, genügt:

```bash
sudo apt install webtray
```

Du kannst das Paket auch
[selbst bauen](development.md#das-debian-paket-bauen) und die Datei
installieren:

```bash
sudo apt install ./webtray_*_all.deb
```

Die Installation startet WebTray in deiner laufenden Sitzung. Das Tray-Symbol
erscheint also sofort, ohne neue Anmeldung. Das Paket verwendet die
Qt-Bibliotheken von Debian.

## Aus dem Quelltext

```bash
git clone https://github.com/hifidom/webtray.git
cd webtray
python3 -m venv .venv
source .venv/bin/activate
pip install .
webtray
```

## Ausprobieren ohne Installation

Im Quelltextordner, sobald PySide6 vorhanden ist:

```bash
pip install PySide6
./run-webtray.sh
```

## Start bei der Anmeldung

Nach dem ersten Start beginnt WebTray künftig zusammen mit deinem Desktop. Das
schaltest du im Menü jedes Tray-Symbols mit *Start on login* aus und wieder ein.

Ein zweiter Start verdoppelt die Symbole nicht: Er erreicht das laufende WebTray
und zeigt dessen Fenster oder blendet sie aus.

### Für Fortgeschrittene

- Der Eintrag ist `~/.config/autostart/webtray.desktop`. Cinnamon, GNOME, KDE und
  XFCE lesen diesen Ort. Das Debian-Paket legt ihn für jeden normalen Benutzer
  an; später angelegte Benutzer bekommen ihn beim ersten Start.
- Einen systemweiten Eintrag in `/etc/xdg/autostart` gibt es nicht, weil Cinnamon
  diesen Ort ignoriert und seine Einträge als deaktiviert anzeigt.
- Solange *Start on login* eingeschaltet ist, erneuert WebTray den Eintrag bei
  jedem Start. Im Menü ausgeschaltet, bleibt er bestehen, ist aber deaktiviert.

## Menüeintrag bei Installation aus dem Quelltext

Das Debian-Paket bringt seinen Menüeintrag mit. Bei einer Installation aus dem
Quelltext legst du ihn so an:

```bash
install -Dm644 assets/webtray.desktop \
  ~/.local/share/applications/webtray.desktop
install -Dm644 src/webtray/icons/256x256.png \
  ~/.local/share/icons/hicolor/256x256/apps/webtray.png
mkdir -p ~/.config/autostart
ln -sf ~/.local/share/applications/webtray.desktop \
  ~/.config/autostart/webtray.desktop
```

Der Eintrag ruft den Befehl `webtray` auf. Er muss im Pfad deiner
Desktop-Sitzung liegen, zum Beispiel durch `pipx install .`; sonst passe `Exec=`
an.

## Entfernen

```bash
sudo apt remove webtray
```

Das beendet auch ein laufendes WebTray. Einstellungen und Sitzungen bleiben in
deinem Heimatverzeichnis; die Ordner stehen unter
[Speicherorte](configuration.md#speicherorte).
