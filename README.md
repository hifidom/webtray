# WebTray

**English** · [Deutsch](README.de.md)

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![CI](https://github.com/hifidom/webtray/actions/workflows/ci.yml/badge.svg)](https://github.com/hifidom/webtray/actions/workflows/ci.yml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)

**WebTray** keeps your favourite web apps close at hand. Every page you
configure gets its own icon in the system tray. Click it, and the page opens in
a lightweight window of its own; click again, and it hides. No tabs, no address
bar: your web apps behave like native desktop programs.

![A web app in its own window, two icons in the tray](docs/images/desktop.webp)

## Highlights

- **One tray icon per page:** a left click shows or hides the window. While the
  pointer rests on the icon, a note shows the name and address of the page.

  ![The note above a tray icon with the name and address of the page](docs/images/hover.webp)

- **One window per page:** pages stay open side by side. Each window remembers
  its own size, position and zoom.

- **Everything in the tray menu:** a right click on any icon leads to the
  settings, starts WebTray on login or keeps the windows on top.

  ![The menu of a tray icon](docs/images/menu.webp)

- **Pages in one list:** add, edit, remove and reorder them. `https://` is added
  for you.

  ![The dialog Configure URLs with two pages](docs/images/configure.webp)

- **Your own title and icon:** optional for every page. Without them the page's
  own title and its favicon are used.

  ![The dialog Edit URL with address, title, icon and the reload option](docs/images/editor.webp)

- **Sharp icons:** favicons are fetched in the best resolution the site offers
  and also look crisp on HiDPI panels.

- **Logins survive:** cookies and sessions are stored on disk, so you stay
  signed in after a restart.

- **Made for scripts, too:** `webtray open`, `close` and `toggle` control the
  running program from any shell, and a file with an address dropped into a
  folder becomes a tray icon at once.

- **Hard to knock over:** if the web page's process crashes, the page reloads by
  itself instead of leaving a white window.

More in the [user guide](docs/en/usage.md).

## Requirements

- A Linux desktop with a system tray:
  - **X11:** KDE Plasma, XFCE, LXQt, Cinnamon, MATE, …
  - **GNOME:** with the extension *AppIndicator and KStatusNotifierItem*
  - **Wayland:** a desktop with StatusNotifier support, such as KDE, or GNOME
    with the extension above
- Python 3.9 or newer with [PySide6](https://pypi.org/project/PySide6/) 6.5 or
  newer, which includes QtWebEngine (Chromium). The Debian package brings in
  what it needs.

## Documentation

| | |
|---|---|
| [Installation](docs/en/installation.md) | Debian package, from source, start on login, removing |
| [User guide](docs/en/usage.md) | first page, windows, tray menu, titles and icons, shortcuts, command line |
| [Configuration](docs/en/configuration.md) | storage locations, the settings file, URL files, environment variables |
| [Troubleshooting](docs/en/troubleshooting.md) | missing tray icon, aborted start |
| [Development](docs/en/development.md) | project layout, building the package, screenshots |

The user interface is in English. What changed in each version is listed in the
[changelog](CHANGELOG.md).

## Contributing

Bug reports and ideas are welcome as
[issues](https://github.com/hifidom/webtray/issues); for changes see
[CONTRIBUTING.md](CONTRIBUTING.md).

## License

Apache License 2.0, see [LICENSE](LICENSE) and [NOTICE](NOTICE).
