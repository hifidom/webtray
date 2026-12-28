[← Overview](../../README.md)

# Development

**English** · [Deutsch](../de/development.md)

This page is for everyone who wants to change or build WebTray. The rules for
contributions are in [CONTRIBUTING.md](../../CONTRIBUTING.md).

- [Setting up](#setting-up)
- [Project layout](#project-layout)
- [Building the Debian package](#building-the-debian-package)
- [Screenshots](#screenshots)
- [README preview](#readme-preview)

## Setting up

```bash
git clone https://github.com/hifidom/webtray.git
cd webtray
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
webtray                # runs the code of the working copy
ruff check src tools   # lint
```

`./run-webtray.sh` starts WebTray from the source folder without installing it.

## Project layout

| Path | Contents |
|---|---|
| `src/webtray/app.py` | main program, tray icons, windows, shortcuts, command line |
| `src/webtray/store.py` | the settings file: reading, writing, converting |
| `src/webtray/config.py` | the dialogs *Configure URLs* and *Edit URL* |
| `src/webtray/favicons.py` | fetching and caching favicons |
| `src/webtray/glcheck.py` | the graphics check before the start |
| `src/webtray/about.py` | the About dialog |
| `debian/`, `build-deb.sh` | the Debian package |
| `docs/` | this documentation in English and German, pictures in `docs/images` |
| `tools/make_icons.py` | creates the PNG icons from the logo |
| `tools/screenshots.py` | takes the pictures of this documentation |
| `tools/readme-preview.sh` | shows the documentation the way GitHub does |

## Building the Debian package

```bash
./build-deb.sh              # raise the version and build
./build-deb.sh --no-bump    # build the version as it is
```

Debian trixie is the reference. The script checks the build tools and the working
copy, builds an unsigned package and puts it into `pkg-out/`.

Without `--no-bump` it first raises the last digit of the version, in
`debian/changelog` and in `webtray.__version__`, so every package has its own
version. If the build fails, it takes the change back. The new version is in your
working copy afterwards; commit it to keep it.

Plain dpkg works as well; the package is then in the folder above:

```bash
dpkg-buildpackage -us -uc -b
```

The CI builds the package in the job `deb-build` and offers it as an artifact. The
packages in the hifidom apt repository are signed separately; signing keys are never
part of this project.

The package depends on Debian's Qt libraries: `python3-pyside6.qtcore`, `.qtgui`,
`.qtnetwork`, `.qtwidgets`, `.qtwebenginecore` and `.qtwebenginewidgets`, plus
`python3-xlib` for sharp tray icons on X11.

## Screenshots

If a change alters what the pictures show, take them again:

```bash
sudo apt install xvfb openbox tint2 picom hsetroot xdotool imagemagick fonts-inter
pip install python-xlib pillow          # in the virtual environment, next to PySide6

python tools/screenshots.py                    # all
python tools/screenshots.py --only menu,hover  # only these
```

The pictures come from a virtual display with a window manager and panel of its own,
not from a real desktop; on yours the window frames, colours and fonts look
different. The script uses a temporary home directory and the demo page in
`tools/screenshots/demo`, a picture of the hifidom music server with its demo
library. So your own settings and pages never appear in a picture,
and a running WebTray is not disturbed.

## README preview

Shows the READMEs and the rest of the documentation the way GitHub shows them:

```bash
sh tools/readme-preview.sh --serve                     # show, again on changes
sh tools/readme-preview.sh                             # render only
sh tools/readme-preview.sh --serve docs/en/usage.md    # start from another file
```

With `--serve` the preview is at <http://127.0.0.1:8098/> (`--port` changes the
port). A changed file is rendered again, and the open page reloads itself. Every
page a file links to is included, so you can click through the whole
documentation. The pages are also files in `build/readme-preview/`.

It needs a signed-in `gh`, Python 3 and Node.js. GitHub renders the text itself
through its Markdown API, so the text of the files goes to GitHub. The look comes
from `github-markdown-css`, which npm fetches on the first run; light or dark
follows your system setting. Only the frame of the page on GitHub is missing.
