#!/usr/bin/env bash
# One live demo flight, set up for a screen recording: PX4 and Gazebo on this Mac; the detector, the alerts, the
# re-fly and the chat on the Jetson (over the LAN or Tailscale); Foxglove and the chat page on this screen.
#
#   tools/live_demo.sh            set up, wait for Enter (start your screen recording first), fly, put everything back
#   tools/live_demo.sh --check    only check the Jetson, the link and the tunnel
#
# Screen (1470x956 points): Foxglove on the left half (layout ros2/foxglove/querra-recording-layout.json, imported
# once in Foxglove), the chat page at the top right, Gazebo at the bottom right (config/gui-recording.config).
#
# The Jetson is reached with an SSH config outside git, ~/.config/querra/jetson_ssh_config ($QUERRA_JETSON_SSH):
#   Host jetson
#     HostName <the Jetson's LAN or Tailscale address>
#     User <user>
#     IdentityFile ~/.ssh/<key>
# Foxglove and the chat page listen on the Jetson only (v0.15.1): the script opens the SSH tunnel for them if none
# is open. On exit (after landing, or Ctrl+C) it stops the simulation and puts the Jetson back on the replay.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CFG="${QUERRA_JETSON_SSH:-$HOME/.config/querra/jetson_ssh_config}"
HOST="${QUERRA_JETSON_HOST:-jetson}"
LOG="$ROOT/run/live_demo"
ORG="${QUERRA_FOXGLOVE_ORG:-}"                              # your Foxglove workspace, as in app.foxglove.dev/<org>/view
FOX_URL="https://app.foxglove.dev/${ORG:+$ORG/}view?ds=foxglove-websocket&ds.url=ws%3A%2F%2Flocalhost%3A8765"
CHAT_URL="http://localhost:8091/?compact"
TS=/Applications/Tailscale.app/Contents/MacOS/Tailscale
mkdir -p "$LOG"

say() { printf '\033[1m▸ %s\033[0m\n' "$*"; }
ok() { printf '  \033[32mok\033[0m %s\n' "$*"; }
die() { printf '\033[31m✗ %s\033[0m\n' "$*"; exit 1; }
J() { ssh -T -F "$CFG" -o BatchMode=yes -o ConnectTimeout=15 "$HOST" "$@"; }

# ---------------------------------------------------------------- checks
[ -f "$CFG" ] || die "no SSH config at $CFG (see the top of this script)"
JIP=$(ssh -F "$CFG" -G "$HOST" | awk '$1 == "hostname" {print $2}')
case "$JIP" in
  100.*) MAC=$("$TS" ip -4 2>/dev/null | head -1) ;;                  # Tailscale: this Mac's Tailscale address
  *) MAC=$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null) ;;
esac
[ -n "${MAC:-}" ] || die "no address for this Mac (is Tailscale signed in?)"
say "Jetson $JIP, this Mac $MAC"
J true || die "cannot reach the Jetson over SSH"
ok "SSH to the Jetson"
fails=$(J 'cd /ssd/querra/ros2 && ./ros.sh doctor 2>&1' | grep -c "FAIL" || true)
[ "$fails" = 0 ] && ok "Jetson doctor: no failures" || die "Jetson doctor reports $fails failures: ssh in and run ./ros.sh doctor"

TUNNEL=""
if nc -z 127.0.0.1 8765 2>/dev/null && nc -z 127.0.0.1 8091 2>/dev/null; then
  ok "tunnel already open (localhost:8765 Foxglove, localhost:8091 chat)"
else
  ( while true; do
      ssh -F "$CFG" -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=4 \
          -L 127.0.0.1:8765:127.0.0.1:8765 -L 127.0.0.1:8091:127.0.0.1:8091 "$HOST"
      sleep 2
    done ) > "$LOG/tunnel.log" 2>&1 &
  TUNNEL=$!
  sleep 4
  nc -z 127.0.0.1 8765 2>/dev/null || die "the tunnel did not open (see $LOG/tunnel.log)"
  ok "tunnel opened (reconnects by itself if the link drops)"
fi
[ "${1:-}" = "--check" ] && { [ -n "$TUNNEL" ] && kill "$TUNNEL" 2>/dev/null; say "checks passed"; exit 0; }

# ---------------------------------------------------------------- clean up on any exit
RELAY="" CAM="" SIM=""
cleanup() {
  trap - EXIT INT TERM
  say "Putting everything back"
  for p in $CAM $RELAY $SIM; do kill "$p" 2>/dev/null; done
  "$ROOT/stop.sh" --quiet >/dev/null 2>&1
  J 'cd /ssd/querra/ros2 && ./ros.sh stop >/dev/null 2>&1; ./ros.sh demo >/dev/null 2>&1' && ok "Jetson back on the replay"
  osascript -e 'tell application "System Events" to set visible of application process "Terminal" to true' >/dev/null 2>&1
  [ -n "$TUNNEL" ] && echo "  the tunnel stays open for Foxglove; close this window to end it"
  [ -n "$TUNNEL" ] && wait "$TUNNEL"
}
trap cleanup EXIT INT TERM

# ---------------------------------------------------------------- the Jetson, the relay, the windows
say "Jetson: live mode (detector, alerts, re-fly, chat)"
J "cd /ssd/querra/ros2 && ./ros.sh stop >/dev/null 2>&1; ./ros.sh demo tcp://$MAC:5601 px4:=true refly:=true >/dev/null 2>&1" \
  || die "the Jetson did not start"
ok "Jetson ready"
python3 -u "$ROOT/tools/uxrce_relay.py" "$JIP" > "$LOG/relay.log" 2>&1 &
RELAY=$!
ok "PX4 relay to the Jetson"

# Chrome app windows (no address bar): reuse one if it is open, else open it; then place it.
place() {  # url-part url x1 y1 x2 y2
  local n
  n=$(osascript -e "tell application \"Google Chrome\" to count (every window whose URL of active tab contains \"$1\")" 2>/dev/null || echo 0)
  if [ "${n:-0}" = 0 ]; then
    open -na "Google Chrome" --args --app="$2"; sleep 4
    osascript -e "tell application \"Google Chrome\" to set bounds of window 1 to {$3, $4, $5, $6}" >/dev/null 2>&1
  else
    osascript -e "tell application \"Google Chrome\" to set bounds of (every window whose URL of active tab contains \"$1\") to {$3, $4, $5, $6}" >/dev/null 2>&1
  fi
}
place "localhost%3A8765" "$FOX_URL" 0 33 735 956
place "localhost:8091" "$CHAT_URL" 735 33 1470 410
ok "Foxglove (left half) and the chat page (top right)"

echo
say "Ready. Start your screen recording now (Cmd+Shift+5 → Record Entire Screen → Record), then press Enter here."
echo "  Gazebo opens at the bottom right; the drone takes off about 30 s after Enter. Ask in the chat as it flies."
read -r _

# ---------------------------------------------------------------- fly
osascript -e 'tell application "System Events" to set visible of application process "Terminal" to false' >/dev/null 2>&1
osascript -e 'tell application "Google Chrome" to activate' >/dev/null 2>&1
GARDIAN_GUI_CONFIG="$ROOT/config/gui-recording.config" "$ROOT/start.sh" < /dev/null > "$LOG/start.log" 2>&1 &
SIM=$!
for _ in $(seq 1 90); do grep -q "is running" "$LOG/start.log" 2>/dev/null && break; sleep 1; done
"$ROOT/tools/cam_stream.sh" > "$LOG/cam.log" 2>&1 &
CAM=$!
for _ in $(seq 1 900); do
  grep -q "Landed" "$LOG/start.log" 2>/dev/null && break
  kill -0 "$SIM" 2>/dev/null || break
  sleep 1
done
sleep 8                                                    # the report opens in the browser
osascript -e 'tell application "System Events" to set visible of application process "Terminal" to true' \
          -e 'tell application "Terminal" to activate' >/dev/null 2>&1
echo
say "Flight done: stop your screen recording."
grep -a -E "Landed|Report" "$LOG/start.log" | sed 's/^/  /'
J 'docker logs querra-ros 2>&1 | grep -E "ALERT #|re-fly: alert #|re-fly: finished"' | sed -E 's/.*\]: /  /'
