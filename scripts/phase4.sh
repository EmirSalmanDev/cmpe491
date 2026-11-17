#!/usr/bin/env bash
# Phase 4 long run: pilot (96) -> difficulty calibration (96) -> closed-loop load re-check on hard main tasks (16).
# Run: nohup caffeinate -dimsu scripts/phase4.sh > runs/phase4.out 2>&1 &
set -uo pipefail
cd "$(dirname "$0")/.."
scripts/serve.sh status >/dev/null 2>&1 || scripts/serve.sh start
for c in pilot difficulty loadcheck; do
  echo "=== [$(date '+%F %T')] $c"
  uv run python -m agentvar.runner.matrix --config "configs/$c.yaml" || echo "runner $c exited $?"
  uv run python -m agentvar.runner.integrity "$c" > /dev/null; echo "integrity $c exit $?"
done
echo "=== [$(date '+%F %T')] DONE"
