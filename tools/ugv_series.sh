#!/usr/bin/env bash
# Runs N ground-robot repeat patrols in a row, unattended, and scores each one (the 9-of-10 goal in docs/ugv.md).
#
#   tools/ugv_series.sh [N] [JETSON] [LAUNCH ARGS]   N patrols (default 8), JETSON = user@host (default: $QUERRA_JETSON)
#   tools/ugv_series.sh 10 <user>@<jetson-ip> detect:=true   ... with the fence detector and alerts on the Jetson
#
# Each patrol starts clean: a fresh simulation on the Mac (./ugv.sh headless, at low CPU priority) and a fresh ROS 2
# launch on the Jetson that localises against the saved map and follows the taught route (slam:=localization
# pose:=slam; teach first with slam:=mapping). A patrol that has not ended after 25 minutes counts as failed.
# Each run is scored with tools/ugv_eval.py (summary.json in its run/ugv/<time>/ folder); the series summary goes to
# run/ugv/series-<time>.txt. Ctrl+C stops both sides.
#
# UGV_FENCE_LOOK=steel (as ./ugv.sh) runs the series on a fence of real steel wire; pass the map taught on it too,
# e.g. map:=/ws/maps/forest-steel.
# Over Tailscale (the Jetson away from the Mac's network): MAC_IP=<the Mac's Tailscale IP> is the address the Jetson
# connects back to, and JETSON_SSH_OPTS="-o HostKeyAlias=<its LAN address>" checks the Jetson's key under its LAN entry.
# Keep the Mac on power with the lid open: the script holds off idle sleep, but a closed lid still sleeps the Mac.
# A patrol during which the simulation stopped for more than 30 s (the Mac slept) is reported as such, not scored,
# and ends the series.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
N=${1:-8}
J=${2:-${QUERRA_JETSON:?pass the Jetson as user@host, or set QUERRA_JETSON}}
EXTRA="${*:3}"
SSH=(ssh -i "$HOME/.ssh/querra_jetson_ed25519" -o UserKnownHostsFile="$HOME/.ssh/known_hosts_querra" -o ConnectTimeout=10 ${JETSON_SSH_OPTS:-})
IP=${MAC_IP:-$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1)}
OUT="$ROOT/run/ugv/series-$(date +%Y%m%d-%H%M%S).txt"
mkdir -p "$ROOT/run/ugv"
cd "$ROOT" || exit 1
command -v caffeinate >/dev/null && { caffeinate -i -s -w $$ & }    # no idle sleep while the series runs

cleanup() { "${SSH[@]}" "$J" 'cd /ssd/querra/ros2 && ./ros.sh stop' >/dev/null 2>&1; ./ugv.sh stop >/dev/null 2>&1; }
trap 'echo; echo "stopping"; cleanup; exit 1' INT TERM

LOOK=${UGV_FENCE_LOOK:-classic}
echo "series of $N repeat patrols, Mac $IP, Jetson $J, fence $LOOK${EXTRA:+ ($EXTRA)} -> $OUT" | tee "$OUT"
ok=0
for i in $(seq 1 "$N"); do
  cleanup; sleep 3
  : > run/ugv_session.log
  nice -n 10 ./ugv.sh headless > run/ugv_session.log 2>&1 &
  for _ in $(seq 1 90); do grep -q "serving the robot" run/ugv_session.log 2>/dev/null && break; sleep 2; done
  dir=$(sed -n 's/.*log \(run\/ugv\/[0-9-]*\).*/\1/p' run/ugv_session.log | head -1)
  if [ -z "$dir" ]; then echo "#$i: the simulation did not start" | tee -a "$OUT"; continue; fi
  "${SSH[@]}" "$J" "cd /ssd/querra/ros2 && ./ros.sh ugv tcp://$IP:5611 pose:=slam slam:=localization $EXTRA" >/dev/null 2>&1 \
    || { echo "#$i: the Jetson launch failed" | tee -a "$OUT"; continue; }
  end=$(( $(date +%s) + 1500 ))
  until grep '"src":"patrol"' "$dir/log.jsonl" 2>/dev/null | tail -1 | grep -qE '"state":"(done|blocked|stopped)"' \
        || [ "$(date +%s)" -gt "$end" ]; do sleep 5; done
  case " $EXTRA " in *" slam:=mapping "*)    # teach: ugv_patrol saves the map and route 10 s after "done"; wait for both
    m=$(printf '%s\n' $EXTRA | sed -n 's|^map:=/ws/|/ssd/querra/ros2/|p' | tail -1); m=${m:-/ssd/querra/ros2/maps/forest}
    "${SSH[@]}" "$J" "for _ in \$(seq 1 45); do [ -n \"\$(find $m.route.json $m.posegraph -newermt '3 minutes ago' \
        2>/dev/null | sed -n 2p)\" ] && sleep 3 && exit 0; sleep 2; done; exit 1" \
      || echo "#$i: the taught map was not saved to $m" | tee -a "$OUT" ;;
  esac
  python3 tools/ugv_eval.py "$dir" --json > "$dir/eval.txt" 2>&1
  line=$(python3 - "$dir/summary.json" "$dir/log.jsonl" <<'PY'
import json, sys
walls = []                                     # the simulation's own clock: truth samples come ~4.5 times a second
try:
    for l in open(sys.argv[2]):
        if '"k":"truth"' in l:
            walls.append(json.loads(l)["wall"])
except (OSError, ValueError):
    pass
frozen = sum(b - a for a, b in zip(walls, walls[1:]) if b - a > 30)
if frozen:
    print("the Mac slept: the simulation stopped for %.0f s in all, not scored" % frozen); sys.exit()
try:
    p = json.load(open(sys.argv[1]))["patrols"][-1]
except (OSError, ValueError, IndexError, KeyError):
    print("no score"); sys.exit()
r, x = p["route"], p["route"]["cross_track_m"]
s = p.get("localisation_error_m", {}).get("slam", {})
a = p.get("alerts") or {}
print("%s | %.1f%% in %.0f s | off route p95 %s m, max %s m | SLAM median %s m, max %s m | link gaps %s | stops %s | faults in view %s%s" % (
    p["result"], r["completion_pct"], r["duration_s"], x["p95"], x["max"], s.get("median"), s.get("max"),
    s.get("link_gaps_over_1s"), p.get("obstacle_stops"), p.get("faults_seen"),
    " | alerts: %d of 5 found, %d false%s" % (a["faults_found"], a["false"], "".join(
        " (missed %s, %s of %s steps)" % (f["id"], f.get("steps_with_its_class"), f.get("steps_in_view"))
        for f in p["faults_in_view"] if f["id"] not in a["found"])) if a.get("count") else ""))
PY
)
  case "$line" in done*) ok=$((ok + 1)) ;; esac
  echo "#$i $(basename "$dir"): $line" | tee -a "$OUT"
  case "$line" in "the Mac slept"*)
    echo "stopping the series after $i of $N: the Mac slept (keep it on power with the lid open)" | tee -a "$OUT"
    N=$((i - 1)); break ;;
  esac
done
cleanup
echo "completed the loop in $ok of $N patrols" | tee -a "$OUT"
