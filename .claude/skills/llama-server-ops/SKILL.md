---
name: llama-server-ops
description: How to build llama.cpp at a pinned commit on Apple Silicon, run llama-server with the protocol's fixed flags, send deterministic requests (seed, cache_prompt, n_probs, grammar), read /slots telemetry, and diagnose nondeterminism. Use in Phases 0-2 and whenever the server misbehaves.
---
# llama-server operations (macOS / Metal)

## Build (pinned)
```bash
git clone https://github.com/ggml-org/llama.cpp third_party/llama.cpp
cd third_party/llama.cpp && git checkout dd099a6bf30c50627f6ae18915fbb687539a704d   # revizyon reference commit
cmake -B build -DGGML_METAL=ON -DCMAKE_BUILD_TYPE=Release && cmake --build build -j --target llama-server
./build/bin/llama-server --version
```
If that commit fails to build or lacks needed features, pick the nearest release tag that works, record it and why in
`docs/DECISIONS.md` and `docs/ENVIRONMENT.md`. Never `brew upgrade` mid-project; the binary is ours.
Always verify flag names with `llama-server --help` at the pinned commit — names change between versions.

## Fixed server flags (identical for S0 and S1)
`-m models/<file>.gguf --parallel 4 -c <4*8192> -t <perf cores> -ngl 99 --port 8080 --metrics --slots`
(+ `--jinja` if using the model's chat template; + whatever the pinned version needs to expose `/slots`).
Write the full command to `runs/<block>/server_cmd.txt` and hash it (`flags_hash`). Restart the server between blocks; warm up with 2 throwaway requests (log them, domain `calib`).

## Request (native `/completion`)
```json
{"prompt": "<rendered>", "n_predict": 256, "temperature": 0.0, "top_p": 1.0, "seed": <per-call seed>,
 "cache_prompt": false, "n_probs": <fixed N>, "samplers": [<fixed chain>], "grammar" | "json_schema": <fixed>,
 "stop": [<fixed>], "id_slot": <optional fixed>}
```
D1: `temperature 0.7, top_p 0.95`, same sampler chain listed explicitly. `n_probs` is the SAME value in every cell (calibrate on/off separately).
Render prompts once via `/apply-template` (or local jinja, Phase 0 decision) and hash the exact string sent.

## Telemetry
- `GET /slots` → per-slot `is_processing`/state, n_ctx, id_task. Poll every ~100 ms during a focal call in a separate thread; store counts of processing slots.
- `GET /metrics` (Prometheus) → requests processing/deferred, tokens/s. Snapshot before/after each focal episode.
- Slot reset between focal episodes: `POST /slots/<id>?action=erase` if supported at the pinned commit; otherwise document.

## Nondeterminism diagnosis checklist (when D0·S0·E0 replays differ)
1. Are the *prompts* identical? Compare `prompt_sha256` per step first — differences here are agent/env bugs, not server.
2. `cache_prompt` really false in the request body actually sent? (log raw request JSON for the sanity run)
3. Same slot used? Try pinning `id_slot` / erasing slots between runs.
4. Threads fixed (`-t`), no other heavy process (check `top -l 1`), power mode stable (plugged in).
5. `n_probs` 0 vs N, grammar on vs off — does either change outputs?
6. `--parallel 1` vs `4` while idle.
7. Metal vs CPU (`-ngl 0`) for one prompt — record, don't switch the protocol.
Record each check's outcome in `docs/CALIBRATION.md`. A found source is itself a finding; never "fix" by removing logging silently.

## Model choice notes
3–4B instruct, thinking mode disabled (for Qwen3 use the -Instruct-2507 non-thinking variant or the documented switch). Q8_0 if RAM ≥16 GB else Q4_K_M.
Store `models/<file>`, compute `shasum -a 256`, write to ENVIRONMENT.md. Models never enter git.
