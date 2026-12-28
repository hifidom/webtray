#!/bin/sh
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

# Preview of the READMEs and the other Markdown files as GitHub shows them:
#
#   sh tools/readme-preview.sh --serve            show, again on changes
#   sh tools/readme-preview.sh                    render only
#   sh tools/readme-preview.sh --serve docs/en/usage.md   start from another file
#
# GitHub renders the text itself (Markdown API through `gh api markdown`): the
# same conversion, the same cleaning of the HTML, the same anchors. Details are
# in tools/readme-preview/preview.py.
#
# Needs `gh` (signed in), Python 3 and Node.js; on the first run npm fetches
# github-markdown-css (version in tools/readme-preview/package.json). The text
# of the files goes to api.github.com.
set -eu

dir=$(cd "$(dirname "$0")/readme-preview" && pwd)
[ -d "$dir/node_modules/github-markdown-css" ] || (cd "$dir" && npm ci --no-audit --no-fund)
exec python3 "$dir/preview.py" "$@"
