#!/bin/bash
set -euo pipefail
release="$(cd -- "$(dirname -- "$0")" && pwd)"
port="${PRESSLENS_PORT:-8766}"
url="http://127.0.0.1:$port/"
python3 "$release/serve_presslens.py" --port "$port" &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
trap 'exit 0' INT TERM
for ((attempt=0; attempt<100; attempt++)); do
  kill -0 "$server" 2>/dev/null || { wait "$server"; exit 1; }
  if curl -fs -o /dev/null "$url"; then
    if [[ "${PRESSLENS_NO_OPEN:-0}" != 1 ]]; then /usr/bin/open "$url"; fi
    printf 'PressLens is running at %s\n' "$url"
    wait "$server"
    exit
  fi
  sleep .1
done
echo "The local server could not be reached at $url" >&2
exit 1
