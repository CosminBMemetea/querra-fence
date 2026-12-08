#!/bin/bash
# Starts the labelling page's server (tools/label_drafts.py serve) for one set on a free port and prints the port.
#   start.sh <set folder>     start (a server left from an earlier session is stopped first)
#   start.sh --stop [PORT]    stop the server on PORT, or every one this app started
set -u
RES="$(cd "$(dirname "$0")" && pwd)"
RUN="$HOME/Library/Caches/querra-label"
mkdir -p "$RUN"
stop() {
  for f in "$RUN"/*.pid; do
    [ -e "$f" ] || continue
    [ -n "${1:-}" ] && [ "$(basename "$f" .pid)" != "$1" ] && continue
    kill "$(cat "$f")" 2>/dev/null
    rm -f "$f"
  done
}
if [ "${1:-}" = "--stop" ]; then stop "${2:-}"; exit 0; fi
stop
D="${1:?usage: start.sh <set folder>}"
D="${D%/}"
PY=""
for p in /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do [ -x "$p" ] && { PY=$p; break; }; done
[ -n "$PY" ] || { echo "Python 3 is missing. In Terminal: xcode-select --install" >&2; exit 1; }
ls "$D/images/all" 2>/dev/null | grep -qiE '\.(jpe?g|png)$' \
  || { echo "No frames in $D: a labelling set has its frames in images/all." >&2; exit 1; }
PORT=$("$PY" -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
nohup "$PY" "$RES/tools/label_drafts.py" serve "$D" --port "$PORT" --no-open </dev/null >"$RUN/$PORT.log" 2>&1 &
echo $! >"$RUN/$PORT.pid"
for _ in $(seq 1 50); do
  curl -s -o /dev/null "http://127.0.0.1:$PORT/" && { echo "$PORT"; exit 0; }
  kill -0 "$(cat "$RUN/$PORT.pid")" 2>/dev/null || break
  sleep 0.2
done
echo "The labelling page did not start: $(tail -2 "$RUN/$PORT.log")" >&2
stop "$PORT"
exit 1
