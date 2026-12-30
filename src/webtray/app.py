# Copyright 2026 Dieter Steinwedel
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Main application: tray icons, page windows and global actions."""

import os
import re
import shutil
import subprocess
import sys
import time

import shiboken6
from PySide6.QtCore import (
    QAbstractNativeEventFilter,
    QCoreApplication,
    QFileSystemWatcher,
    QPoint,
    QRect,
    QSize,
    QSocketNotifier,
    QStandardPaths,
    Qt,
    QTimer,
    QUrl,
    qVersion,
)
from PySide6.QtGui import (
    QCursor,
    QFont,
    QGuiApplication,
    QIcon,
    QImage,
    QKeySequence,
    QPixmap,
    QShortcut,
)
from PySide6.QtNetwork import QLocalServer, QLocalSocket, QNetworkAccessManager
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QLabel,
    QMenu,
    QSystemTrayIcon,
    QToolTip,
    QVBoxLayout,
)

from . import APP_NAME, APP_TITLE, about, favicons, glcheck
from . import store as settings_store
from .config import ConfigDialog, normalize

ICON_SIZES = (16, 20, 22, 24, 28, 32, 36, 40, 44, 48, 56, 64, 74, 96, 128, 192, 256, 512)
ICON_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")


def load_app_icon():
    """Branded icon: all sizes, plus 2x sources as real dpr-2 entries.

    Each size n is registered plainly; the 2n px PNG is registered at
    logical size n via addPixmap() with setDevicePixelRatio(2.0) —
    QIcon.addFile(path, QSize) does not set a dpr, it only hints a size.
    n px PNGs additionally become the dpr-2 source of logical size n/2
    when n/2 is not a base size (37 px is what the Cinnamon 2x tray
    requests), so 74 px tray requests get 1:1 pixels. XEmbed tray
    painting on Qt < 6.12 ignores dpr entirely — TrayPixelPainter
    covers that case with native pixels."""
    icon = QIcon()

    def add_dpr2(path):
        pm = QPixmap(path)
        if pm.isNull():
            return
        pm.setDevicePixelRatio(2.0)
        icon.addPixmap(pm, QIcon.Mode.Normal, QIcon.State.On)

    for size in ICON_SIZES:
        path = os.path.join(ICON_DIR, f"{size}x{size}.png")
        if os.path.isfile(path):
            icon.addFile(path)
        double = os.path.join(ICON_DIR, f"{2 * size}x{2 * size}.png")
        if 2 * size in ICON_SIZES and os.path.isfile(double):
            add_dpr2(double)
        half = size // 2
        if size % 2 == 0 and half not in ICON_SIZES and os.path.isfile(path):
            add_dpr2(path)
    if icon.isNull() and os.path.isfile(os.path.join(ICON_DIR, "icon.png")):
        icon = QIcon(os.path.join(ICON_DIR, "icon.png"))
    return icon


# Chromium's own watchdog notices: pages that resize the layout from inside
# a ResizeObserver callback get these on every following frame (the loop
# simply continues there — the page keeps working), so the repeated text
# is noise rather than a problem of the app.
BENIGN_CONSOLE_MESSAGES = ("ResizeObserver loop completed with undelivered "
                          "notifications",
                          "ResizeObserver loop limit exceeded")


class Page(QWebEnginePage):
    """Page whose JavaScript console output does not flood the console.

    QtWebEngine's default implementation prints every console.log/warn/error
    of the visited page to the terminal prefixed "js: " — pages with banner
    and tracking scripts bury a tray app's console in that (on heise.de the
    ResizeObserver watchdog alone repeats dozens of times a second). The
    messages come out with WEBTRAY_DEBUG instead, less the watchdog above."""

    def javaScriptConsoleMessage(self, level, message, line, source):
        if message.startswith(BENIGN_CONSOLE_MESSAGES):
            return
        if os.environ.get("WEBTRAY_DEBUG"):
            name = getattr(level, "name", str(level))
            name = name.replace("MessageLevel", "").lower()
            print(f"js [{name}] {message} ({source}:{int(line)})",
                  file=sys.stderr, flush=True)


def origin_key(url):
    """A URL's origin as a comparable tuple: QtWebEngine reports the
    requesting origin without the port when it is the scheme's default
    (http://127.0.0.1/ has port -1 there), so expand the defaults."""
    port = url.port()
    if port < 0:
        port = 443 if url.scheme() == "https" else 80
    return url.scheme().lower(), url.host().lower(), port


def page_key(url_str):
    """A page as a comparable key: the origin (see origin_key) plus path
    and query, so 127.0.0.1:8080 and 127.0.0.1:9090 stay apart. A URL
    without a path asks for the root ("/"), and the fragment is a scroll
    position within a page, not a page of its own."""
    url = QUrl(url_str)
    return origin_key(url) + (url.path() or "/", url.query())


_X11_DISPLAY = None           # False once opening failed (no X11, no xlib)


def x11_display():
    """One shared Xlib display, None where there is no X11 to talk to."""
    global _X11_DISPLAY
    if _X11_DISPLAY is None:
        try:
            from Xlib import display
            _X11_DISPLAY = display.Display()
        except Exception:
            _X11_DISPLAY = False
    return _X11_DISPLAY or None


def x11_skip_taskbar(widget):
    """Keep the window out of the panel's window list.

    Qt does this with Qt.Tool, whose utility window type muffin refuses
    to maximize — so the window stays a normal one (maximizable, with
    its maximize button) and these EWMH properties ask the panel to
    skip it. Both are live properties, the WM re-reads them on change.
    Qt rewrites _NET_WM_STATE when it maps the window, so the call
    belongs after show(). Without X11 (Wayland, Windows) there is
    nothing to do: Qt.Tool's flags keep the window out of the list."""
    d = x11_display()
    if d is None:
        return
    try:
        def atom(name):
            return int(d.intern_atom(name, False))

        win = d.create_resource_object("window", int(widget.winId()))
        win.change_property(atom("_NET_WM_WINDOW_TYPE"), atom("ATOM"), 32,
                            [atom("_NET_WM_WINDOW_TYPE_NORMAL")])
        state = atom("_NET_WM_STATE")
        data = win.get_full_property(state, atom("ATOM"))
        values = [int(v) for v in (data.value if data else [])]
        for skip in (atom("_NET_WM_STATE_SKIP_TASKBAR"),
                     atom("_NET_WM_STATE_SKIP_PAGER")):
            if skip not in values:
                values.append(skip)
        win.change_property(state, atom("ATOM"), 32, values)
        d.flush()
    except Exception:
        pass                      # a decoration detail — never fatal


def x11_icon_name(widget, name):
    """Per-window icon of the XApp protocol (Cinnamon's window-list).

    Cinnamon 6.4 does not read Qt's _NET_WM_ICON for the window list:
    the applet renders meta_window_get_icon_name, which muffin feeds
    from the live UTF8_STRING property _NET_WM_XAPP_ICON_NAME — an
    absolute icon-file path (the applet checks g_path_is_absolute) or
    a themed icon name. muffin only reacts to PropertyNotify and the
    applet only reloads on an actual value change, so the property is
    deleted and re-set: a plain re-set of the same string notifies with
    no change, which leaves a window mapped without the property (the
    startup window) stuck at the app icon. Like x11_skip_taskbar:
    X11-only, never fatal."""
    d = x11_display()
    if d is None:
        return
    try:
        win = d.create_resource_object("window", int(widget.winId()))
        atom = d.intern_atom("_NET_WM_XAPP_ICON_NAME", False)
        win.delete_property(atom)
        if name:
            win.change_property(atom, d.intern_atom("UTF8_STRING", False), 8,
                                list(name.encode("utf-8")))
        d.flush()
    except Exception:
        pass                      # a decoration detail — never fatal


def window_flags(on_top):
    """The title bar: movable, resizable, close and maximize buttons —
    no minimize — and no taskbar entry of its own.

    The maximizable, taskbar-free combination needs a trade-off:
    Qt.Tool keeps windows out of the taskbar by being a utility
    window, and muffin does not maximize those. So on X11 the window
    is a normal one that asks the panel via EWMH to skip it
    (x11_skip_taskbar); elsewhere Qt.Tool does the skipping."""
    flags = Qt.Window if x11_display() is not None else Qt.Tool
    flags |= (Qt.CustomizeWindowHint | Qt.WindowTitleHint
              | Qt.WindowCloseButtonHint | Qt.WindowMaximizeButtonHint)
    if on_top:
        flags |= Qt.WindowStaysOnTopHint
    return flags


class TrayView(QWebEngineView):
    """Browser window that remembers its geometry and zoom on close and hide.

    Its title bar (window_flags) has the close and the maximize button,
    no minimize, and the window stays out of the panel's window list.
    """

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self._store = store
        self.current_url = ""
        self.ephemeral = False       # page opened from outside (CLI): stores nothing
        self._win_icon_source = ""  # icon set by: "custom" / "fetched" / page
        self._xapp_icon_name = ""   # XApp icon path, re-applied on rebuilds
        self.setWindowFlags(window_flags(store.on_top()))

    def set_on_top(self, on_top):
        """Above the other windows, or not.

        Changing window flags hides the window on Qt, so it is shown
        again at its place — maximized stays maximized. The show and
        the flag change make Qt rewrite _NET_WM_STATE, so the panel
        skip has to be re-applied after it — and a re-created window
        lost its XApp icon property too."""
        was_visible = self.isVisible()
        maximized = self.isMaximized()
        self.setWindowFlags(window_flags(on_top))
        if was_visible:
            if maximized:
                self.showMaximized()
            else:
                self.show()
            self.raise_()
            self.activateWindow()
            x11_skip_taskbar(self)
            x11_icon_name(self, self._xapp_icon_name)

    def remember_geometry(self):
        """Store window size/position and zoom — globally and per URL.

        closeEvent does this on its own; callers that only hide() the
        window must call it, hide() fires no closeEvent. An ephemeral
        page (the CLI's open of a URL that is configured nowhere) keeps
        its record empty: the global window geometry saves as always,
        the URL gets no site entry — an entry would make the URL a
        configured page on the next start."""
        self._store.save_window(self, self.zoomFactor())
        if not self.ephemeral:
            self._store.save_site_window(self.current_url, self, self.zoomFactor())

    def closeEvent(self, event):
        self.remember_geometry()
        super().closeEvent(event)


def standard_key(name, fallback):
    """QKeySequence.StandardKey member as far as the PySide6 version has it,
    the literal key text otherwise (PySide6 lacks ZoomReset/ZoomOriginal)."""
    key = getattr(QKeySequence.StandardKey, name, None)
    return QKeySequence(key) if key is not None else QKeySequence(fallback)


def hide_window(view):
    """Hide the window, remembering size/position and zoom first:
    the tray and the window shortcuts hide() without closing, so
    closeEvent — the only automatic saver — does not run."""
    view.remember_geometry()
    view.hide()


def view_is_focused(view):
    """True when this view — its window or its web page — has the focus.
    WebEngine renders into a child widget, so the focus widget is below
    the view and the parent walk finds it; without a focus widget (the
    pointer is on the panel) the active window decides."""
    w = QApplication.focusWidget()
    if w is None:
        return QApplication.activeWindow() is view
    while w is not None:
        if w is view:
            return True
        w = w.parentWidget()
    return QApplication.activeWindow() is view


def setup_shortcuts(view, on_refresh=None, is_focused=None):
    """Zoom and window shortcuts (shown in the About dialog).

    F5 and Ctrl+R need the application shortcut context: Qt WebEngine
    consumes those two keys inside the web page, so the window's own
    shortcut context never sees them and the reload never fires. The
    application context is consulted before the web page gets the key.
    They are enabled only while the window is visible, so an F5 typed
    into the app's dialogs while its page is hidden does nothing. With
    several page windows open, every window's application shortcut
    fires on F5 — is_focused lets only the window with the focus reload
    (the zoom and Ctrl+W shortcuts carry the window context and reach
    only the focused window on their own)."""
    focused = is_focused if is_focused is not None else lambda: True

    def zoom_by(factor):
        view.setZoomFactor(min(max(view.zoomFactor() * factor, 0.25), 5.0))

    def do_refresh():
        if focused():
            view.reload()
            if on_refresh is not None:
                on_refresh()

    shortcuts = [
        (standard_key("ZoomIn", "Ctrl++"), lambda: zoom_by(1.1)),
        (standard_key("ZoomOut", "Ctrl+-"), lambda: zoom_by(1 / 1.1)),
        (standard_key("ZoomReset", "Ctrl+0"), lambda: view.setZoomFactor(1.0)),
        (QKeySequence("Ctrl+W"), lambda: hide_window(view)),
        (QKeySequence("Ctrl+F4"), lambda: hide_window(view)),
    ]
    reload_shortcuts = []
    # F5 is listed explicitly: QKeySequence.StandardKey.Refresh resolves to
    # Ctrl+R on Linux, so the F5 half of "F5 / Ctrl+R" needs its own entry
    seen_seq = set()
    for seq in (standard_key("Refresh", "F5"), QKeySequence("Ctrl+R"),
                QKeySequence(Qt.Key.Key_F5)):
        text = seq.toString()
        if text in seen_seq:
            continue
        seen_seq.add(text)
        sc = QShortcut(seq, view)
        sc.setContext(Qt.ApplicationShortcut)
        sc.activated.connect(do_refresh)
        reload_shortcuts.append(sc)

    def on_visibility(visible):
        for sc in reload_shortcuts:
            sc.setEnabled(visible)

    # QWebEngineView is not a QWidget and has no visibility signal of its
    # own; the page's visibleChanged follows the window's show and hide
    view.page().visibleChanged.connect(on_visibility)
    on_visibility(view.isVisible())

    for seq, handler in shortcuts:
        sc = QShortcut(seq, view)
        sc.activated.connect(handler)


AUTOSTART_DESKTOP = """\
[Desktop Entry]
Type=Application
Version=1.0
Name=WebTray
GenericName=Web Application Tray Launcher
Comment=Open web applications from the system tray
Exec={exe}
Icon=webtray
Terminal=false
Categories=Network;WebBrowser;Utility;
StartupNotify=false
X-GNOME-Autostart-enabled={flag}
"""


def autostart_path():
    """Per-user XDG autostart entry (~/.config/autostart/webtray.desktop).
    Cinnamon and friends fully manage this location in their autostart GUI."""
    cfg = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.ConfigLocation)
    return os.path.join(cfg, "autostart", "webtray.desktop")


def autostart_enabled():
    path = autostart_path()
    if not os.path.isfile(path):
        return False
    with open(path, encoding="utf-8") as f:
        m = re.search(r"(?im)^\s*X-GNOME-Autostart-enabled\s*=\s*(\w+)", f.read())
    return m.group(1).lower() != "false" if m else True


def set_autostart(enable):
    path = autostart_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    exe = shutil.which("webtray") or "webtray"
    with open(path, "w", encoding="utf-8") as f:
        f.write(AUTOSTART_DESKTOP.format(exe=exe, flag="true" if enable else "false"))


def urls_dir():
    """Drop-in URL files directory: ~/.config/webtray/urls (watched)."""
    return os.path.join(settings_store.config_dir(), "urls")


def read_url_file(path):
    """First http(s) URL in a file: plain "https://…" line, or URL= line
    (Windows .url INetShortcut / .desktop Type=Link style)."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if line.lower().startswith("url="):
                    line = line[4:].strip().strip("\"'")
                if line.lower().startswith(("http://", "https://")):
                    return line
    except OSError:
        return None
    return None


def url_files():
    """Paths of the drop-in files in urls_dir(), with or without a usable
    URL; hidden files, backups and temp files are ignored."""
    d = urls_dir()
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return []
    paths = [os.path.join(d, name) for name in names
             if not name.startswith(".")
             and not name.endswith((".tmp", ".bak", ".swp", "~"))]
    return [path for path in paths if os.path.isfile(path)]


def file_url_entries():
    """url -> path of the drop-in files that contain a URL."""
    entries = {}
    for path in url_files():
        url = read_url_file(path)
        if url:
            entries[url] = path
    return entries


class WebTray:
    """Owns the tray icons, the shared web view and all actions."""

    def __init__(self, app):
        self.app = app
        self.store = settings_store.Store()
        self.engine_info = "Chromium (probed at startup…)"
        self._probe_page = None
        self.url_trays = {}   # url -> QSystemTrayIcon (references are mandatory!)
        self.file_urls = {}   # url -> path of drop-in URL files (urls dir)

        # urls dir: watch for added/removed/changed files (inotify backend)
        os.makedirs(urls_dir(), exist_ok=True)
        self.watcher = QFileSystemWatcher(app)
        self.watcher.directoryChanged.connect(self._on_watch_change)
        self.watcher.fileChanged.connect(self._on_watch_change)
        self._sync_timer = QTimer(app)   # debounce bursts (atomic saves)
        self._sync_timer.setSingleShot(True)
        self._sync_timer.setInterval(200)
        self._sync_timer.timeout.connect(self._sync_file_urls)

        # autostart: enabled by default — on first start, and self-healing
        # on every start (rewrites the entry if the desktop's autostart GUI
        # disabled it). ~/.config/autostart is honored by Cinnamon, GNOME,
        # KDE, XFCE …; the tray menu entry remains the user's on/off switch.
        autostart = self.store.autostart()
        if autostart is None:
            self.store.set_autostart(True)
            autostart = True
        if autostart:
            set_autostart(True)

        self.base_icon = QIcon.fromTheme(APP_NAME, load_app_icon())
        app.setWindowIcon(self.base_icon)
        self.cache_dir = os.path.join(
            QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation),
            "favicons")
        self.tray_painter = TrayPixelPainter(app, self.base_icon)

        # context menu opens on the right button's release: the armed
        # menu, and the timer that opens it where the filter cannot see
        # the release (short delay without X11, long backup with it)
        self._pending_menu = None
        self._menu_release_timer = QTimer(app)
        self._menu_release_timer.setSingleShot(True)
        self._menu_release_timer.timeout.connect(self._context_released)

        self.profile = self._make_profile()
        self.views = {}           # url -> TrayView (one window per page, built on open)
        self._last_view = None    # window opened last (toggle_last shows this one)
        self.nam = QNetworkAccessManager(app)

        self._probe_engine()
        self._make_main_tray()
        self.rebuild_url_trays()
        self._sync_file_urls()       # drop-in URL files from the urls dir
        self.tray_painter.start()

        # also save geometry and zoom on "Quit" (globally and per URL)
        app.aboutToQuit.connect(self.save_all)

    # ---------- setup ----------

    def _make_profile(self):
        """Persistent WebEngine profile: logins survive restarts."""
        data_dir = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
        os.makedirs(data_dir, exist_ok=True)
        profile = QWebEngineProfile(APP_NAME, self.app)
        # Qt 6.5-6.11: set the paths explicitly; Qt 6.12+: the default path
        # (~/.local/share/<app>) is persistent for named profiles anyway —
        # everything lives below QtWebEngineDefault there.
        if hasattr(profile, "setStoragePath"):
            profile.setStoragePath(data_dir)
        elif hasattr(profile, "setPersistentStoragePath"):
            profile.setPersistentStoragePath(data_dir)
            if hasattr(profile, "setPersistentCookiesPath"):
                profile.setPersistentCookiesPath(os.path.join(data_dir, "cookies"))
        profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)

        # pages offer downloads (files, playlists); QtWebEngine cancels
        # every download a profile does not accept, so without this the
        # page's "Download" button does nothing at all
        profile.downloadRequested.connect(self._accept_download)
        return profile

    def _accept_download(self, download):
        """Save the page's download to the user's Downloads folder under the
        page's suggested file name, as a browser does."""
        download.setDownloadDirectory(QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DownloadLocation))
        download.accept()

    def _make_view(self, url):
        """A page's own window: its own view, page, title, icon, geometry
        and shortcuts. Built when the URL is first opened (the app starts
        windowless); every page a user opens lives side by side."""
        view = TrayView(self.store)
        view.current_url = url
        view._loaded_url = ""    # the page shown in this window (open_url)
        page = Page(self.profile, view)
        view.setPage(page)

        # window icon = the loaded page's own favicon, only as the
        # fallback: apply_window_icon replaces it with the cached,
        # multi-size icon of the URL (the page icon is a single 16 px)
        page.iconChanged.connect(lambda icon, v=view: self.on_page_icon(v, icon))

        # survive renderer crashes: reload the page instead of a white window
        def on_render_terminated(status, _exit_code, v=view):
            normal = QWebEnginePage.RenderProcessTerminationStatus.NormalTerminationStatus
            if status != normal:
                v.reload()

        page.renderProcessTerminated.connect(on_render_terminated)

        # QtWebEngine asks the app about feature permissions; an unanswered
        # question is never answered, so connect the signal of whichever
        # API this Qt version has (featurePermissionRequested since 6.8,
        # permissionRequested before)
        if hasattr(page, "featurePermissionRequested"):
            page.featurePermissionRequested.connect(
                lambda origin, feature, v=view: self._answer_permission(v, origin, feature))
        elif hasattr(page, "permissionRequested"):
            page.permissionRequested.connect(
                lambda origin, feature, v=view: self._answer_permission(v, origin, feature))

        # restore the last window size/position; first start: centered, one third of the desktop
        if not settings_store.apply_geometry(view, self.store.geometry_for(url)):
            self.default_geometry(view)
        x11_skip_taskbar(view)       # showMaximized above may have mapped it
        x11_icon_name(view, view._xapp_icon_name)

        # window title and the tray tooltip of the URL follow the page
        # title: a URL with a custom title shows only that (its own
        # name is stable, the page's changes), without one shows the
        # page's title. The tooltip always ends with the URL, so hovering
        # shows which page opens
        def on_title(title, v=view):
            if not title:
                return
            v.setWindowTitle(self.custom_title(v.current_url) or title)
            tray = self.url_trays.get(v.current_url)
            if tray is not None:
                tray.setToolTip(self.tray_tooltip(v.current_url, title))

        view.titleChanged.connect(on_title)

        setup_shortcuts(view, lambda v=view: self.refresh_favicon(v.current_url),
                        lambda v=view: view_is_focused(v))
        return view

    def _answer_permission(self, view, origin, feature):
        """The page's feature-permission question, answered at once.

        A page that asks and gets no answer waits forever: with the
        clipboard that is what made every "Copy" button in a page copy
        nothing (navigator.clipboard.writeText() stays pending, and the
        execCommand("copy") fallback fails). Browsers grant clipboard
        writes to user interaction on their own, so the clipboard is
        granted to the origin of the URL the user configured for this
        window; a page navigating elsewhere gets no clipboard here.
        Everything the app has no presenter for — camera, microphone,
        location, notifications, fonts — is denied, so pages see a
        denial instead of waiting."""
        name = getattr(feature, "name", "")
        grant = (name in ("ClipboardReadWrite", "ClipboardWrite", "ClipboardRead")
                 and origin_key(origin) == origin_key(QUrl(view.current_url)))
        policy = QWebEnginePage.PermissionPolicy
        policy = (policy.PermissionGrantedByUser if grant
                  else policy.PermissionDeniedByUser)
        page = view.page()
        if hasattr(page, "setFeaturePermission"):
            page.setFeaturePermission(origin, feature, policy)
        else:
            page.setPermission(origin, feature, policy)

    def view_for(self, url):
        """The URL's window, created on first use."""
        view = self.views.get(url)
        if view is None:
            view = self.views[url] = self._make_view(url)
        return view

    def _probe_engine(self):
        """Read navigator.userAgent from a probe page to learn the
        QtWebEngine/Chromium versions for the About dialog."""
        probe = Page(self.profile)

        def probe_loaded(_ok):
            def store(ua):
                if ua:
                    self.engine_info = ua

            probe.runJavaScript("navigator.userAgent", store)

        probe.loadFinished.connect(probe_loaded)
        probe.load(QUrl("about:blank"))
        self._probe_page = probe   # keep the reference!

    def _make_main_tray(self):
        """The app's own icon, shown only while no URL is configured.

        With no page open there is no window to show, so the menu starts at
        Configure URLs…; a left click still runs toggle_last, which opens the
        configuration dialog for the first page."""
        self.main_tray = QSystemTrayIcon(self.base_icon)
        self.main_tray.setToolTip(APP_TITLE)
        menu = QMenu()
        menu.addAction("Configure URLs...", self.open_config)
        menu.addAction(f"About {APP_TITLE}", self.show_about)
        menu.addSeparator()
        self._autostart_action(menu)
        self._on_top_action(menu)
        menu.addAction("Quit", self.app.quit)
        self.main_tray.activated.connect(
            lambda reason, m=menu: self._tray_activated(reason, m, self.toggle_last))
        self.main_tray._menu = menu      # popup style: keep the reference
        self.main_tray.show()
        self.tray_painter.register(self.main_tray)

    def _tray_activated(self, reason, menu, on_trigger):
        """Left click runs the action; right click opens the context menu
        (see _open_context_menu)."""
        act = QSystemTrayIcon.ActivationReason
        if reason == act.Trigger:
            on_trigger()
        elif reason == act.Context:
            self._open_context_menu(menu)

    def _open_context_menu(self, menu):
        """Open the context menu on the right button's release, at the
        panel's inner edge (popup_menu: correct position on HiDPI, all Qt
        versions, top and bottom panels).

        Qt's XEmbed tray reports Context on the right press (Qt 6 dropped
        the Complete reasons), and popping up then makes the menu grab the
        pointer, so the release lands on the item under the cursor and
        activates it: the menu is only usable while the button stays down.
        The clicks reach the icon windows as plain X events the panel
        forwards (Cinnamon) or as XInput2 events straight from the X
        server (panels embedding the real window: MATE, XFCE), and the
        native event filter sees both, so the popup waits for the release
        (watch_tray_release). Panels whose clicks Qt reports without any
        X11 forwarding (SNI hosts, Wayland, Windows) get the menu after a
        short delay, which is past the release there; where the filter
        watches, a long backup timer covers a release no panel forwards."""
        self._pending_menu = menu
        self._menu_release_timer.setInterval(
            3000 if self.tray_painter.watch_tray_release(self._context_released)
            else 150)
        self._menu_release_timer.start()

    def _context_released(self):
        """The right button's release (or, without X11 forwarding, the
        end of the delay): open the pending menu."""
        self._menu_release_timer.stop()
        menu, self._pending_menu = self._pending_menu, None
        if menu is not None:
            popup_menu(menu)

    # ---------- URL list ----------

    def get_urls(self):
        """Configured URLs, in the configured order.
        No default: an empty configuration opens the configuration dialog."""
        return self.store.urls()

    def set_urls(self, urls):
        self.store.set_urls(urls)

    def open_config(self):
        draft = self.store.draft()      # discarded unless the dialog is accepted
        dlg = ConfigDialog(self.get_urls(), draft)
        if dlg.exec():
            # title, icon, geometry and zoom of removed URLs (and of the old
            # address of a rename) must go too: set_urls keeps the entries of
            # the listed URLs only — the dialog moves the window data of a
            # renamed URL to its new address
            self.store.adopt_sites(draft)
            self.set_urls(dlg.urls())
            self.rebuild_url_trays()
            self.refresh_window_title()
            for url, view in self.views.items():
                self.apply_window_icon(view, url)

    # ---------- window control ----------

    @staticmethod
    def default_geometry(view):
        """Center the window, one third of the desktop width/height."""
        screen = QApplication.primaryScreen().availableGeometry()
        w, h = screen.width() // 3, screen.height() // 3
        view.setGeometry(screen.x() + (screen.width() - w) // 2,
                         screen.y() + (screen.height() - h) // 2, w, h)

    def apply_geometry(self, view, url):
        """Use saved size/position: per URL first, then global, then centered."""
        if not settings_store.apply_geometry(view, self.store.geometry_for(url)):
            self.default_geometry(view)

    def apply_zoom(self, view, url):
        """Use saved zoom factor: per URL first, then global."""
        view.setZoomFactor(min(max(self.store.zoom_for(url), 0.25), 5.0))

    def open_url(self, url):
        view = self.view_for(url)
        # A page saved nowhere (the CLI's open of an arbitrary URL) leaves no
        # window record of its own: a site entry would read back as a
        # configured page on the next start (see remember_geometry).
        view.ephemeral = bool(url) and url not in self.all_urls()
        view.current_url = url
        self._last_view = view
        self.apply_geometry(view, url)
        self.apply_zoom(view, url)
        # load only when the window does not show this page yet, or the URL
        # is set to reload on open (the editor's checkbox, store reload_for:
        # pages set to stay keep their loaded state — no reload, no flicker,
        # and F5 reloads by hand on every page)
        load = view._loaded_url != url or self.store.reload_for(url)
        # custom title, else "WebTray" until the loading page's title
        # arrives; a page that stays loaded sends no titleChanged, so its
        # window takes the title the page has now
        view.setWindowTitle(self.custom_title(url)
                            or (not load and view.title()) or APP_TITLE)
        self.apply_window_icon(view, url)   # tray-quality icon for title bar/taskbar
        if load:
            view.load(QUrl(url))
            view._loaded_url = url
        view.show()
        view.raise_()
        view.activateWindow()
        x11_skip_taskbar(view)  # Qt's map rewrote _NET_WM_STATE
        x11_icon_name(view, view._xapp_icon_name)
        # right after show() muffin may not manage the window yet (its
        # PropertyNotify selection is not up), so re-apply once the
        # event loop has processed the map
        QTimer.singleShot(300, lambda v=view: x11_icon_name(v, v._xapp_icon_name))

    def toggle_url(self, url):
        view = self.views.get(url)
        if view is not None and view.isVisible():
            hide_window(view)
        else:
            self.open_url(url)

    def close_windows(self, url=None):
        """Hide windows like Ctrl+W: one URL's window (a URL without a
        window does nothing), or every visible one (the CLI's close
        without a URL). Hiding remembers geometry and zoom — the
        windows stay, logins included."""
        if url:
            view = self.views.get(url)
            if view is not None and view.isVisible():
                hide_window(view)
            return
        for view in self.views.values():
            if view.isVisible():
                hide_window(view)

    def toggle_last(self):
        """Show/hide the windows: any window visible hides them all, else
        the window opened last returns; with no page opened yet, show the
        first configured page — and with an empty configuration, open the
        configuration dialog."""
        if any(v.isVisible() for v in self.views.values()):
            self.close_windows()
        elif self._last_view is not None:
            self.open_url(self._last_view.current_url)
        else:
            urls = self.get_urls()
            if urls:
                self.open_url(urls[0])
            else:
                self.open_config()

    def match_url(self, url, host_only=False):
        """The configured URL a CLI argument means, so one page keeps one
        window: the exact one, else the configured URL of the same page
        written differently (the scheme's default port spelled out, the
        root as a bare "/"), and for a host typed without a scheme also
        the http:// page normalize() made an https:// URL of — compared
        as an http:// URL, so its default port is 80 there. What
        matches no configured page stays as it is: an ephemeral page."""
        urls = self.all_urls()
        if url in urls:
            return url
        candidates = [url]
        if host_only and url.startswith("https://"):
            candidates.append("http://" + url[len("https://"):])
        for candidate in candidates:
            key = page_key(candidate)
            for u in urls:
                if page_key(u) == key:
                    return u
        return url

    def handle_command(self, text):
        """One CLI command line from the single-instance socket
        (webtray open/close/toggle, see run_cli). The URL argument is
        normalized exactly like in the configuration dialog, so a command
        matches the tray's URL ("example.org" = "https://example.org"),
        and match_url maps it onto the configured URL of its page, so a
        page written differently (default port, bare "/", the host of an
        http page) reaches the window that shows it. "activate" and the
        legacy bare second start keep toggling the last page; unknown
        commands are ignored."""
        parts = text.strip().split(maxsplit=1)
        cmd = parts[0] if parts else ""
        raw = parts[1] if len(parts) > 1 else ""
        arg = ""
        if raw:
            # a host typed without scheme: normalize's "https://" is a guess
            arg = self.match_url(normalize(raw), host_only="://" not in raw)
        if cmd in ("", "activate"):
            self.toggle_last()
        elif cmd == "open" and arg:
            self.open_url(arg)
        elif cmd == "close":
            # hide like Ctrl+W: the URL's window, with no URL every
            # visible window (several pages live in their own windows)
            self.close_windows(arg)
        elif cmd == "toggle":
            self.toggle_url(arg) if arg else self.toggle_last()

    def save_all(self):
        """Save size/position and zoom at shutdown (globally and per URL)."""
        if self._last_view is not None:
            zoom = self._last_view.zoomFactor()
            self.store.save_window(self._last_view, zoom)
        for url, view in self.views.items():
            if not view.ephemeral:
                self.store.save_site_window(url, view, view.zoomFactor())
        self.tray_painter.close_hint()      # a hover note may be open

    # ---------- about ----------

    def show_about(self):
        about.show_about(self.store, self.engine_info)

    # ---------- autostart ----------

    def _autostart_action(self, menu):
        """Checkable "Start on login" entry; state refreshed when the menu opens."""
        act = menu.addAction("Start on login")
        act.setCheckable(True)
        act.setChecked(autostart_enabled())
        act.triggered.connect(lambda checked: self._set_autostart(checked))
        menu.aboutToShow.connect(lambda: act.setChecked(autostart_enabled()))
        return act

    def _set_autostart(self, enable):
        set_autostart(enable)
        self.store.set_autostart(enable)

    def _on_top_action(self, menu):
        """Checkable "Keep window on top" entry; every tray icon has one and
        the state is refreshed when the menu opens — so the entries of the
        other icons follow the one that was clicked."""
        act = menu.addAction("Keep window on top")
        act.setCheckable(True)
        act.setChecked(self.store.on_top())
        act.triggered.connect(lambda checked: self._set_on_top(checked))
        menu.aboutToShow.connect(lambda: act.setChecked(self.store.on_top()))
        return act

    def _set_on_top(self, enable):
        """The setting is shared, every page's window follows it."""
        self.store.set_on_top(enable)
        for view in self.views.values():
            view.set_on_top(enable)

    # ---------- one tray icon per URL ----------

    def make_url_tray(self, url):
        tray = QSystemTrayIcon(self.base_icon)
        view = self.views.get(url)       # a rebuild keeps the known page title
        tray.setToolTip(self.tray_tooltip(url, view.title() if view else ""))
        menu = QMenu()
        menu.addAction("Configure URLs...", self.open_config)
        menu.addAction(f"About {APP_TITLE}", self.show_about)
        menu.addSeparator()
        self._autostart_action(menu)
        self._on_top_action(menu)
        menu.addAction("Quit", self.app.quit)

        tray.activated.connect(
            lambda reason, m=menu, u=url: self._tray_activated(
                reason, m, lambda: self.toggle_url(u)))
        tray._menu = menu                # popup style: keep the reference
        tray.show()
        self.tray_painter.register(tray)
        self.apply_icon_for(tray, url)   # custom icon file, else favicon
        return tray

    # ---------- custom per-URL icon and title ----------
    #
    # Set in the configuration dialog's URL editor (config.py), stored per URL.

    def custom_icon_path(self, url):
        """Path of the user's icon file for this URL ('' if unset/gone)."""
        return self.store.icon_path(url)

    def apply_tray_icon(self, tray, icon):
        # a favicon can arrive after a rebuild deleted the tray it was for
        if not icon.isNull() and shiboken6.isValid(tray):
            tray.setIcon(icon)
            self.tray_painter.set_icon(tray, icon)

    def apply_icon_for(self, tray, url):
        """Tray icon = the custom file if set, else the site's favicon."""
        path = self.custom_icon_path(url)
        if path:
            icon = QIcon(path)
            if not icon.isNull():
                self.apply_tray_icon(tray, icon)
                return
        favicons.fetch(url, self.nam, self.cache_dir,
                       lambda icon, tray=tray: self.apply_tray_icon(tray, icon))

    def refresh_favicon(self, url):
        """Page refresh (F5 / Ctrl+R): the user asked for the page's
        current state — refetch its icons (force: a smaller new declared
        icon replaces the cached one) and update the tray. A custom icon
        file stays untouched."""
        if not url or url not in self.url_trays:
            return
        if self.custom_icon_path(url):
            return
        view = self.views.get(url)
        if view is not None:
            view._win_icon_source = ""
        # one fetch feeds both consumers: the tray and the window icon
        # (the force-refill of the cache delivers to both)
        favicons.fetch(url, self.nam, self.cache_dir,
                       lambda icon, u=url: (self._apply_favicon(u, icon),
                                            self._apply_window_favicon(u, icon)),
                       force=True)

    def _apply_favicon(self, url, icon):
        """Look the tray up by URL: rebuilds during the fetch give the
        (new) tray of this URL the fresh icon; gone URLs drop the result."""
        tray = self.url_trays.get(url)
        if tray is not None:
            self.apply_tray_icon(tray, icon)

    def apply_window_icon(self, view, url):
        """Window (and title bar / taskbar) icon = the tray icon's source:
        the custom file if set, else the cached favicon — the same
        multi-size QIcon as the window icon's _NET_WM_ICON (QtWebEngine's
        page icon is a single 16 px) and the file path for Cinnamon's
        XApp window icon (see x11_icon_name).

        Resets the icon source; a plain fetch (no force) sharpens the
        icon as the cache fills, exactly like the tray's."""
        view._win_icon_source = ""
        if not url:
            return
        path = self.custom_icon_path(url)
        if path:
            icon = QIcon(path)
            if not icon.isNull():
                view.setWindowIcon(icon)
                view._win_icon_source = "custom"
                self.set_xapp_icon(view, self.window_icon_file(view, icon, path))
                return
        favicons.fetch(url, self.nam, self.cache_dir,
                       lambda icon, u=url, v=view: self._apply_window_favicon(u, icon, v))

    def _apply_window_favicon(self, url, icon, view=None):
        """Cached favicon for the window of its page; from now on the
        page's own small icon (iconChanged) must not shrink it back."""
        view = view if view is not None else self.views.get(url)
        if view is not None and not shiboken6.isValid(view):
            return                  # the window closed during the fetch
        if view is not None and view.current_url == url and not icon.isNull():
            view.setWindowIcon(icon)
            view._win_icon_source = "fetched"
            self.set_xapp_icon(view, self.window_icon_file(
                view, icon, self.favicon_file(url)))

    def on_page_icon(self, view, icon):
        """The page's own favicon (iconChanged) for its window — a
        fallback only: the custom file and the cached favicon are larger
        and win over it, and once one of them is in, iconChanged yields."""
        if icon.isNull() or view._win_icon_source:
            return
        view.setWindowIcon(icon)
        self.set_xapp_icon(view, self.window_icon_file(view, icon))

    def set_xapp_icon(self, view, path):
        """Remember the path and push it to the panel (X11 only): the
        window-list of Cinnamon renders this file, the _NET_WM_ICON
        above covers the other panels."""
        view._xapp_icon_name = path
        x11_icon_name(view, path)

    def favicon_file(self, url):
        """The cache file behind a page's icon, largest raster first —
        Cinnamon renders an absolute path as a file icon (svg included).
        Keyed like the cache: host and port (favicons.icon_key)."""
        key = favicons.icon_key(url)
        for suffix in (".best.png", ".png", ".site.png", ".ico", ".svg"):
            path = os.path.join(self.cache_dir, key + suffix)
            if os.path.isfile(path):
                return path
        return ""

    def window_icon_file(self, view, icon, source=""):
        """The QIcon as a PNG path for the XApp protocol (x11_icon_name):
        Cinnamon's window-list renders SVG/ICO file paths unreliably
        (measured: an SVG path leaves the app icon showing) and caches
        file icons by path, so every icon is rendered at 96 px (the
        size a 2x panel asks for) and named xapp-<key>-<token>.png —
        key is the cache key host[:port] (a ':' is a legal filename),
        token is the source file's mtime, so a refreshed icon is a new
        path the panel loads fresh; the host's stale renders are dropped."""
        key = favicons.icon_key(view.current_url) or "page"
        try:
            token = str(int(os.path.getmtime(source))) if source else "0"
        except OSError:
            token = "0"
        path = os.path.join(self.cache_dir, f"xapp-{key}-{token}.png")
        if os.path.isfile(path):
            return path
        try:
            os.makedirs(self.cache_dir, exist_ok=True)
            pm = icon.pixmap(QSize(96, 96))
            if pm.isNull():
                return ""
            pm.save(path)
            for old in os.listdir(self.cache_dir):
                if old.startswith(f"xapp-{key}-") and old != os.path.basename(path):
                    try:
                        os.remove(os.path.join(self.cache_dir, old))
                    except OSError:
                        pass
        except Exception:
            return ""
        return path

    def custom_title(self, url):
        """User's display title for this URL ('' = the page's own title)."""
        return self.store.title(url)

    def tray_tooltip(self, url, page_title=""):
        """Tooltip of a URL tray: name and URL on one line, so hovering
        over the icon shows which page it opens. Name = the custom title,
        else the page's own title once it is known."""
        name = self.custom_title(url) or page_title
        return f"{name} — {url}" if name else url

    def refresh_window_title(self):
        """Window titles after a configuration change: every page's own
        window keeps its custom title if set, else the page's own title."""
        for view in self.views.values():
            view.setWindowTitle(self.custom_title(view.current_url)
                                or view.title() or APP_TITLE)

    def all_urls(self):
        """Configured URLs + drop-in URL files (configured wins on duplicates;
        the configuration dialog only ever lists the configured URLs)."""
        configured = self.get_urls()
        files = file_url_entries()
        self.file_urls = {u: p for u, p in files.items() if u not in configured}
        return configured + list(self.file_urls)

    def rebuild_url_trays(self):
        for tray in self.url_trays.values():
            tray.hide()
            tray.deleteLater()
        self.url_trays.clear()
        urls = self.all_urls()
        # windows of URLs that left the configuration close with them
        # (ephemeral CLI windows are not the configuration's to close)
        for url, view in list(self.views.items()):
            if not view.ephemeral and url not in urls:
                view.ephemeral = True       # its own data is gone, keep it so
                view.remember_geometry()
                view.hide()
                view.deleteLater()
                del self.views[url]
                if self._last_view is view:
                    self._last_view = None
        # the panel embeds every new icon left of the ones it knows
        # (Cinnamon), so create them in reverse: the list order then
        # reads left to right in the panel, like in the configuration
        for url in reversed(urls):
            self.url_trays[url] = self.make_url_tray(url)
        self.sync_main_tray()

    def sync_main_tray(self):
        """Show the generic app icon only while no URL is configured.

        Showing it makes the panel embed a fresh X window, so the native-pixel
        overlay has to be re-applied — without that repaint the panel shows
        Qt's upscaled raster (the small icon)."""
        if self.url_trays:
            self.main_tray.hide()
        else:
            self.main_tray.show()
        self.tray_painter.schedule()

    # ---------- drop-in URL files (urls dir, inotify) ----------

    def _on_watch_change(self, _path):
        self._sync_timer.start()

    def _sync_file_urls(self):
        """Rescan the urls dir: add trays for new URLs, drop trays of
        removed files (their windows close too), refresh the watches.

        New URLs rebuild all trays: the panel embeds a new icon left of
        the ones it knows, so adding only the new ones would put them in
        another order than the next start does (see rebuild_url_trays)."""
        os.makedirs(urls_dir(), exist_ok=True)
        urls = self.all_urls()
        for url in list(self.url_trays):
            if url not in urls:
                tray = self.url_trays.pop(url)
                tray.hide()
                tray.deleteLater()
                view = self.views.pop(url, None)
                if view is not None:
                    view.ephemeral = True   # its own data goes with the file
                    view.remember_geometry()
                    view.hide()
                    view.deleteLater()
                    if self._last_view is view:
                        self._last_view = None
        if any(url not in self.url_trays for url in urls):
            self.rebuild_url_trays()
        else:
            self.sync_main_tray()
        self.store.keep_file_sites(self.file_urls)
        self._register_watches()

    def _register_watches(self):
        """Watch the urls dir and every drop-in file in it — also those
        without a tray of their own (URL configured too, or none yet):
        an edit in place changes the file only, not the directory."""
        d = urls_dir()
        if d not in self.watcher.directories():
            self.watcher.addPath(d)
        desired = set(url_files())
        current = set(self.watcher.files())
        if current - desired:
            self.watcher.removePaths(sorted(current - desired))
        if desired - current:
            self.watcher.addPaths(sorted(desired - current))


def _workarea_struts(screen, full, dpr):
    """Panel insets of this screen in physical pixels (left, top, right,
    bottom) from the root window's _NET_WORKAREA, None where no X11
    workarea is published (Wayland, no python-xlib). Qt's own struts are
    unreliable: Qt 6.10.2 (2x, Cinnamon's 74 px panel) reports the inset
    as 74 in one process (physical) and as 36 in the next (logical);
    the root property is the authoritative physical value."""
    try:
        from Xlib import X, display
        d = display.Display()
        atom = d.intern_atom("_NET_WORKAREA", False)
        if not atom:
            return None
        prop = d.screen().root.get_full_property(atom, X.AnyPropertyType)
        d.close()
        if prop is None or prop.format != 32:
            return None
        v = [int(i) - (1 << 32) if int(i) >= (1 << 31) else int(i)
             for i in prop.value]
        x0 = int(full.left() * dpr)
        cx = x0 + int(full.width() * dpr) // 2
        wa = None
        for i in range(0, len(v) - 3, 4):
            if v[i] <= cx < v[i] + v[i + 2]:
                wa = v[i:i + 4]
                break
        if wa is None:
            return None
        # _NET_WORKAREA is per Xinerama screen in X11 pixels; this
        # QScreen's geometry in physical pixels is the full rect times dpr
        sx, sy = x0, int(full.top() * dpr)
        sw, sh = int(full.width() * dpr), int(full.height() * dpr)
        return (max(0, wa[0] - sx), max(0, wa[1] - sy),
                max(0, sx + sw - (wa[0] + wa[2])),
                max(0, sy + sh - (wa[1] + wa[3])))
    except Exception:
        return None


def available_area(screen):
    """availableGeometry() of the screen in logical pixels on every Qt
    version. The struts (the Cinnamon panel) reach Qt inconsistently:
    Qt 6.10 (2x, 74 px panel) reports 74 in some processes (physical,
    so the area starts twice the panel height below the edge) and the
    correct 36 in others; Qt 6.12+ is correct. Every inset is therefore
    compared with _NET_WORKAREA (the physical truth on X11): a Qt inset
    matching inset*dpr is logical and kept, one matching inset is
    physical and scaled back. Without X11 the old rule stands: Qt
    before 6.12 divides."""
    area = screen.availableGeometry()
    dpr = screen.devicePixelRatio()
    qt_version = tuple(int(v) for v in qVersion().split(".")[:2])
    if dpr <= 1:
        return area
    full = screen.geometry()
    struts = _workarea_struts(screen, full, dpr)

    def inset(qt, phys):
        if qt <= 0:
            return 0
        if struts is not None:
            if abs(qt * dpr - phys) <= 4:      # Qt reported it in logical px
                return qt
            if abs(qt - phys) <= 4:            # Qt reported it in physical px
                return int(round(phys / dpr))
            return qt
        return int(round(qt / dpr)) if qt_version < (6, 12) else qt

    left = inset(area.left() - full.left(), struts[0] if struts else 0)
    top = inset(area.top() - full.top(), struts[1] if struts else 0)
    right = inset(full.right() - area.right(), struts[2] if struts else 0)
    bottom = inset(full.bottom() - area.bottom(), struts[3] if struts else 0)
    # the reported area also reaches past the screen's far edge (6.10.2,
    # 2x: y 74 + height 1011 on a 1080 screen) — no negative insets
    return full.adjusted(left, top, -right, -bottom)


def popup_menu(menu):
    """Show a tray context menu unfolding into the screen: it opens below
    the panel when the click is in the screen's upper half and above it
    when the click is in the lower half, placed identically on every Qt
    version.

    Qt 6.10 reports the screen's strut (Cinnamon panel) in physical
    pixels (2x: 74 px -> 74 logical) and clamps popup menus to it, so the
    menu lands at twice the panel height. popup() at the panel edge is
    clamped there, move() is not: pop up, then move to the same target —
    which is a no-op on correct Qt versions.

    The click side decides, not the workarea: a Cinnamon panel is a
    compositor actor with no X11 strut window, and on HiDPI its bottom
    panel is published as a top inset (Qt 6.10.2, 2x: avail starts 64 px
    below the top edge, the bottom edge free) — a strut-based side check
    reads such a panel as a top one and unfolds the menu below the
    screen, out of reach. The right-click happens on the panel, so the
    cursor knows its side. The target is the menu's top-left corner:
    opening up puts its bottom edge at the cursor; x/y are clamped to
    the available area so an icon at a screen edge cannot push the menu
    off screen.
    """
    pos = QCursor.pos()
    screen = QApplication.screenAt(pos) or QApplication.primaryScreen()
    area = available_area(screen)
    full = screen.geometry()
    size = menu.sizeHint()
    if pos.y() > full.center().y():
        y = pos.y() - size.height()            # panel at the bottom: open up
    else:
        y = max(pos.y(), area.top())           # panel at the top: open down
    y = min(max(y, area.top()), area.bottom() + 1 - size.height())
    x = min(max(pos.x(), area.left()), area.right() + 1 - size.width())
    target = QPoint(x, y)
    menu.popup(target)
    menu.move(target)


class HoverHint(QFrame):
    """Hover note of an XEmbed tray icon: a frameless tooltip window with
    page name and URL next to the icon (the favicon is the tray icon
    itself, so the note does not repeat it). A plain window rather
    than a desktop notification — the notification server would list
    every hover in its history (notification applet, tray of the panel)."""

    MARGIN = 6      # logical px between icon and note

    def __init__(self):
        super().__init__(None, Qt.WindowType.ToolTip
                         | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFrameShape(QFrame.Shape.Box)
        # the desktop's tooltip colours, like the tooltip on SNI trays
        self.setPalette(QToolTip.palette())
        self.setAutoFillBackground(True)
        self.title = QLabel()
        font = self.title.font()
        font.setBold(True)
        self.title.setFont(font)
        self.url = QLabel()
        for label in (self.title, self.url):
            label.setTextFormat(Qt.TextFormat.PlainText)
        text = QVBoxLayout(self)
        text.setContentsMargins(8, 6, 8, 6)
        text.setSpacing(2)
        text.addWidget(self.title)
        text.addWidget(self.url)

    def show_for(self, title, url, anchor):
        """Show the note beside `anchor` (the tray icon in logical
        coordinates): below it on a top panel, above it otherwise,
        clamped to the screen's available area (available_area: Qt 6.10
    reports the panel strut in physical pixels)."""
        self.title.setText(title)
        self.url.setText(url)
        self.adjustSize()
        screen = (QGuiApplication.screenAt(anchor.center())
                  or QGuiApplication.primaryScreen())
        area = available_area(screen)
        size = self.sizeHint()
        x = anchor.center().x() - size.width() // 2
        if anchor.center().y() < screen.geometry().center().y():
            y = anchor.bottom() + 1 + self.MARGIN
        else:
            y = anchor.top() - self.MARGIN - size.height()
        x = max(area.left(), min(x, area.right() + 1 - size.width()))
        y = max(area.top(), min(y, area.bottom() + 1 - size.height()))
        self.move(x, y)
        self.show()
        self.raise_()


class TrayPixelPainter(QAbstractNativeEventFilter):
    """Paint tray icon pixels 1:1 into the tray's X window (X11/HiDPI).

    On XEmbed panels (measured on Cinnamon 2x with Qt 6.10.2 and 6.12)
    the tray content Qt draws is a 37 px raster upscaled to the 74 px
    window, so the logo's thin strokes read as a pixelated fringe. The
    compositor (muffin) uses the window pixmap for the panel icon, so
    writing the native-resolution icon pixels directly into the window
    yields 1:1 edges: the window's own icon size (74 px on Cinnamon 2x,
    22 px elsewhere) is requested from the QIcon and blitted as
    premultiplied BGRA via Xlib put_image.

    Qt repaints the upscaled raster on every Expose, so the overlay is
    re-applied after each Expose of a tray window (native event filter),
    after every resize the panel makes, and after icon changes. Non-X11
    sessions and missing python-xlib are detected and disable the overlay
    silently.
    """

    def __init__(self, app, base_icon):
        super().__init__()
        self.app = app
        self.base_icon = base_icon
        self.icons = {}          # id(tray) -> QIcon (favicon overrides)
        self.trays = []          # QSystemTrayIcon instances to map by toolTip
        self._display = None
        self._wins = {}          # X window id -> (toolTip, w, h, depth, x, y)
        self._sys_widgets = {}   # X window id -> QSystemTrayIconSys widget
        self._on_release = None  # armed context popup: run on right release
        self._pending = False
        self.enabled = True
        # hover tooltips: Cinnamon's legacy tray shows none for XEmbed icons,
        # so the forwarded XEMBED activate/deactivate messages drive a
        # hover note (HoverHint) with the URL instead
        self._xembed = None      # XEMBED atom id, -1 when it cannot be read
        self._xinput = None      # XInput2 major opcode, -1 when unavailable
        self._hint = None        # HoverHint, created on the first hover
        self._hover = None       # (name, title, url, wid) until shown
        self._hover_wid = None   # window being hovered, None = none
        self._hover_timer = QTimer()
        self._hover_timer.setSingleShot(True)
        self._hover_timer.setInterval(700)
        self._hover_timer.timeout.connect(self._show_hover)
        # Cinnamon forwards neither XEMBED messages nor pointer crossings
        # to Qt, so the pointer position is polled against the icon
        # rectangles as the one path that every panel guarantees; the
        # short interval is what hides a hint right after leaving
        self._poll_timer = QTimer()
        self._poll_timer.setInterval(150)
        self._poll_timer.timeout.connect(self._poll_hover)

    # ---------- public ----------

    def start(self):
        self.app.installNativeEventFilter(self)
        # paint as soon as the panel has embedded the tray windows, then catch
        # the slow embeds: an early pass is what keeps the icon from visibly
        # switching from Qt's upscaled raster to the 1:1 pixels
        for delay in (0, 300, 1500):
            QTimer.singleShot(delay, self._repaint)
        self._poll_timer.start()

    def register(self, tray):
        self.trays.append(tray)
        self.schedule()

    def set_icon(self, tray, icon):
        self.icons[id(tray)] = icon
        self.schedule()

    def watch_tray_release(self, callback):
        """Run callback on the next right button release over a tray
        icon: the context menu popup waits for it (Qt reports the
        right click on the press — popping up then makes the menu grab
        the pointer, and the release activates the item under the
        cursor). True when watching — X11 with embedded tray windows (their
        clicks pass the native event filter, as plain ButtonRelease
        events (Cinnamon) or XInput2 ones (MATE, XFCE)); False
        when there is nothing to watch (Wayland, no python-xlib, no
        windows yet): the caller falls back to a delay."""
        if not self.enabled or not self._wins:
            return False
        self._on_release = callback
        return True

    def schedule(self):
        if self.enabled and not self._pending:
            self._pending = True
            QTimer.singleShot(0, self._run)

    # ---------- X11 plumbing ----------

    def _open_display(self):
        if self._display is None:
            from Xlib import display
            self._display = display.Display()
        return self._display

    def _find_windows(self):
        """Tray X windows of this process: Qt backs every XEmbed tray icon
        with a top-level QSystemTrayIconSys widget whose winId() is the
        embedded X window and whose toolTip() mirrors the tray's. The
        X window name is empty, so it cannot identify the tray."""
        d = self._open_display()
        found = {}
        widgets = {}
        for widget in self.app.topLevelWidgets():
            if widget.metaObject().className() != "QSystemTrayIconSys":
                continue
            wid = int(widget.winId())
            try:
                win = d.create_resource_object("window", wid)
                g = win.get_geometry()
            except Exception:
                continue
            if 8 <= g.width <= 256 and g.width == g.height:
                # the window's root origin for the hover polling: the
                # reply maps root's origin into window coordinates, so
                # the origin in root coordinates is its negative
                try:
                    r = win.translate_coords(d.screen().root, 0, 0)
                    x, y = -r.x, -r.y
                except Exception:
                    x, y = 0, 0
                found[wid] = (widget.toolTip(), g.width, g.height, g.depth,
                              x, y)
                widgets[wid] = widget
        self._wins = found
        self._sys_widgets = widgets
        return found

    def _live_trays(self):
        """Registered trays whose C++ object still exists (rebuilt URL
        trays are deleteLater()'d)."""
        self.trays = [t for t in self.trays if shiboken6.isValid(t)]
        return self.trays

    def _icon_for(self, name, taken):
        """Icon of the first not yet painted tray with this tooltip
        (two pages may share a title)."""
        for tray in self._live_trays():
            if id(tray) not in taken and tray.toolTip() == name:
                taken.add(id(tray))
                return self.icons.get(id(tray), self.base_icon)
        return self.base_icon

    def _run(self):
        self._pending = False
        self._repaint()

    def _repaint(self):
        if not self.enabled:
            return
        dbg = os.environ.get("WEBTRAY_DEBUG")
        try:
            from Xlib import X
            wins = self._find_windows()
            d = self._display
        except Exception:
            self.enabled = False     # no X11 (Wayland) / no python-xlib
            return
        if dbg:
            print("tray overlay: windows", {hex(k): v for k, v in wins.items()},
                  file=sys.stderr, flush=True)
        taken = set()
        for wid, (name, w, h, depth, _x, _y) in wins.items():
            try:
                # w x h are device pixels: dpr 1.0, else Qt 6 multiplies
                # by the app's dpr (148 px at 2x) and the size check skips
                pm = self._icon_for(name, taken).pixmap(QSize(w, h), 1.0)
                if dbg:
                    print(f"tray overlay: {hex(wid)} req {w}x{h} "
                          f"pm {pm.width()}x{pm.height()}@{pm.devicePixelRatio()} "
                          f"null {pm.isNull()}", file=sys.stderr, flush=True)
                if pm.isNull() or pm.width() != w:
                    continue
                img = pm.toImage().convertToFormat(
                    QImage.Format.Format_ARGB32_Premultiplied)
                data = bytes(img.constBits())
                bpl = img.bytesPerLine()
                if bpl != w * 4:
                    data = b"".join(data[i * bpl:i * bpl + w * 4]
                                    for i in range(h))
                # resource object of the high-level Display — a bare
                # drawable.Drawable(d, …) lacks allocate_resource_id, so
                # create_gc() raised and the overlay never painted
                win = d.create_resource_object("window", wid)
                gc = win.create_gc()
                try:
                    win.put_image(gc, 0, 0, w, h, X.ZPixmap, depth, 0, data)
                finally:
                    gc.free()       # python-xlib never frees it on its own
                if dbg:
                    print(f"tray overlay: painted {hex(wid)} {w}x{h} "
                          f"depth {depth} name {name!r}",
                          file=sys.stderr, flush=True)
            except Exception as e:
                if dbg:
                    print(f"tray overlay: {hex(wid)} failed: {e!r}",
                          file=sys.stderr, flush=True)
        try:
            d.flush()
        except Exception:
            self.enabled = False

    # ---------- Qt hooks ----------

    def nativeEventFilter(self, event_type, message):
        """Re-apply the overlay when the panel resizes a tray window
        (ConfigureNotify) or Qt repaints it (Expose).

        The panel first embeds the window at the panel's base size (44 px on
        Cinnamon 2x) and only a moment later grows it to the real icon size
        (74 px); that resize is a ConfigureNotify. Without a repaint at the
        new size the panel scales the old pixels, i.e. the icon stays in the
        small resolution.

        X protocol events are 32 bytes; the code is the first byte and the
        window id sits at bytes 4..8. `message` is a void pointer — PySide6
        hands it over as shiboken's VoidPtr, whose int() is the address.
        """
        if self.enabled and b"xcb" in bytes(event_type):
            try:
                import ctypes
                addr = int(message)
                if not addr:
                    return (False, 0)
                b = bytes((ctypes.c_ubyte * 16).from_address(addr))
                code = b[0] & 0x7F
                if code in (12, 22):            # 12 = Expose, 22 = ConfigureNotify
                    if int.from_bytes(b[4:8], "little") in self._wins:
                        self.schedule()
                elif code in (9, 10):           # 9 = EnterNotify, 10 = LeaveNotify
                    # Cinnamon's tray actor forwards the real pointer
                    # enter/leave of the icon to the embedded window; Qt
                    # ignores the crossings, the window id is at 12..16
                    wid = int.from_bytes(b[12:16], "little")
                    if wid in self._wins:
                        if code == 9:
                            self._arm_hover(self._wins[wid][0], wid)
                        else:
                            self._cancel_hover()
                elif code == 5:              # 5 = ButtonRelease: on
                    # Cinnamon the icon is a real window in the panel's
                    # hierarchy and the click arrives as a real X event
                    # (the button is the event's detail byte, the window
                    # sits at 12..16 like in the crossings above)
                    if b[1] == 3 and int.from_bytes(b[12:16], "little") in self._wins:
                        cb, self._on_release = self._on_release, None
                        if cb is not None:
                            cb()
                elif code == 35:                # 35 = GenericEvent (XInput2)
                    self._xinput_event(
                        bytes((ctypes.c_ubyte * 32).from_address(addr)))
                elif code == 33:                # ClientMessage (XEMBED hover)
                    self._xembed_message(
                        bytes((ctypes.c_ubyte * 32).from_address(addr)))
            except Exception:
                pass
        return (False, 0)

    def _xinput_opcode(self):
        """Major opcode of the X Input extension: generic events of all
        extensions share one event code, this tells them apart."""
        if self._xinput is None:
            try:
                ext = self._open_display().query_extension("XInputExtension")
                self._xinput = ext.major_opcode if ext.present else -1
            except Exception:
                self._xinput = -1
        return self._xinput

    def _xinput_event(self, b):
        """Right button release over a tray icon on panels that embed the
        real icon window (MATE, XFCE): Qt selects XInput2 pointer events
        for its windows, so the X server sends the click as one of those
        instead of the core ButtonRelease Cinnamon forwards.

        xcb_input_button_release_event_t: extension opcode at byte 1,
        event type 8..10 (5 = ButtonRelease), button 16..20, window
        24..28. It arrives once per device (slave and master pointer);
        the first one takes the callback, the second finds none."""
        if (int.from_bytes(b[8:10], "little") != 5
                or b[1] != self._xinput_opcode()
                or int.from_bytes(b[16:20], "little") != 3
                or int.from_bytes(b[24:28], "little") not in self._wins):
            return
        cb, self._on_release = self._on_release, None
        if cb is not None:
            cb()

    # ---------- hover tooltips ----------

    def _xembed_atom(self):
        """Id of the _XEMBED atom (the XEmbed protocol messages carry it)."""
        if self._xembed is None:
            try:
                self._xembed = int(self._open_display().intern_atom("_XEMBED", False))
            except Exception:
                self._xembed = -1
        return self._xembed

    def _xembed_message(self, b):
        """Panels implementing XEMBED's "notify on click" (GNOME family)
        send WINDOW_ACTIVATE = 2 / WINDOW_DEACTIVATE = 1 messages;
        Cinnamon forwards pointer crossings instead (nativeEventFilter).
        Qt ignores both and Cinnamon shows no tooltip for XEmbed icons,
        so a short delay after enter ends in a hover note with the name
        and the URL of the page; leaving cancels it.

        xcb_client_message_event_t: format at byte 1, window 4..8, type
        atom 8..12, data32[1] (the XEMBED opcode) 16..20."""
        atom = self._xembed_atom()
        if atom < 0 or b[1] != 32:
            return
        if int.from_bytes(b[8:12], "little") != atom:
            return
        wid = int.from_bytes(b[4:8], "little")
        entry = self._wins.get(wid)
        if entry is None:
            return
        opcode = int.from_bytes(b[16:20], "little")
        if opcode == 2:
            self._arm_hover(entry[0], wid)
        elif opcode == 1:
            self._cancel_hover()

    def _current_tooltip(self, wid, cached):
        """Tooltip of the tray window as of now: the cached one in _wins
        dates from the last repaint, and the page title arriving later
        changes it (on_title) without a repaint, so the note would show
        the bare URL instead of the page name."""
        widget = self._sys_widgets.get(wid)
        if widget is not None and shiboken6.isValid(widget):
            return widget.toolTip()
        return cached

    def _arm_hover(self, name, wid):
        """Arm the hover note of the hovered icon; the app's own icon
        has no URL, so an armed note is cancelled."""
        name = self._current_tooltip(wid, name)
        if name == APP_TITLE:
            self._cancel_hover()
            return
        title, _, url = name.rpartition(" — ")
        self._hover = (name, title or APP_TITLE, url or name, wid)
        self._hover_timer.start()

    def _poll_hover(self):
        """Pointer position poll. Cinnamon forwards neither XEMBED
        activate messages nor pointer crossings of the embedded icon to
        Qt (measured on this desktop), so the pointer's root position is
        checked against the icon rectangles: entering one arms the
        hover note, leaving cancels it. The rectangles are cached by
        _find_windows and refreshed with every repaint, so a poll is a
        single round trip — fast enough to vanish right after leaving."""
        if not self.enabled or not self._wins:
            return
        try:
            d = self._open_display()
            pos = d.screen().root.query_pointer()
            hit = None
            for wid, entry in self._wins.items():
                w, h, x0, y0 = entry[1], entry[2], entry[4], entry[5]
                if x0 <= pos.root_x < x0 + w and y0 <= pos.root_y < y0 + h:
                    hit = wid
                    break
        except Exception:
            self._poll_timer.stop()
            return
        if hit == self._hover_wid:
            return
        self._hover_wid = hit
        if hit is None:
            self._cancel_hover()
        else:
            self._arm_hover(self._wins[hit][0], hit)

    def _cancel_hover(self):
        self._hover = None
        self._hover_timer.stop()
        self.close_hint()

    def close_hint(self):
        """Hide the hover note: the pointer left the icon or the app is
        about to quit."""
        if self._hint is not None and self._hint.isVisible():
            self._hint.hide()
            if os.environ.get("WEBTRAY_DEBUG"):
                print(f"tray hover {time.monotonic():.3f}: hide",
                      file=sys.stderr, flush=True)

    def _show_hover(self):
        """Show page name and URL of the hovered tray icon. The
        XEmbed ShowMessage protocol needs support of the panel and Qt's
        D-Bus tray is not compiled into this PySide6, so the note is an
        own tooltip window (HoverHint) — no desktop notification, which
        the notification server would also keep in its history. It stays
        while the pointer is on the icon; leaving hides it (close_hint)."""
        if not self._hover:
            return
        name, title, url, wid = self._hover
        self._hover = None
        current = self._current_tooltip(wid, name)
        if current != name:          # title arrived while the note was armed
            name = current
            title, _, url = name.rpartition(" — ")
            title, url = title or APP_TITLE, url or name
        if self._hint is None:
            self._hint = HoverHint()
        self._hint.show_for(title, url, self._anchor(wid))
        if os.environ.get("WEBTRAY_DEBUG"):
            print(f"tray hover {time.monotonic():.3f}: show "
                  f"{title!r} {url!r}", file=sys.stderr, flush=True)

    def _anchor(self, wid):
        """Rectangle of the tray icon in Qt's logical coordinates: the
        cached X geometry is in device pixels. Without one (window gone)
        a small square at the pointer stands in."""
        entry = self._wins.get(wid)
        if entry is None:
            pos = QCursor.pos()
            return QRect(pos.x() - 8, pos.y() - 8, 16, 16)
        _name, w, h, _depth, x, y = entry
        screen = (QGuiApplication.screenAt(QCursor.pos())
                  or QGuiApplication.primaryScreen())
        dpr = screen.devicePixelRatio() or 1.0
        return QRect(round(x / dpr), round(y / dpr),
                     max(1, round(w / dpr)), max(1, round(h / dpr)))

LOCAL_SOCKET_NAME = f"webtray-{os.getuid()}"

CLI_COMMANDS = ("open", "close", "toggle")


def run_cli(argv):
    """`webtray open <url>` / `close [url]` / `toggle [url]`: hand one
    command line to the running instance over the single-instance socket
    and exit — this process opens no window and starts no engine.
    Exit codes: 0 delivered, 1 no instance running, 2 usage."""
    cmd = argv[1]
    args = argv[2:]
    # an empty argument (a script's unset variable) is no URL: without it
    # "close" would mean every window
    if ((cmd == "open" and not args) or len(args) > 1
            or any(not arg.strip() for arg in args)):
        print(f"usage: webtray {cmd} [url]", file=sys.stderr)
        return 2
    line = f"{cmd} {args[0]}" if args else cmd
    app = QCoreApplication(argv)          # QLocalSocket needs a core app
    sock = QLocalSocket(app)
    sock.connectToServer(LOCAL_SOCKET_NAME)
    if not sock.waitForConnected(300):
        print("webtray is not running", file=sys.stderr)
        return 1
    sock.write(line.encode("utf-8"))
    sock.waitForBytesWritten(300)
    sock.disconnectFromServer()           # the server parses on disconnect
    return 0


def system_font():
    """UI font from the desktop's interface settings (gsettings: Cinnamon,
    GNOME) incl. text scaling — Qt's generic X11 default font does not
    follow these, which makes menus/dialogs look off the system style."""
    for schema in ("org.cinnamon.desktop.interface", "org.gnome.desktop.interface"):
        try:
            raw = subprocess.run(
                ["gsettings", "get", schema, "font-name"],
                capture_output=True, text=True, timeout=5).stdout
        except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
            continue
        name = raw.strip().strip("'").strip()
        if not name:
            continue
        # "Sans 11" style (Pango font names): the trailing number is points,
        # with "px" behind it pixels (Qt6 fromString no longer parses it)
        m = re.fullmatch(r"(.+?)\s+(\d+(?:[.,]\d+)?)(px)?", name)
        font = QFont(m.group(1) if m else name)
        if m:
            size = float(m.group(2).replace(",", "."))
            if m.group(3):
                font.setPixelSize(max(1, round(size)))
            else:
                font.setPointSizeF(size)
        try:
            raw = subprocess.run(
                ["gsettings", "get", schema, "text-scaling-factor"],
                capture_output=True, text=True, timeout=5).stdout
            scale = float(raw.strip().strip("'"))
        except (FileNotFoundError, OSError, subprocess.TimeoutExpired, ValueError):
            scale = 1.0
        # the desktop scales points only, a size in pixels is absolute
        if font.pointSizeF() > 0 and scale != 1.0:
            font.setPointSizeF(font.pointSizeF() * scale)
        return font
    return None


def install_signal_handlers(app):
    """Ctrl+C (SIGINT) and SIGTERM end the app cleanly, geometry and zoom
    saved by the aboutToQuit handler.

    Python's default SIGINT raises KeyboardInterrupt in whatever Python
    code runs when the signal arrives — inside the tray painter's
    nativeEventFilter that prints a traceback and the event loop keeps
    running. Here the handler only writes one byte to a self-pipe; the
    QSocketNotifier wakes the Qt loop and quits it. Windows has its own
    console signal handling — left at the Python default."""
    if sys.platform == "win32":
        return
    import signal
    read_fd, write_fd = os.pipe()
    os.set_blocking(write_fd, False)

    def wake(*_args):
        try:
            os.write(write_fd, b"x")
        except OSError:
            pass

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, wake)
    # The Python handler runs only when the interpreter executes its next
    # bytecode — an idle Qt loop runs in C and may never get there. The C
    # trampoline of set_wakeup_fd writes to the pipe straight from the
    # signal, so the QSocketNotifier wakes the Qt loop immediately.
    signal.set_wakeup_fd(write_fd)
    notifier = QSocketNotifier(read_fd, QSocketNotifier.Type.Read)
    notifier.activated.connect(app.quit)
    app._signal_watch = (notifier, read_fd, write_fd)     # keep alive


def quiet_web_engine():
    """Keep the browser engine's own log lines off the console: Chromium
    prints its errors and warnings ("[pid:tid:…:ERROR:file.cc(n)] …")
    straight to stderr, Qt WebEngine adds its qt.webengine* categories.
    Both are read once at startup, so this runs before QApplication.
    WEBTRAY_DEBUG keeps everything, and values the user exported win."""
    if os.environ.get("WEBTRAY_DEBUG"):
        return
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    if "--log-level" not in flags:
        # 3 = FATAL: only the messages that end the process remain
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (flags + " --log-level=3").strip()
    os.environ.setdefault("QT_LOGGING_RULES", "qt.webengine*=false")


def main():
    if glcheck.GL_PROBE_FLAG in sys.argv[1:]:
        return glcheck.probe_main()
    # CLI control of a running instance first: it opens no window, probes
    # no GL and starts no engine — send the command and exit.
    if len(sys.argv) > 1 and sys.argv[1] in CLI_COMMANDS:
        return run_cli(sys.argv)
    quiet_web_engine()
    # Rendering mode first: QApplication reads the variables the probe
    # may set, and QtWebEngine aborts (not raises) on a GL-less session.
    glcheck.ensure_working_gl()
    app = QApplication(sys.argv)

    # Single instance first: a second start (postinst + autostart + manual)
    # asks the running instance to show its window and exits — before this
    # process registers anything with the session.
    probe = QLocalSocket()
    probe.connectToServer(LOCAL_SOCKET_NAME)
    if probe.waitForConnected(200):
        probe.write(b"activate")
        probe.waitForBytesWritten(200)
        probe.disconnectFromServer()
        return 0

    app.setApplicationName(APP_NAME)
    # no applicationDisplayName on purpose: Qt appends " — <display name>"
    # to every top-level window title, and the window title is meant to
    # show exactly "WebTray", the page's title, or the URL's custom title
    if app.platformName().startswith("wayland"):
        # Wayland: the desktop file name is the app ID, used by the portal and
        # for the panel icon; on X11 the platform plugin registers the ID
        # itself, and a second registration fails as "already associated"
        app.setDesktopFileName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)    # the app keeps living in the tray

    font = system_font()
    if font is not None:
        app.setFont(font)

    server = QLocalServer(app)
    server.removeServer(LOCAL_SOCKET_NAME)  # drop stale socket of a crash
    tray = {}                                # late-bound: created below
    if server.listen(LOCAL_SOCKET_NAME):
        def dispatch(data):
            t = tray.get("tray")
            if t is not None:
                t.handle_command(data.decode("utf-8", "replace"))

        def on_connection():
            # PySide6 has no QLocalServer.nextConnection() (Qt 6.3 C++ API);
            # drain the pending sockets (hasPendingConnections/nextPendingConnection).
            # A command can arrive in several reads, so collect it and parse
            # when the client is gone: clients disconnect right after sending,
            # and the guard closes a client that keeps the socket open, so
            # disconnected always fires.
            while server.hasPendingConnections():
                conn = server.nextPendingConnection()
                if conn is None:
                    continue
                buf = bytearray()

                def on_ready(c=conn, b=buf):
                    b.extend(bytes(c.readAll()))

                def on_done(c=conn, b=buf):
                    dispatch(bytes(b))
                    c.deleteLater()

                conn.readyRead.connect(on_ready)
                conn.disconnected.connect(on_done)
                guard = QTimer(conn)
                guard.setSingleShot(True)
                guard.setInterval(500)
                guard.timeout.connect(conn.close)
                guard.start()
        server.newConnection.connect(on_connection)

    tray["tray"] = WebTray(app)
    install_signal_handlers(app)
    return app.exec()
