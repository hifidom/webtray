# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.18] - 2026-12-30

### Fixed

- Leaving *Configure URLs* with Esc or the window's close button discards the
  changes. Before, added, renamed and removed pages were already saved.
- A page removed or renamed in *Configure URLs* stays gone when its window had
  been open. Before, it was back without its title on the next start.
- Pages of drop-in URL files no longer become configured pages once their
  window was used, so they disappear with their file. Their window size,
  position and zoom are stored apart, in `file_sites`. Pages that an earlier
  version took over this way have to be removed once in *Configure URLs*.
- Adding a page that is already in the list, or renaming a page to one, is
  refused with a message. Before, it cleared the title and icon of the
  existing page.
- `webtray open/close/toggle <host>` also finds a page configured as
  `http://<host>` without a port. Before, only an explicit port matched.
- `webtray open/close/toggle ""` is a usage error (exit code 2). Before,
  `close ""` hid every window.
- A desktop font larger than 20 points is no longer taken for a size in
  pixels: it has the right size and follows the desktop's text scaling.
- Trays of drop-in URL files added at runtime get the same order as after a
  restart.
- Editing a drop-in URL file in place is noticed also when its URL is
  configured as well, or when the file had no URL before.
- The tray icon overlay frees its X11 graphics contexts; every repaint left
  one behind in the X server.
- No more tracebacks on the console when a favicon arrives after its tray
  icon or window is gone.
- The app icon's fallback file is looked up in the package, not in the current
  directory.

## [1.0.17] - 2026-12-30

### Fixed

- `webtray open/close/toggle <url>` finds the window of a configured page
  written differently: the command argument is matched by host, port (the
  scheme's default expanded), path and query, and a host typed without a
  scheme also matches the page's own scheme. Before, the CLI argument was
  compared to the window list by exact string, so
  `webtray toggle 127.0.0.1:8080` opened a second window over the page
  configured as `http://127.0.0.1:8080` (normalize() made an `https://`
  URL of it).

## [1.0.16] - 2026-12-28

### Added

- Documentation with screenshots in `docs/`, in English and German; the README
  is now a short overview. `tools/screenshots.py` takes the pictures again.
- `tools/readme-preview.sh` shows the READMEs and the documentation the way
  GitHub shows them.

### Fixed

- Pages can use the clipboard again: QtWebEngine asks the app for a
  feature permission before a page may write to the clipboard (since Qt 6.8
  `featurePermissionRequested`), and an unanswered request leaves the page's
  `navigator.clipboard` promise pending forever — a page's "Copy" button
  copied nothing while its own success notice showed. The clipboard is now
  granted to the origin of the page's own URL, and every other permission
  question is answered with a denial instead of left open.
- Downloads from a page arrive in the Downloads folder: QtWebEngine cancels
  every download the profile does not accept, so a page's "Download" button
  did nothing.

## [1.0.15] - 2026-12-27

## [1.0.14] - 2026-12-27

### Fixed

- Right-click context menu position and usability on HiDPI: the menu
  opened with its top edge at the icon's vertical center (Qt 6.10
  reports the panel strut in logical pixels in some setups and in
  physical ones in others; the assumed division halved the panel height
  to the icon center), so a release below the center activated the
  first item. The inset is now matched against `_NET_WORKAREA` (the
  physical truth), and the menu opens below the icon; the popup also
  waits for the button's release (Qt's XEmbed tray reports the right
  click on the press, and a menu popped up then grabs the pointer),
  with a short delay where no X11 forwarding carries the release
  (SNI hosts, Wayland).
- Cached favicons survive a start without internet: any network error
  deleted the icon cached from Google's favicon service. It is now
  dropped only when the service answers that it has none (HTTP 404/410).

### Added

- Per-URL "Reload the page when opening it" (URL editor): when off,
  opening the page from the tray shows the loaded page as it stands —
  WebEngine keeps the window's page while hidden, so there is no reload
  and no flicker; F5 reloads by hand on every page. Stored per URL
  (default: reload, as before).

### Fixed

- Tray icon order: the panel embeds every new icon left of the ones it
  knows, so the icons appeared in reverse order to the URL list; they
  are now created in reverse and read left to right like the list.

## [1.0.13] - 2026-12-25

### Added

- One window per page: every page opens in its own QtWebEngine window,
  pages stay open side by side, and a tray icon shows/hides its own
  window — other pages stay as they are. Geometry, zoom, title, window
  icon and shortcuts follow the window; F5 reloads the focused one;
  "Keep window on top" applies to all windows, and removing a URL
  closes its window. `webtray close` without a URL now hides all open
  windows; with a URL only that page's window.

## [1.0.11] - 2026-12-25

## [1.0.9] - 2026-12-25

## [1.0.7] - 2026-12-25

## [1.0.5] - 2026-12-25

### Added

- Command-line control of the running instance: `webtray open <url>`,
  `webtray close [url]` and `webtray toggle [url]` hand their command
  to the running WebTray over the single-instance socket — show, hide
  or toggle a page from a script, with exactly the tray icon's
  semantics for the same URL (a bare host name gets `https://` in
  front). A URL configured nowhere opens ephemerally: no tray icon,
  no window record, nothing stored. Exit codes: 0 delivered, 1 when
  WebTray is not running, 2 on a usage error; `webtray` without
  arguments keeps toggling as before. The commands are also listed in
  the About dialog.

### Changed

- `./build-deb.sh` bumps the last version digit before each build: a
  new `debian/changelog` entry and `webtray.__version__` are written
  to match (they were out of sync since 1.0.4), a failed build rolls
  the bump back, and `--no-bump` builds the version as committed.

### Fixed

- Pages on one host behind different ports get their own favicons:
  the icon cache and the XApp window icon are keyed by host **and
  port** (`127.0.0.1` and `127.0.0.1:8888` showed the same tray icon —
  the last fetched favicon won for both). Pages on their port use
  their own declared icons; the Google fallback only answers for
  plain hosts, so it is not asked for port pages.
- The declared SVG only fills tray sizes when it shares the rasters'
  design: a page that redirects into another app's UI declares that
  app's SVG, and the per-size merging put it into the tray size of
  the first page — both trays then showed the same icon. The SVG is
  compared at 32 px and dropped when the designs differ (normal
  sites, whose ICO and SVG match, keep the sharp SVG filling).

## [1.0.4] - 2026-12-02

## [1.0.3] - 2026-12-02

### Fixed

- Survives upgrades performed by a systemd service (the dsc8 updater):
  the package postinst now starts WebTray via `systemd-run --user` (the
  user's slice) instead of `setsid` — a `setsid` child stays inside the
  cgroup of the service that ran apt, and systemd kills it when that
  service exits; WebTray "ended itself" right after such upgrades.
  `setsid` remains as the fallback for non-systemd environments.

## [1.0.2] - 2026-12-02

## [1.0.1] - 2026-12-02

### Added

- Survives a graphical session that cannot create an OpenGL context: a
  startup probe switches WebTray to software rendering when GL context
  creation fails (observed on X11 right after an `apt upgrade`, where
  WebTray aborted with "QRhiGles2: Failed to create context"); GPU
  rendering returns by itself after the next login. `WEBTRAY_GL=software|gpu`
  overrides the probe.

### Fixed

- F5 and Ctrl+R reload the page again: Qt WebEngine consumed both keys
  inside the web page, so the reload shortcut never fired while the
  page had focus. They now use the application shortcut context and are
  active only while the window is visible.

## [1.0.0] - 2026-11-16

Initial release.

### Features

- One system-tray icon per configured URL: clicking opens or hides the
  page in a shared QtWebEngine window, right-click opens its menu.
- Favicons are fetched per site and cached; the tray tooltip and the
  window title follow the page title.
- Optional per URL (set in the tray menu): your own icon image
  (PNG/SVG/ICO/…) instead of the favicon, and your own title — the
  page's own title stays appended in the window title.
- Drop-in URL files: files in `~/.config/webtray/urls` are watched and
  added/removed live.
- Geometry, zoom and last page are remembered per URL.
- Crisp icons on HiDPI panels — native-size pixels are painted into
  the tray's X window (the desktop panel scales nothing).
- UI font follows the system settings.
- Autostart via `~/.config/autostart`, enabled by default and per user.
- Single instance: starting again hands the page to the running app.
- Configuration and about dialogs; Apache-2.0 license.
