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

"""GPU context probe with software-rendering fallback.

QtWebEngine aborts the whole process (SIGABRT, "QRhiGles2: Failed to
create temporary context", "ANGLE Display::initialize error 12289",
"GLOzone not found for unknown") when the running graphical session
cannot hand out an OpenGL context. On X11 the GLX driver runs inside
the X server, so the state a long-running session can drift into
(observed after an apt upgrade) breaks context creation for every new
client until the session restarts — a reboot is just the crude form
of that — and WebTray used to die right there.

WebTray cannot repair the session, so it makes the state survivable:
before the first QApplication, a short-lived child process asks the
session for a GL context under the conditions QtWebEngine will use
later. If the child cannot create one, WebTray switches itself to
software rendering and starts anyway; every later start probes again,
so GPU rendering returns by itself once the session is healthy.

WEBTRAY_GL overrides the probe:

    auto      (default) probe at startup, fall back on failure
    software  no probe, software rendering right away
    gpu       no probe, keep the GPU path (aborts on GL-less sessions,
              the pre-probe behaviour)
"""

import os
import subprocess
import sys

GL_PROBE_FLAG = "--gl-probe"
_PROBE_TIMEOUT = 20.0

# Qt Quick/RHI renders without any GL, and QOpenGL* gets Mesa's llvmpipe
# (both in-process); values the user exported win. Chromium's software
# path (SwiftShader) is a Chromium flag, not a Qt variable, and joins
# the flags the app already manages in QTWEBENGINE_CHROMIUM_FLAGS.
_SOFTWARE_ENV = {
    "QT_QUICK_BACKEND": "software",
    "QT_OPENGL": "software",
}
_CHROMIUM_SOFTWARE_FLAGS = ("--disable-gpu", "--disable-gpu-compositing")


def ensure_working_gl() -> None:
    """Set up rendering before QApplication, which reads these variables.

    With WEBTRAY_GL unset (auto) the probe child decides; the mode
    values software and gpu skip it (see module docstring)."""
    mode = os.environ.get("WEBTRAY_GL", "auto").strip().lower()
    if mode == "gpu":
        return
    if mode != "software" and _probe_ok():
        return
    _use_software_rendering()


def _probe_ok() -> bool:
    """True when a child process can create a GL context in this session.

    The child must run in the same conditions as the app itself, so it
    gets the environment untouched (less WEBTRAY_GL, which steers the
    parent) and its own --gl-probe dispatch. A crash, an abort (the
    SIGABRT QtWebEngine dies with lands here as a non-zero code) and a
    hang (a wedged X server keeps calls from returning; the timeout
    covers it) all count as failure — failure means the software
    fallback, and the fallback never touches the GPU."""
    env = os.environ.copy()
    env.pop("WEBTRAY_GL", None)
    env["QT_LOGGING_RULES"] = "qt.*=false"
    env["QT_ACCESSIBILITY"] = "0"
    env["NO_AT_BRIDGE"] = "1"
    try:
        result = subprocess.run(
            [sys.executable, "-m", "webtray", GL_PROBE_FLAG],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=_PROBE_TIMEOUT,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def _use_software_rendering() -> None:
    for key, value in _SOFTWARE_ENV.items():
        os.environ.setdefault(key, value)
    flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    for flag in _CHROMIUM_SOFTWARE_FLAGS:
        if flag not in flags:
            flags = (flags + " " + flag).strip()
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = flags
    print("WebTray: no OpenGL context from this session — starting with "
          "software rendering. Restart the graphical session (logout, "
          "login) to get GPU rendering back; WEBTRAY_GL=software/gpu "
          "pins the mode (see the README's Troubleshooting section).",
          file=sys.stderr, flush=True)


def probe_main() -> int:
    """Child side of the probe: create a GL context, report by exit code.

    Only QtGui is needed, and nothing connects to the single-instance
    socket — a QApplication exists for the platform layer alone, shows
    no window, and exits. Return codes 1-3 name the stage that failed;
    they all mean the same to the parent."""
    from PySide6.QtGui import QOffscreenSurface, QOpenGLContext
    from PySide6.QtWidgets import QApplication

    QApplication([sys.argv[0]])    # keeps the platform layer alive
    context = QOpenGLContext()
    if not context.create():
        return 1
    surface = QOffscreenSurface()
    surface.setFormat(context.format())
    surface.create()    # QWindow.create() is void: PySide returns None
    if not surface.isValid():
        return 2
    if not context.makeCurrent(surface):
        return 3
    return 0
