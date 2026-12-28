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

"""README preview as GitHub shows it (called by tools/readme-preview.sh).

GitHub renders every file itself (Markdown API, in the mode for files like
README.md); the page gets the stylesheet of github-markdown-css. Every
Markdown file of the repository a rendered page links to is rendered too:
links between them lead to the preview of the other file, anchors work as on
GitHub. The result is in build/readme-preview/, in the folder layout of the
repository.

--serve: shows the pages at http://127.0.0.1:PORT/ (the root leads to the
first file), renders a file again as soon as it changes, and the open page
then reloads itself.
"""

import argparse
import html
import json
import os
import posixpath
import re
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = "build/readme-preview"
CSS = "tools/readme-preview/node_modules/github-markdown-css/github-markdown.css"

# Anchors: GitHub names the headings "user-content-…" and jumps by script
PAGE_SCRIPT = """<script>
  function jump() {
    const id = decodeURIComponent(location.hash.slice(1));
    const el = id && (document.getElementById(id) || document.getElementById('user-content-' + id));
    if (el) el.scrollIntoView();
  }
  addEventListener('hashchange', jump);
  addEventListener('load', jump);
</script>
"""

# --serve: reload once the page is rendered again
RELOAD_SCRIPT = """<script>
  const seen = fetch(location.pathname, { method: 'HEAD' }).then(r => r.headers.get('last-modified'));
  setInterval(async () => {
    const r = await fetch(location.pathname, { method: 'HEAD' }).catch(() => null);
    if (r && r.ok && r.headers.get('last-modified') !== await seen) location.reload();
  }, 1000);
</script>
"""

STYLE = """<style>
  /* like the file view on GitHub (as github-markdown-css recommends) */
  html { background: #fff; }
  @media (prefers-color-scheme: dark) { html { background: #0d1117; } }
  body { margin: 0; }
  .markdown-body { box-sizing: border-box; min-width: 200px; max-width: 980px; margin: 0 auto; padding: 45px; }
  @media (max-width: 767px) { .markdown-body { padding: 15px; } }
</style>
"""

HREF = re.compile(r'(<a\s[^>]*?href=")([^"]*)(")')


def out_path(md):
    """Where the page of `md` (relative to the repository) goes."""
    return posixpath.join(OUT, md[:-3] + ".html")


def rel(target, md):
    """`target` (relative to the repository) as seen from the folder of `md`."""
    return posixpath.relpath(target, posixpath.dirname(md) or ".")


def gh_render(text):
    body = json.dumps({"mode": "markdown", "text": text})
    r = subprocess.run(["gh", "api", "markdown", "--input", "-"],
                       input=body, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or "gh api markdown")
    return r.stdout


def links(body, md, found):
    """Links to Markdown files of the repository lead to their preview;
    those files are collected in `found`."""

    def fix(m):
        href = m.group(2)
        if not href or href.startswith(("#", "/")) or re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I):
            return m.group(0)
        path, _, anchor = href.partition("#")
        target = posixpath.normpath(posixpath.join(posixpath.dirname(md), path))
        if not target.endswith(".md") or target.startswith("..") or not os.path.isfile(os.path.join(ROOT, target)):
            return m.group(0)
        found.add(target)
        return m.group(1) + rel(out_path(target), md) + ("#" + anchor if anchor else "") + m.group(3)

    return HREF.sub(fix, body)


def render(md, serve):
    """Renders one file; returns the Markdown files it links to."""
    with open(os.path.join(ROOT, md), encoding="utf-8") as f:
        body = gh_render(f.read())
    found = set()
    body = links(body, md, found)
    # relative pictures and links as in the repository: the base is the
    # folder of the file, the page itself is somewhere else
    page_dir = posixpath.dirname(out_path(md))
    base = posixpath.relpath(posixpath.dirname(md) or ".", page_dir) + "/"
    page = "".join([
        '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n',
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n',
        "<title>%s</title>\n" % html.escape(posixpath.basename(md)),
        '<base href="%s">\n' % base,
        '<link rel="stylesheet" href="%s">\n' % rel(CSS, md),
        STYLE,
        RELOAD_SCRIPT if serve else "",
        '</head>\n<body>\n<article class="markdown-body">\n',
        body,
        "</article>\n",
        PAGE_SCRIPT,
        "</body>\n</html>\n",
    ])
    out = os.path.join(ROOT, out_path(md))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    # write first, then replace: the open page never sees half a file
    tmp = "%s.%d.tmp" % (out, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(page)
    os.replace(tmp, out)
    return found


class Site:
    """The rendered files, their modification times and their links."""

    def __init__(self, start, serve):
        self.serve = serve
        self.seen = {}
        self.todo = list(start)

    def mtime(self, md):
        try:
            return os.stat(os.path.join(ROOT, md)).st_mtime_ns
        except OSError:
            return None

    def run(self, quiet=False):
        """Renders what is new or changed, then what they link to."""
        while self.todo:
            md = self.todo.pop(0)
            t = self.mtime(md)
            if t is None or self.seen.get(md) == t:
                continue
            self.seen[md] = t
            try:
                found = render(md, self.serve)
            except Exception as e:  # reported, the old page stays
                print("%s: not rendered: %s" % (md, e), file=sys.stderr)
                continue
            if not quiet:
                print(out_path(md))
            self.todo += sorted(f for f in found if f not in self.seen)

    def changed(self):
        self.todo = [md for md, t in self.seen.items() if self.mtime(md) != t]
        return bool(self.todo)


class Handler(SimpleHTTPRequestHandler):
    start = ""

    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self.send_response(302)
            self.send_header("Location", "/" + out_path(self.start))
            self.end_headers()
            return
        super().do_GET()

    def end_headers(self):
        # always fresh: the pages change while writing
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *a):
        pass


def main():
    ap = argparse.ArgumentParser(prog="tools/readme-preview.sh", description="README preview as GitHub shows it")
    ap.add_argument("--serve", action="store_true", help="show over HTTP and render again on changes")
    ap.add_argument("--port", type=int, default=8098)
    ap.add_argument("files", nargs="*", default=["README.md", "README.de.md"])
    a = ap.parse_args()
    files = []
    for f in a.files:
        md = posixpath.normpath(os.path.relpath(os.path.abspath(f), ROOT).replace(os.sep, "/"))
        if md.startswith("..") or not md.endswith(".md") or not os.path.isfile(os.path.join(ROOT, md)):
            ap.error("not a Markdown file of the repository: %s" % f)
        files.append(md)
    site = Site(files, a.serve)
    if a.serve:
        Handler.start = files[0]
        try:
            server = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
        except OSError as e:
            sys.exit("Port %d: %s (is the preview already running?)" % (a.port, e.strerror))
    site.run()
    if not a.serve:
        return
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print("Preview: http://127.0.0.1:%d/  (Ctrl+C ends it)" % a.port, flush=True)
    try:
        while True:
            time.sleep(1)
            if site.changed():
                site.run(quiet=True)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
