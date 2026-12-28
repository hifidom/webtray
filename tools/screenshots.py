#!/usr/bin/env python3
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

"""Take the screenshots of the documentation again (docs/images).

    python3 tools/screenshots.py                     all
    python3 tools/screenshots.py --only menu,hover   only these

WebTray runs on a virtual X display with its own window manager and panel,
a temporary home directory and demo pages (tools/screenshots/demo: a picture
of the hifidom music server with its demo library, and the icon of DSC8 Control),
so neither the desktop nor the settings of the user appear in a picture.
Their addresses on 127.0.0.1 are answered by a server of this script on a port
of its own; programs really running there are not contacted.

Needs Xvfb, openbox, tint2, picom, hsetroot, xdotool and ImageMagick,
plus Python with PySide6 (6.8 or newer), python-xlib and Pillow:

    sudo apt install xvfb openbox tint2 picom hsetroot xdotool \\
        imagemagick fonts-inter
"""

import argparse
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools" / "screenshots"
DEMO = TOOLS / "demo"
OUT = ROOT / "docs" / "images"
WIDTH, HEIGHT, PANEL = 1280, 860, 44

SHOTS = ("desktop", "hover", "menu", "first-start", "configure", "editor", "about")
PAGES = {    # demo page: address, title, icon file
    "music": ("http://127.0.0.1:8888", "Music Server", "music.svg"),
    "dsc8": ("http://127.0.0.1", "DSC8 Control", "favicon-dsc8.svg"),    # tray icon only
}
WINDOWS = {
    "music": {"x": 140, "y": 84, "width": 1000, "height": 625},
}
WALL = ("#dfe8f3", "#9fb8d6")
COLORS = {"panel": "#f4f6f9", "text": "#1f2733", "title": "#e9edf2",
          "dim": "#8a94a3", "line": "#c3cad4"}

OPENBOX_THEME = """\
border.width: 1
padding.width: 8
padding.height: 6
window.active.border.color: {line}
window.inactive.border.color: {line}
window.active.title.bg: flat solid
window.active.title.bg.color: {title}
window.inactive.title.bg: flat solid
window.inactive.title.bg.color: {title}
window.active.label.bg: parentrelative
window.inactive.label.bg: parentrelative
window.active.label.text.color: {text}
window.inactive.label.text.color: {dim}
window.active.button.*.bg: parentrelative
window.inactive.button.*.bg: parentrelative
window.active.button.*.image.color: {text}
window.inactive.button.*.image.color: {dim}
window.handle.width: 0
window.client.padding.width: 0
window.client.padding.height: 0
window.label.text.justify: center
"""

OPENBOX_RC = """\
<?xml version="1.0"?>
<openbox_config xmlns="http://openbox.org/3.4/rc">
<theme><name>Shots</name><titleLayout>NLMC</titleLayout><keepBorder>yes</keepBorder>
<font place="ActiveWindow"><name>Inter</name><size>10</size><weight>bold</weight></font>
<font place="InactiveWindow"><name>Inter</name><size>10</size></font></theme>
<placement><policy>Smart</policy><center>yes</center></placement>
<desktops><number>1</number></desktops>
</openbox_config>
"""

TINT2_RC = """\
rounded = 0
border_width = 0
background_color = {panel} 100

panel_items = FSC
panel_size = 100% {height}
panel_position = bottom center horizontal
panel_padding = 0 0 4
panel_background_id = 1
wm_menu = 0
strut_policy = follow_size
systray_padding = 0 0 12
systray_sort = right2left
systray_icon_size = 24
time1_format = Wednesday 6 May   10:24
time1_font = Inter Medium 11
clock_padding = 16 0
clock_font_color = {text} 100
"""


class DemoServer:
    """Answers the addresses in PAGES from the demo folder, as a proxy (the
    favicon requests of WebTray) and directly (the web engine, see rules)."""

    def __init__(self):
        hosts = {urlsplit(url).netloc: page for page, (url, *_) in PAGES.items()}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                page = hosts.get(self.headers.get("Host", "").removesuffix(":80"))
                files = {"/": (f"{page}.html", "text/html; charset=utf-8"),
                         "/icon.svg": (PAGES[page][2] if page else "", "image/svg+xml"),
                         "/page.webp": (f"{page}.webp", "image/webp")}
                path = urlsplit(self.path).path or "/"
                if path not in files or not (DEMO / files[path][0]).is_file():
                    self.send_error(404)
                    return
                name, kind = files[path]
                body = (DEMO / name).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_CONNECT(self):
                self.send_error(502)

            def log_message(self, *_args):
                pass

        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.http.server_address[1]
        # Chromium never sends loopback addresses to a proxy
        self.rules = ",".join(
            f"MAP 127.0.0.1:{urlsplit(url).port or 80} 127.0.0.1:{self.port}"
            for url, *_ in PAGES.values())
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


class Desktop:
    """One virtual desktop with WebTray running on it."""

    def __init__(self, server, work, sites):
        self.home = Path(tempfile.mkdtemp(dir=work))
        self.procs = []
        read_fd, write_fd = os.pipe()
        self.start(["Xvfb", "-displayfd", str(write_fd), "-screen", "0",
                    f"{WIDTH}x{HEIGHT}x24", "-nolisten", "tcp"],
                   env=os.environ, pass_fds=(write_fd,))
        os.close(write_fd)
        with os.fdopen(read_fd) as pipe:
            display = pipe.readline().strip()
        keep = ("PATH", "LANG", "PYTHONPATH", "VIRTUAL_ENV")
        self.env = {k: os.environ[k] for k in keep if k in os.environ}
        self.env.update(
            DISPLAY=f":{display}", HOME=str(self.home), TMPDIR=str(self.home),
            XDG_CONFIG_HOME=str(self.home / ".config"),
            XDG_CACHE_HOME=str(self.home / ".cache"),
            XDG_DATA_HOME=str(self.home / ".local/share"),
            XDG_RUNTIME_DIR=str(self.home), QT_QPA_PLATFORM="xcb",
            DBUS_SESSION_BUS_ADDRESS="disabled:", WEBTRAY_GL="software",
            QTWEBENGINE_DISABLE_SANDBOX="1",       # only the demo pages load
            QTWEBENGINE_CHROMIUM_FLAGS=(
                f'--disable-gpu --host-resolver-rules="{server.rules}" '
                "--blink-settings=preferredColorScheme=1"),
            SHOTS_PORT=str(server.port))
        self.env["PYTHONPATH"] = os.pathsep.join(
            filter(None, [str(ROOT / "src"), self.env.get("PYTHONPATH")]))
        self.write(".themes/Shots/openbox-3/themerc", OPENBOX_THEME.format(**COLORS))
        rc = self.write("openbox.xml", OPENBOX_RC)
        tint = self.write("tint2rc", TINT2_RC.format(height=PANEL, **COLORS))
        self.write(".config/webtray/webtray.json", json.dumps(
            {"version": 2, "autostart": True, "sites": sites(self.home)}))
        for *_, icon in PAGES.values():
            shutil.copy(DEMO / icon, self.home)

        top, bottom = WALL
        self.run("hsetroot", "-add", top, "-add", bottom, "-gradient", "0")
        self.start(["openbox", "--config-file", rc])
        self.start(["picom", "--backend", "xrender", "--shadow", "--shadow-radius", "14",
                    "--shadow-opacity", "0.35", "--shadow-offset-x", "-14",
                    "--shadow-offset-y", "-8", "--config", "/dev/null",
                    "--shadow-exclude", "class_g = 'Tint2'"])
        self.start(["tint2", "-c", tint])
        time.sleep(1.5)
        self.start([sys.executable, str(TOOLS / "launch.py")])
        self.park()
        time.sleep(5)

    def write(self, name, text):
        path = self.home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return str(path)

    def start(self, args, env=None, **kwargs):
        self.procs.append(subprocess.Popen(
            args, env=env or self.env, stdout=subprocess.DEVNULL,
            stderr=None if os.environ.get("WEBTRAY_DEBUG") else subprocess.DEVNULL,
            **kwargs))

    def run(self, *args):
        return subprocess.run(args, env=self.env, check=True, capture_output=True,
                              text=True, timeout=20).stdout

    def close(self):
        for proc in reversed(self.procs):
            proc.terminate()
        for proc in self.procs:
            proc.wait(timeout=20)

    def window(self, name):
        """x, y, width, height of the visible window with this title."""
        out = self.run("xdotool", "search", "--onlyvisible", "--name", name)
        return self.geometry(out.split()[-1])

    def geometry(self, window):
        out = self.run("xdotool", "getwindowgeometry", "--shell", window)
        geo = dict(line.split("=") for line in out.split())
        return tuple(int(geo[k]) for k in ("X", "Y", "WIDTH", "HEIGHT"))

    def pointer(self, x, y, *action):
        self.run("xdotool", "mousemove", str(x), str(y), *action)

    def park(self):
        self.pointer(WIDTH // 2, 4)

    def tray(self, page=None):
        """Center of a page's tray icon, or of the app's own icon. The icon
        windows have no telling names; they stand in the configured order."""
        icons = []
        out = self.run("xdotool", "search", "--onlyvisible", "--class", "webtray")
        for window in out.split():
            x, y, w, h = self.geometry(window)
            if y >= HEIGHT - PANEL:
                icons.append((x + w // 2, y + h // 2))
        return sorted(icons)[list(PAGES).index(page) if page else 0]

    def menu(self):
        """The open tray menu: WebTray's largest window at this moment."""
        out = self.run("xdotool", "search", "--onlyvisible", "--class", "webtray")
        return max(map(self.geometry, out.split()), key=lambda g: g[2] * g[3])

    def click_tray(self, name, button=1):
        self.pointer(*self.tray(name), "sleep", "0.2", "mousedown", str(button),
                     "sleep", "0.1", "mouseup", str(button))    # held like a real click
        time.sleep(1.5)

    def shoot(self, name, box=(0, 0, WIDTH, HEIGHT)):
        png = self.home / "shot.png"
        self.run("import", "-window", "root", str(png))
        target = OUT / f"{name}.webp"
        Image.open(png).convert("RGB").crop(box).save(target, quality=90, method=6)
        print(target.relative_to(ROOT))

    def around(self, title, margin=40):
        """Box around a dialog and its title bar, with some desktop."""
        x, y, w, h = self.window(title)
        return (max(0, x - margin), max(0, y - 30 - margin),
                min(WIDTH, x + w + margin), min(HEIGHT - PANEL, y + h + margin))


def demo_sites(home):
    """The demo pages as webtray.json has them, each with title and icon."""
    return [{"url": url, "title": title, "icon": str(home / icon),
             **WINDOWS.get(page, {})}
            for page, (url, title, icon) in PAGES.items()]


CORNER = (WIDTH - 560, HEIGHT - 300, WIDTH, HEIGHT)    # tray end of the panel


def take(only, server, work):
    if "first-start" in only:
        desk = Desktop(server, work, lambda _home: [])
        try:
            desk.click_tray(None)
            desk.park()
            time.sleep(1)
            desk.shoot("first-start")
        finally:
            desk.close()
    if not set(only) - {"first-start"}:
        return
    desk = Desktop(server, work, demo_sites)
    try:
        if "hover" in only:
            desk.pointer(*desk.tray("music"))
            time.sleep(2)
            desk.shoot("hover", CORNER)
            desk.park()
            time.sleep(1)
        if "menu" in only:
            desk.click_tray("dsc8", 3)
            x, y, _w, _h = desk.menu()
            desk.pointer(x + 60, y + 12)     # onto the menu: the hover note goes
            time.sleep(1)
            desk.shoot("menu", CORNER)
            desk.run("xdotool", "key", "Escape")
            desk.park()
            time.sleep(1)
        if "desktop" in only:
            desk.click_tray("music")
            time.sleep(4)
            desk.park()
            time.sleep(1)
            desk.shoot("desktop")
            desk.click_tray("music")
        if {"configure", "editor", "about"} & set(only):
            if "about" in only:
                desk.click_tray("music", 3)
                desk.run("xdotool", "key", "Down", "Down", "Return")
                time.sleep(1)
                desk.run("xdotool", "getactivewindow", "windowmove", "380", "60")
                time.sleep(0.5)
                desk.park()
                desk.shoot("about", desk.around("About WebTray"))
                desk.run("xdotool", "key", "Escape")
                time.sleep(1)
        if {"configure", "editor"} & set(only):
            desk.click_tray("music", 3)
            desk.run("xdotool", "key", "Down", "Return")
            time.sleep(1)
            desk.park()
            time.sleep(1)
            desk.run("xdotool", "key", "Home")
            time.sleep(0.5)
            if "configure" in only:
                desk.shoot("configure", desk.around("Configure URLs"))
            if "editor" in only:
                # Home selects the first entry; Tab moves on to Add and Edit
                desk.run("xdotool", "key", "Home", "Tab", "Tab", "space")
                time.sleep(1)
                desk.shoot("editor", desk.around("Edit URL", 110))
    finally:
        desk.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", help="comma-separated: " + ", ".join(SHOTS))
    args = parser.parse_args()
    only = args.only.split(",") if args.only else SHOTS
    unknown = set(only) - set(SHOTS)
    if unknown:
        parser.error("unknown screenshot: " + ", ".join(sorted(unknown)))
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="webtray-shots-",
                                     ignore_cleanup_errors=True) as tmp:
        server = DemoServer()
        take(only, server, Path(tmp))


if __name__ == "__main__":
    main()
