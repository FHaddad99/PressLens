#!/bin/bash
set -euo pipefail
release="$(cd -- "$(dirname -- "$0")" && pwd)"
cd "$release"
command -v python3 >/dev/null || { echo 'Python 3 is required to serve PressLens locally.' >&2; exit 1; }
shasum -a 256 -c --quiet MANIFEST.sha256
printf 'Private release verified. Run %s/launch_presslens.sh to open PressLens.\n' "$release"
