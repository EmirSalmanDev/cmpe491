#!/usr/bin/env bash
# Start llama-server with the protocol's FIXED flags (PROTOCOL §2). Identical for S0 and S1.
# Usage: scripts/serve.sh [start|stop|status]   env: MODEL (gguf path), PORT (default 8080), PARALLEL (calibration only)
set -euo pipefail
cd "$(dirname "$0")/.."
BIN=third_party/llama.cpp/build/bin/llama-server
MODEL="${MODEL:-models/Qwen_Qwen3-4B-Instruct-2507-Q8_0.gguf}"
PORT="${PORT:-8080}"
PARALLEL="${PARALLEL:-4}"          # protocol: 4. --parallel 1 only for separate calibration.
SLOT_CTX=8192
THREADS=4                          # = hw.perflevel0.physicalcpu on this machine (Apple M5, 4 performance cores)
RUNDIR="${RUNDIR:-runs/server}"
PIDFILE="$RUNDIR/llama-server.pid"
mkdir -p "$RUNDIR"

# Remove any LLAMA_ARG_* env overrides: every setting must come from the flags below.
for v in $(env | grep -o '^LLAMA_ARG_[A-Z_]*' || true); do unset "$v"; done

FLAGS=(
  -m "$MODEL"
  --host 127.0.0.1 --port "$PORT"
  --parallel "$PARALLEL" -c $((PARALLEL * SLOT_CTX)) --no-kv-unified
  -t "$THREADS" -tb "$THREADS" -ngl 99 -fa on -b 2048 -ub 512
  --seed 0                         # server default seed; every focal request sends its own per-call seed
  --cont-batching --no-context-shift
  --cache-ram 0 --no-cache-idle-slots --cache-reuse 0
  --jinja --reasoning off
  --metrics --slots
)

cmd_status() {
  if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    curl -sf "http://127.0.0.1:$PORT/health" && echo " (pid $(cat "$PIDFILE"))"
  else echo "not running"; return 1; fi
}

case "${1:-start}" in
  start)
    if cmd_status >/dev/null 2>&1; then echo "already running (pid $(cat "$PIDFILE"))"; exit 0; fi
    printf '%q ' "$BIN" "${FLAGS[@]}" > "$RUNDIR/server_cmd.txt"; echo >> "$RUNDIR/server_cmd.txt"
    # flags_hash: sha256 of the flag list with the model path replaced by its basename (path-independent)
    printf '%s\n' "${FLAGS[@]}" | sed "s#^$MODEL\$#$(basename "$MODEL")#" | shasum -a 256 | cut -d' ' -f1 > "$RUNDIR/flags_hash.txt"
    nohup "$BIN" "${FLAGS[@]}" > "$RUNDIR/llama-server.log" 2>&1 &
    echo $! > "$PIDFILE"
    for _ in $(seq 1 120); do
      if curl -sf "http://127.0.0.1:$PORT/health" >/dev/null; then
        echo "llama-server up on :$PORT (pid $(cat "$PIDFILE")), flags_hash $(cat "$RUNDIR/flags_hash.txt")"; exit 0; fi
      kill -0 "$(cat "$PIDFILE")" 2>/dev/null || { echo "server died; see $RUNDIR/llama-server.log"; tail -20 "$RUNDIR/llama-server.log"; exit 1; }
      sleep 1
    done
    echo "health check timed out"; exit 1 ;;
  stop)
    [ -f "$PIDFILE" ] && kill "$(cat "$PIDFILE")" 2>/dev/null && echo "stopped" || echo "not running"
    rm -f "$PIDFILE" ;;
  status) cmd_status ;;
  *) echo "usage: $0 [start|stop|status]"; exit 2 ;;
esac
