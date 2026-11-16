#!/usr/bin/env bash
# Phase 2 calibration package (PROTOCOL §5 a-e). Resumable per check (episodes). Domain calib.
# Run: nohup caffeinate -dimsu scripts/calib.sh > runs/calib/calib.out 2>&1 &
set -euo pipefail
cd "$(dirname "$0")/.."
C="uv run python -m agentvar.runner.calib"
mkdir -p runs/calib
step() { echo "=== [$(date '+%F %T')] $*"; }

scripts/serve.sh stop || true; scripts/serve.sh start
step "(c) long fixed-seed repeats x10"
$C episodes --check repeats --cells D0S0E0 D1S0E1 --repeats 10
step "(a,ref) single-call replay at --parallel 4"
[ -f runs/calib/replay_p4/calls.jsonl ] || $C single --check replay_p4 --mode replay
step "(d) n_probs on/off, single call"
[ -f runs/calib/nprobs/calls.jsonl ] || $C single --check nprobs --mode nprobs
step "(d) n_probs=0 episodes"
$C episodes --check nprobs0 --cells D0S0E0 D1S0E1 --repeats 3 --n-probs 0
step "(b) prior request history, single call"
[ -f runs/calib/history/calls.jsonl ] || $C single --check history --mode history
step "(e) load: S0 reference + S1 at three rates"
$C episodes --check load_s0 --cells D0S0E0 --reps 0 1 2
for r in 0.05 0.1 0.2; do $C episodes --check "load_r$r" --cells D0S1E0 --reps 0 1 2 --rate "$r"; done
step "(e') closed-loop S1 (protocol mode after review M2) + S0/E1 reference"
$C episodes --check load_closed --cells D0S1E0 D0S1E1 --reps 0 1 2 --closed
$C episodes --check load_s0_e1 --cells D0S0E1 --reps 0 1 2
step "(a) --parallel 1 (idle)"
scripts/serve.sh stop; PARALLEL=1 scripts/serve.sh start
$C episodes --check parallel1 --cells D0S0E0 D1S0E1 --repeats 3
[ -f runs/calib/replay_p1/calls.jsonl ] || $C single --check replay_p1 --mode replay
scripts/serve.sh stop; scripts/serve.sh start
step "DONE"
