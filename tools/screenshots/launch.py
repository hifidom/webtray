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

"""Start WebTray for the screenshots, sealed off from the real one.

Started by tools/screenshots.py, never by hand. Differences to a normal
start: a socket name of its own (a WebTray running on this computer is not
touched), all web traffic goes to the local demo server, the colours are
fixed, and the dialogs show /home/me instead of the temporary home.
"""

import os
import sys

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtNetwork import QNetworkProxy
from PySide6.QtWidgets import QApplication, QToolTip

from webtray import about, app, config

HOME = os.environ["HOME"]

# window, base, button, text, disabled text, highlight, tooltip
COLORS = ("#f4f6f9", "#ffffff", "#ffffff", "#1f2733", "#a3abb7", "#2563c9", "#ffffff")


def palette():
    window, base, button, text, disabled, highlight, tip = map(QColor, COLORS)
    pal = QPalette(button, window)
    role = QPalette.ColorRole
    for target, color in (
            (role.Base, base), (role.AlternateBase, window), (role.Text, text),
            (role.WindowText, text), (role.ButtonText, text), (role.Link, highlight),
            (role.Highlight, highlight), (role.HighlightedText, QColor("#ffffff")),
            (role.PlaceholderText, disabled), (role.ToolTipBase, tip),
            (role.ToolTipText, text)):
        pal.setColor(target, color)
    for target in (role.Text, role.WindowText, role.ButtonText):
        pal.setColor(QPalette.ColorGroup.Disabled, target, disabled)
    return pal


class NoTrayTooltip(QObject):
    """Like Cinnamon: only WebTray's own hover note, not Qt's tooltip too."""

    def eventFilter(self, _receiver, event):
        return event.type() == QEvent.Type.ToolTip

    def watch(self):
        # on the icon widgets alone: a Python filter on the whole
        # application crashes QtWebEngine when a page window opens
        for widget in QApplication.allWidgets():
            if widget.inherits("QSystemTrayIconSys"):
                widget.installEventFilter(self)


class DemoApplication(QApplication):
    def __init__(self, argv):
        super().__init__(argv)
        self.setStyle("Fusion")
        self.setPalette(palette())
        self.setStyleSheet("QDialogButtonBox { dialogbuttonbox-buttons-have-icons: 0 }")
        tip = palette()
        tip.setColor(QPalette.ColorRole.Window, QColor(COLORS[6]))
        QToolTip.setPalette(tip)
        self.setFont(QFont(["Inter", "Noto Sans", "Sans"], 10))
        QNetworkProxy.setApplicationProxy(QNetworkProxy(
            QNetworkProxy.ProxyType.HttpProxy, "127.0.0.1",
            int(os.environ["SHOTS_PORT"])))
        self.tooltips = NoTrayTooltip()
        QTimer.singleShot(3000, self.tooltips.watch)


class DemoEditor(config.UrlEditor):
    """Shows the icon file below /home/me, too."""

    def __init__(self, *args):
        super().__init__(*args)
        self.icon_edit.blockSignals(True)
        self.icon_edit.setText(self.icon_edit.text().replace(HOME, "/home/me"))


config.UrlEditor = DemoEditor
original_about = about.about_html
about.about_html = lambda *args: original_about(*args).replace(
    HOME, "/home/me")
app.QApplication = DemoApplication
app.system_font = lambda: None
app.LOCAL_SOCKET_NAME = f"webtray-screenshots-{os.getpid()}"
sys.exit(app.main())
