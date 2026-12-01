# Infrastructure and Agent Loop

A short reference for how agentvar serves the model, runs one agent episode, and runs the full experiment.
All values below are taken from the code and configs (file paths in brackets). Results are not covered here;
see `results/` and `paper/`.

## 1. Big picture

```
configs/main.yaml ──► runner/matrix.py ──► runner/episode.py ──► agent/loop.py ──► serving/client.py ──► llama-server
   (24 tasks ×          (schedule, resume,     (one focal episode:    (JSON action        (/apply-template,     (Qwen3-4B Q8_0,
    8 cells × r=6)       heartbeat)            load, telemetry, log)   loop, budgets)       /completion)           Metal, 4 slots)
                                                      │                     │
                                                      │                     └──► env/faults.py (E1 wrapper) ──► env/tools.py (pure tools)
                                                      └──► serving/load.py (S1: 3 background clients)
                                                      └──► tracelog/ (JSONL: step rows + episode row)
```

- **Agent under test:** Qwen3-4B-Instruct-2507, Q8_0 GGUF (sha256 in `docs/ENVIRONMENT.md`), thinking mode off.
- **Claude** wrote the code, tasks, analysis and paper; it is **not** the agent being measured.
- 2×2×2 factors: **D** decoding, **S** server load, **E** environment. One cell = one combination (e.g. `D0S1E1`).

## 2. Serving layer

**Server** — `llama-server` from llama.cpp, pinned commit `dd099a6b…` (build 12413), built with Metal
(`make llama`). Started only through `scripts/serve.sh` (`make server`) with fixed flags, **identical in S0 and S1**:

| Flag group | Values | Why |
|---|---|---|
| Slots / context | `--parallel 4 -c 32768 --no-kv-unified` | 4 slots × 8192 tokens, separate KV per slot |
| Compute | `-t 4 -tb 4 -ngl 99 -fa on -b 2048 -ub 512` | explicit values instead of `auto` defaults |
| Batching | `--cont-batching --no-context-shift` | concurrent requests share batches (this is what S1 exercises) |
| Caching off | `--cache-ram 0 --no-cache-idle-slots --cache-reuse 0` | prompt caches are hidden variability sources |
| Template | `--jinja --reasoning off` | model's own ChatML template, no thinking |
| Telemetry | `--metrics --slots` | `/metrics` and `/slots` endpoints for load measurement |

- `LLAMA_ARG_*` environment overrides are cleared; the full command and a **`flags_hash`** (sha256 of the flag list)
  are written to `runs/server/`. The runner checks it against `expected_flags_hash` in the config.

**Request** — every focal call is built by one function (`agentvar/serving/params.py`) for `POST /completion`:

| Field | D0 (greedy) | D1 (sampling) |
|---|---|---|
| `temperature` / `top_p` | 0.0 / 1.0 | 0.7 / 0.95 |
| Shared in both | sampler chain `top_k, top_p, min_p, temperature`; `top_k=0`, `min_p=0`, all penalties/DRY/XTC/mirostat off; `n_predict=256`; `n_probs=5`; `cache_prompt=false`; per-call `seed`; `json_schema` action constraint | |

- Only temperature/top_p differ between D0 and D1; everything else is identical.
- **Client** (`serving/client.py`): one HTTP request per call, **no hidden retries**. Transport error / 5xx →
  `InfraError`. Context overflow → `context_exceeded` (not an infra error). Each request body is hashed
  (`request_sha256`, canonical JSON).

**Background load (S1)** — `serving/load.py`, closed-loop mode:
- 3 background clients, each sending requests **back-to-back**, so 3 requests are in flight for the whole focal
  episode (independent of episode length, therefore independent of E).
- Prompts come from a fixed pool (`configs/bg_prompts.jsonl`); prompt choice and seeds are drawn from the
  episode's `bg` seed and written to disk **before** the episode. Background requests: temperature 0.7, `cache_prompt=false`.
- S0 = the focal episode alone on the server.

**Telemetry** (`serving/telemetry.py`) — runs in **both** S0 and S1, so measurement overhead is the same:
- `/slots` sampled every 0.1 s during each focal call (number of busy slots), plus one sample just before sending.
- `/metrics` snapshot before and after each episode; the runner waits until the server is idle before and after.

## 3. Agent loop (`agentvar/agent/loop.py`)

Framework-free (no LangChain etc.). One LLM call → one JSON action.

```
messages = [system prompt (with tool list), "Task: <instruction>"]
loop:
  prompt  = /apply-template(messages)                 # model's chat template, rendered by the server
  output  = /completion(prompt, D, seed=H(domain,"decode",task,rep,call_idx), json_schema)
  action  = strict parse → {"tool": str, "args": object}
    parse error  → feed back {"error":"invalid_action"}, retry (≤2 per step) else fail_parse
    "finish"     → run verifier on final state → success / fail_verifier
    other tool   → env.step(action) → observation (canonical JSON) appended to messages
  budgets exceeded → fail_budget
```

| Budget | Value |
|---|---|
| Tool-call attempts (faulted/rejected included) | 12 |
| Parse re-generations per step | 2 |
| LLM calls per episode | 30 |
| Output tokens per call | 256 |

- **Action format:** `{"tool": "<name>", "args": {...}}`; tool name is constrained by a JSON schema enum
  (`tools + finish`). After the 12th attempt the agent may still call `finish`; any other tool ends the episode.
- **History:** assistant turns are stored as the *canonical* JSON of the parsed action (sorted keys), observations
  as `Observation: <canonical JSON>`. Canonical form removes formatting noise from the history.
- **Outcomes:** `success`, `fail_verifier`, `fail_budget`, `fail_parse`, `infra_error`. Nothing is deleted; every
  outcome is logged.
- **Success** is decided only by a code-based final-state verifier (no LLM judge).

## 4. Environment (`agentvar/env/`)

- **Pure tools:** `tool(state, args) -> (new_state, response)`; state is a plain JSON dict; no wall clock, no
  network, no unseeded randomness. A virtual clock (+1 s per attempt) only timestamps attempts.
- **Three domains, 14 tools** (plus `finish`, which is not a tool attempt):
  - files: `list_dir, read_file, write_file, move_file, delete_file`
  - inventory: `list_orders, get_order, get_stock, update_order, refund`
  - calendar: `list_events, create_event, find_free_slot, delete_event`
- Errors are responses, not exceptions (`not_found`, `conflict`, `invalid_args`, …), and leave state unchanged.
- **Tasks:** 24 main tasks (8 per domain) + 4 pilot tasks; each has initial state, instruction, verifier, oracle
  solution and broken solutions (tests).

**E1 perturbation** (`env/faults.py`) — a wrapper *around* the pure tools; E0 = no wrapper effects:
- **Transient faults:** on an eligible (schema-valid) attempt, with probability 0.10, at most 2 per episode, the
  call returns `{"error":"transient","retryable":true}` and the state is not changed. Decision uses
  `unit_float(env_seed, "fault", k)` — deterministic for a given seed.
- **List reordering:** list results are reordered by `sha256(env_seed|identity)` — a fixed order for the whole
  episode; items themselves are unchanged. E0 returns lists in canonical (sorted) order.

## 5. Seeds and reproducibility (`agentvar/seeds.py`)

- `H(domain, stream, *parts) = int(sha256("|".join(parts))[:16], 16) mod (2^31 − 1)`; Python `hash()` is never used.
- **Domains** (disjoint): `calib, pilot, main, diag, c2`. **Streams:** `decode, env, bg, order, sim`.
- Per episode: `env = H(d,"env",task,rep)`, `bg = H(d,"bg",task,rep)`; per LLM call: `H(d,"decode",task,rep,call_idx)`.
- **Common random numbers:** the same (task, rep) gets the same seeds in all 8 cells, so cells differ only by the
  intervention.

## 6. Experiment runner (`agentvar/runner/`)

- **`matrix.py`** — main block = 24 tasks × 8 cells × r=6 = 1152 episodes (`configs/main.yaml`).
  - Block = repetition index; inside block r the (task, cell) pairs are shuffled with `H(domain,"order",r)`.
  - Schedule written once to `runs/<name>/schedule.json`; the runner **resumes** from the log.
  - `infra_error`: unit re-run with the same seeds (max 3 attempts, all rows kept).
  - `HEARTBEAT` every 30 s, `progress.json` after each episode; server restart checks the flags hash.
  - Pilot/main/diag/c2 require a **clean git tree** (one `git_sha` per block).
- **`episode.py`** — one focal episode at a time:
  wait idle → metrics → (S1) write schedule, start 3 background clients, 1 s lead → run agent (slot sampling
  on each call) → (S1) stop and drain background → wait idle → metrics → write episode row.
- **`integrity.py`** (`make check-integrity BLOCK=main`) — checks: all units present, no duplicates, seeds equal
  recomputed `H(...)`, uniform provenance (config hash, git sha, model sha, flags hash), clean tree, S1 load rule
  (loaded share ≥ 80 % overall and in the second half; E0/E1 mean-active difference ≤ 0.25).
- **`sanity.py`** (`make sanity`) — D0·S0·E0 determinism check.

## 7. Logging (`agentvar/tracelog/`, PROTOCOL §6)

JSONL, schema version 2, canonical JSON. Every row has a header: `run_id, config_hash, git_sha, model, server,
domain, block, cell, task_id, rep, attempt`.
- **Step row** (one per LLM call): seeds, `prompt_sha256`, `request_sha256`, completion text + tokens + top-5
  logprobs, parse result, tool call, observation (+ `fault`, `list_permuted`), serving telemetry (slot id, timings,
  busy-slot samples, background in-flight), virtual time.
- **Episode row:** outcome, success, counts (tool attempts, LLM calls, tokens, faults), canonical action sequence,
  verifier details, load info (idle waits, metrics, background request/error counts).
- Archived as `runs/main/*.jsonl.gz` with sha256 in `runs/MANIFEST.json`.

## 8. Hardware and software

| Item | Value |
|---|---|
| Main run machine | MacBook Pro, Apple M5 (4 performance + 6 efficiency cores), 16 GB — deviation from the preregistered MacBook Air (same chip, one machine for the whole block; `docs/DECISIONS.md`) |
| Backend | Metal, all layers on GPU (`-ngl 99`) |
| Python | 3.12 via `uv`; no R |
| Model file | not in git; sha256 recorded and checked |

## 9. Main commands

```bash
make llama && make models && make server   # build, fetch model, start server with fixed flags
make sanity                                # determinism check
make run CONFIG=configs/main.yaml          # main block (resumes)
make check-integrity BLOCK=main
make analysis                              # frozen confirmatory analysis → results/
make reproduce                             # rebuild results + paper from archived logs (no model needed)
```
