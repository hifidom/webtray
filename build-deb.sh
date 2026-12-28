#!/usr/bin/env bash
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

# Build the .deb from the source tree — no root, package intentionally
# unsigned (the apt repository signs its own copies).
#
#   ./build-deb.sh                     dpkg-buildpackage -us -uc -b
#   ./build-deb.sh -tc                 extra flags go to dpkg-buildpackage
#   ./build-deb.sh --no-bump           build the committed version as is
#
# Before each build the last digit of the version is bumped: a new
# debian/changelog entry and webtray.__version__ are written to match,
# and a failed build rolls both back, so no version is ever skipped.
#
# The results (webtray_*_all.deb, .changes, .buildinfo) land in pkg-out/.

set -euo pipefail

ROOT="$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")" && pwd)"
OUT="$ROOT/pkg-out"
PARENT="$(dirname -- "$ROOT")"

cd "$ROOT"

if [[ ! -f debian/rules ]]; then
  echo "build-deb.sh: no debian/rules in $ROOT — run it inside the source tree." >&2
  exit 1
fi

has() { command -v "$1" >/dev/null 2>&1; }

# build-essential is dpkg's implicit Build-Essential dependency, the rest
# comes from debian/control's Build-Depends
DEPS="build-essential dpkg-dev debhelper dh-python pybuild-plugin-pyproject fakeroot python3-all python3-setuptools python3-pip python3-wheel"
if ! has dpkg-buildpackage; then
  echo "build-deb.sh: dpkg-buildpackage is missing (package dpkg-dev)." >&2
  echo "  sudo apt-get install -y --no-install-recommends $DEPS" >&2
  exit 1
fi
if ! has fakeroot; then
  # debhelper builds the install tree through fakeroot; without it the
  # build stops in the middle of dh_install
  echo "build-deb.sh: fakeroot is missing." >&2
  echo "  sudo apt-get install -y --no-install-recommends $DEPS" >&2
  exit 1
fi
# the authoritative check of debian/control's Build-Depends (for -b the
# architecture-specific ones); dpkg-buildpackage repeats it, this says it
# early and with the install line
if has dpkg-checkbuilddeps && ! dpkg-checkbuilddeps -B; then
  echo "build-deb.sh: the Build-Depends listed above are not installed." >&2
  echo "  sudo apt-get install -y --no-install-recommends $DEPS" >&2
  exit 1
fi

# dpkg-buildpackage cleans the debhelper state first and needs write access
# to it. A build run with sudo leaves root-owned files in debian/, build/
# and .pybuild/, which then blocks a normal build — say so up front, and
# skip the check when building as root (containers, CI).
if [[ "$(id -u)" != "0" ]]; then
  targets=()
  for dir in debian build .pybuild src/webtray.egg-info; do
    if [[ -d "$dir" ]]; then
      targets+=("$dir")
    fi
  done
  foreign=""
  if [[ ${#targets[@]} -gt 0 ]]; then
    # || true: find exits non-zero on head -1's SIGPIPE, pipefail would abort
    foreign="$(find "${targets[@]}" -maxdepth 2 -user root -print 2>/dev/null \
      | head -1 || true)"
  fi
  if [[ -n "$foreign" ]]; then
    echo "build-deb.sh: $foreign belongs to root — a sudo build left it behind." >&2
    echo "  sudo chown -R '$(id -un)' ${targets[*]}" >&2
    exit 1
  fi
fi

# The version comes from debian/changelog. A fresh build bumps the last
# digit first, so every built .deb has its own version: a new changelog
# entry (deb format, python3 stdlib — no devscripts dependency) and the
# webtray.__version__ that the app and About dialog show are written to
# match. The bump stays in the working tree (commit it to keep it); a
# failed build rolls both files back, so no version number is skipped.
# --no-bump builds the version as it is (rebuilds, CI, bisecting).
bump_last_digit() {
  local v="$1"
  if [[ "$v" =~ ^([0-9]+(\.[0-9]+)*)\.([0-9]+)$ ]]; then
    printf '%s.%s\n' "${BASH_REMATCH[1]}" "$(( ${BASH_REMATCH[3]} + 1 ))"
  elif [[ "$v" =~ ^[0-9]+$ ]]; then
    printf '%s\n' "$(( v + 1 ))"
  else
    return 1                  # epoch, epochs, ~, +dfsg, … — bump by hand
  fi
}

no_bump=""
forward=()
for a in "$@"; do
  if [[ "$a" == "--no-bump" ]]; then no_bump=1; else forward+=("$a"); fi
done

version="$(dpkg-parsechangelog -S Version 2>/dev/null || echo '?')"

if [[ -z "$no_bump" ]]; then
  if ! bumped="$(bump_last_digit "$version")"; then
    echo "build-deb.sh: version '$version' is not plain N[.N…].N — bump debian/changelog by hand." >&2
    exit 1
  fi
  backup="$(mktemp -d)"
  cp debian/changelog "$backup/changelog"
  cp src/webtray/__init__.py "$backup/init.py"
  python3 - "$bumped" <<'PYEOF'
import re, sys
from email.utils import formatdate
new, note = sys.argv[1], "Development build (version bumped by build-deb.sh)."
text = open("debian/changelog", encoding="utf-8").read()
head = re.search(r"^(\S+) \(\S+\) ([^;]+);", text, re.M)
trailer = re.search(r"^ -- (.*)  \S.*$", text, re.M)
if not head or not trailer:
    sys.exit("build-deb.sh: debian/changelog head/trailer not found")
pkg, dist = head.groups()
maint = trailer.group(1).rsplit("  ", 1)[0]
entry = (f"{pkg} ({new}) {dist}; urgency=medium\n\n"
         f"  * {note}\n\n"
         f" -- {maint}  {formatdate(localtime=True)}\n\n")
open("debian/changelog", "w", encoding="utf-8").write(entry + text)
PYEOF
  python3 - "$bumped" <<'PYEOF'
import re, sys
path = "src/webtray/__init__.py"
src = open(path, encoding="utf-8").read()
out, n = re.subn(r'(?m)^__version__ = ".*"$', f'__version__ = "{sys.argv[1]}"', src)
if n != 1:
    sys.exit("build-deb.sh: __version__ line not found in src/webtray/__init__.py")
open(path, "w", encoding="utf-8").write(out)
PYEOF
  if [[ "$(dpkg-parsechangelog -S Version)" != "$bumped" ]]; then
    cp "$backup/changelog" debian/changelog
    cp "$backup/init.py" src/webtray/__init__.py
    rm -rf "$backup"
    echo "build-deb.sh: the bumped changelog does not parse — kept $version." >&2
    exit 1
  fi
  echo "==> version $version -> $bumped (changelog entry + __version__; a failed build rolls back)"
  version="$bumped"
  echo "==> building webtray $version (unsigned, binary only)"
  if ! dpkg-buildpackage -us -uc -b ${forward[@]+"${forward[@]}"}; then
    cp "$backup/changelog" debian/changelog
    cp "$backup/init.py" src/webtray/__init__.py
    rm -rf "$backup"
    echo "build-deb.sh: build failed — version rolled back." >&2
    exit 1
  fi
  rm -rf "$backup"
else
  echo "==> version $version (no bump)"
  echo "==> building webtray $version (unsigned, binary only)"
  dpkg-buildpackage -us -uc -b ${forward[@]+"${forward[@]}"}
fi

# dpkg-buildpackage writes next to the tree; collect it as the CI job does
mkdir -p "$OUT"
shopt -s nullglob
artifacts=()
for f in "$PARENT"/webtray_*.deb "$PARENT"/webtray_*.changes \
         "$PARENT"/webtray_*.buildinfo "$PARENT"/webtray_*.dsc \
         "$PARENT"/webtray_*.tar.xz "$PARENT"/webtray_*.asc; do
  mv -f -- "$f" "$OUT/"
  artifacts+=("$OUT/$(basename -- "$f")")
done
shopt -u nullglob

if [[ ${#artifacts[@]} -eq 0 ]]; then
  echo "build-deb.sh: the build produced no webtray_* files in $PARENT." >&2
  exit 1
fi

deb="$OUT/webtray_${version}_all.deb"
echo "==> built webtray $version"
for f in "${artifacts[@]}"; do
  printf '    %s\n' "${f#"$ROOT"/}"
done

if has dpkg-deb && [[ -f "$deb" ]]; then
  dpkg-deb -I "$deb" | sed -n 's/^ \(Package\|Version\|Architecture\|Installed-Size\|Depends\): /    \1: /p'
  echo "==> install: sudo apt install ./pkg-out/webtray_${version}_all.deb"
fi
