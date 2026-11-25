#!/usr/bin/env bash
# Wait on a running block for up to MINUTES, then print a status summary and one RESULT line.
# Usage: scripts/watch_run.sh [BLOCK=main] [MINUTES=25]   (meant to run in the background; read-only)
# RESULT: DONE (exit 0) | TICK still running (exit 0) | STALE heartbeat > 10 min (exit 3) |
#         RUNNER_NOT_RUNNING while work remains (exit 4)
set -uo pipefail
cd "$(dirname "$0")/.."
BLOCK="${1:-main}"
MINUTES="${2:-25}"
D="runs/$BLOCK"
STALE_S=600
start=$(date +%s)
end=$((start + MINUTES * 60))

remaining() {
  python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["remaining"])' "$D/progress.json" 2>/dev/null || echo "?"
}
summary() {
  python3 - "$D/progress.json" <<'EOF' 2>/dev/null || echo "progress: (no progress.json yet)"
import json, sys
p = json.load(open(sys.argv[1]))
print(f"progress: {p['done']}/{p['total']} done, remaining {p['remaining']}, eta_min {p.get('eta_min')}, "
      f"infra_error_final {len(p.get('infra_error_final', []))}, time {p.get('time')}")
EOF
  [ -f "$D/HEARTBEAT" ] && echo "heartbeat: $(cat "$D/HEARTBEAT") (age $(hb_age)s)"
  [ -f "$D/runner.out" ] && { echo "runner.out tail:"; tail -3 "$D/runner.out"; }
  echo "thermal: $(pmset -g therm 2>/dev/null | grep -v '^$' | tail -2 | tr '\n' ' ')"
}
hb_age() {
  if [ -f "$D/HEARTBEAT" ]; then echo $(($(date +%s) - $(stat -f %m "$D/HEARTBEAT"))); else echo $(($(date +%s) - start)); fi
}
running() { [ -f "$D/PID" ] && kill -0 "$(cat "$D/PID")" 2>/dev/null; }

while :; do
  if [ "$(remaining)" = 0 ]; then summary; echo "RESULT: DONE"; exit 0; fi
  if ! running; then summary; echo "RESULT: RUNNER_NOT_RUNNING"; exit 4; fi
  if [ "$(hb_age)" -gt "$STALE_S" ]; then summary; echo "RESULT: STALE"; exit 3; fi
  if [ "$(date +%s)" -ge "$end" ]; then summary; echo "RESULT: TICK"; exit 0; fi
  sleep 30
done
