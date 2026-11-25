#!/usr/bin/env bash
# Launch (or resume) the preregistered main block in the background (docs/HANDOFF_PHASE6.md, step E).
# Usage: scripts/start_main.sh        Monitor with scripts/watch_run.sh main
# Refuses to start on modified tracked files or when runs/main was started at a different Git commit,
# because integrity requires one clean git_sha for the whole block.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.local/bin:$PATH"
OUT=runs/main

[ "$(uname -s)/$(uname -m)" = Darwin/arm64 ] || { echo "main requires Apple Silicon / Metal" >&2; exit 2; }
if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
  echo "tracked files are modified; the main block needs a clean tree:" >&2
  git status --short --untracked-files=no >&2
  exit 2
fi
if [ -f "$OUT/PID" ] && kill -0 "$(cat "$OUT/PID")" 2>/dev/null; then
  echo "main runner already running (pid $(cat "$OUT/PID"))"
  exit 0
fi
head_sha="$(git rev-parse HEAD)"
if [ -f "$OUT/config_used.json" ]; then
  prev_sha="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["git_sha"])' "$OUT/config_used.json")"
  if [ "$prev_sha" != "$head_sha" ]; then
    echo "runs/main was started at $prev_sha but HEAD is $head_sha; resume only at the same commit" >&2
    exit 2
  fi
fi

scripts/serve.sh start
mkdir -p "$OUT"
echo "[$(date '+%F %T')] start_main.sh launch at $head_sha" >> "$OUT/runner.out"
nohup caffeinate -dimsu uv run --locked python -u -m agentvar.runner.matrix --config configs/main.yaml \
  >> "$OUT/runner.out" 2>&1 &
echo $! > "$OUT/PID"
sleep 10
if ! kill -0 "$(cat "$OUT/PID")" 2>/dev/null; then
  echo "runner exited immediately; last lines of $OUT/runner.out:" >&2
  tail -20 "$OUT/runner.out" >&2
  exit 1
fi
echo "main runner started (pid $(cat "$OUT/PID")); monitor with scripts/watch_run.sh main"
