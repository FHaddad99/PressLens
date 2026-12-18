#!/bin/bash
set -euo pipefail
release="$(cd -- "$(dirname -- "$0")" && pwd)"
port="${PRESSLENS_PORT:-8765}"
url="http://127.0.0.1:$port/"
python3 -m http.server "$port" --bind 127.0.0.1 --directory "$release/site" &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
trap 'exit 0' INT TERM
for ((attempt=0; attempt<100; attempt++)); do
  kill -0 "$server" 2>/dev/null || { wait "$server"; exit 1; }
  if curl -fsS -o /dev/null "$url"; then
    if [[ "${PRESSLENS_NO_OPEN:-0}" != 1 ]]; then /usr/bin/open "$url"; fi
    printf 'PressLens is running at %s\n' "$url"
    wait "$server"
    exit
  fi
  sleep .1
done
echo "The local server could not be reached at $url" >&2
exit 1
