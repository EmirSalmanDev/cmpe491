---
name: experiment-ops
description: Running multi-hour experiment blocks on macOS safely - caffeinate/nohup launch, heartbeat and progress files, resume semantics, infra_error policy, integrity checks and log archiving. Use for calibration, pilot, main and diagnostic runs.
---
# Long experiment operations (macOS)

## Launch
```bash
mkdir -p runs/$BLOCK
nohup caffeinate -dimsu uv run agentvar run --config configs/$BLOCK.yaml --block $BLOCK \
  > runs/$BLOCK/runner.out 2>&1 &
echo $! > runs/$BLOCK/PID
```
- Use the Bash tool with `run_in_background: true` for the launch, then poll; do not hold the session in a foreground command for hours.
- The server runs in its own `nohup caffeinate` process (`make server`), log to `runs/$BLOCK/server.log`.
- Tell the user once: keep the Mac on power, lid open (or clamshell with external display), no heavy apps, no OS updates.

## Runner contract (implement in `agentvar/runner/matrix.py`)
- Unit of work = `(domain, block, task_id, cell, rep)`; completed iff an `episode` summary line exists in `runs/$BLOCK/episodes.jsonl`.
- On start: load completed set, skip them; order remaining work by the precomputed randomized schedule (`runs/$BLOCK/schedule.json`, written once, never regenerated).
- Writes `HEARTBEAT` (ISO time + current unit) every 30 s and `progress.json` (done/total per cell, ETA).
- Per focal episode: reset env, drain background queue, (S1) start background schedule, run, stop background, drain, write summary.
- `infra_error` (server down, HTTP 5xx, timeout): restart server if needed, re-run the same unit with the same seeds; keep both records (`attempt` field). Max 3 attempts, then mark `infra_error_final` and continue; report it.
- Never delete or rewrite existing lines; append-only with fsync.

## Monitoring loop (for the agent)
Every ~20–30 min: `cat runs/$BLOCK/progress.json`, check HEARTBEAT age, `tail -5 runner.out`, `ps -p $(cat PID)`.
Stale > 10 min → inspect, restart, resume. Keep intervention notes in the session and write them to PROGRESS.md only after
the block is archived: while a clean-tree block (main/pilot/diag/c2) runs, no tracked file may change and nothing is committed
(integrity requires one clean git_sha). For the main block use `scripts/start_main.sh` and `scripts/watch_run.sh main 25`
(see docs/HANDOFF_PHASE6.md).

## Integrity check (`make check-integrity BLOCK=...`)
- Expected unit count = tasks × cells × reps; missing/duplicate units listed.
- Seeds in logs equal `H(...)` recomputation (CRN check across cells).
- Every step line has config_hash, git_sha, model sha, flags_hash equal to block constants.
- S1 evidence: fraction of focal LLM calls with ≥2 processing slots; S0: fraction with >1 (should be ~0).
- Outcome distribution per cell; infra_error counts.
Output `runs/$BLOCK/INTEGRITY.md`; non-zero exit on failure.

## Archiving
`gzip -k` JSONL, write `runs/MANIFEST.json` (path, sha256, bytes, lines). Files >90 MB → `gh release create data-<block>-v1 <files>`; keep only MANIFEST + small files in git.
