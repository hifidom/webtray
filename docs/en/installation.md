[← Overview](../../README.md)

# Installation

**English** · [Deutsch](../de/installation.md)

This page describes how to install, start and remove WebTray. What your desktop
needs is listed under [Requirements](../../README.md#requirements).

- [Debian package](#debian-package)
- [From source](#from-source)
- [Trying it without installing](#trying-it-without-installing)
- [Start on login](#start-on-login)
- [Desktop entry for an installation from source](#desktop-entry-for-an-installation-from-source)
- [Removing](#removing)

## Debian package

The packages are in the hifidom apt repository (`http://sw.hifidom.com`,
trixie/multiverse), signed with the key of the repository. Once it is set up on
your computer:

```bash
sudo apt install webtray
```

You can also [build the package yourself](development.md#building-the-debian-package)
and install the file:

```bash
sudo apt install ./webtray_*_all.deb
```

The installation starts WebTray in your running session, so the tray icon
appears right away, without logging out. The package uses Debian's own Qt
libraries.

## From source

```bash
git clone https://github.com/hifidom/webtray.git
cd webtray
python3 -m venv .venv
source .venv/bin/activate
pip install .
webtray
```

## Trying it without installing

In the source folder, with PySide6 available:

```bash
pip install PySide6
./run-webtray.sh
```

## Start on login

WebTray starts with your desktop from the first run on. You switch this off and
on in the menu of any tray icon with *Start on login*.

A second start never doubles the icons: it reaches the WebTray already running
and shows or hides its windows.

### For advanced users

- The entry is `~/.config/autostart/webtray.desktop`. Cinnamon, GNOME, KDE and
  XFCE read this location. The Debian package writes it for every regular user;
  users created later get it on their first start.
- There is no system-wide entry in `/etc/xdg/autostart`, because Cinnamon ignores
  that location and lists its entries as disabled.
- WebTray renews the entry on every start while *Start on login* is on. Switched
  off in the menu, the entry stays in place but is disabled.

## Desktop entry for an installation from source

The Debian package brings its own menu entry. From source you create it like
this:

```bash
install -Dm644 assets/webtray.desktop \
  ~/.local/share/applications/webtray.desktop
install -Dm644 src/webtray/icons/256x256.png \
  ~/.local/share/icons/hicolor/256x256/apps/webtray.png
mkdir -p ~/.config/autostart
ln -sf ~/.local/share/applications/webtray.desktop \
  ~/.config/autostart/webtray.desktop
```

The entry calls the command `webtray`. It has to be in the path of your desktop
session, for example through `pipx install .`; otherwise adjust `Exec=`.

## Removing

```bash
sudo apt remove webtray
```

This also ends a running WebTray. Your settings and sessions stay in your home
directory; the folders are listed under
[Storage locations](configuration.md#storage-locations).
