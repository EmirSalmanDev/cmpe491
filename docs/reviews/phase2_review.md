# Phase 2 gate review — S1 load, /slots telemetry, calibration package

Reviewer: methodology-reviewer (independent; did not write this work). Branch `phase/2-serving` @ `b8bf97f`.
Scope: PLAN.md Faz 2 (PLAN.md:66-79). Checklist items 1-4, 7, 8; items 5-6 only for CALIBRATION.md wording.
Evidence: code read listed below, `uv run pytest -q` → 225 passed, raw-log spot checks in `runs/calib/*`.

Severity scale: **HIGH** = invalidates main contrast/claim (BLOCK); **MED** = must be resolved before the Phase 5 freeze;
**LOW** = fix when convenient / document.

---

## 1. Factor isolation (S0 vs S1) — OK

- Server flags identical for both S levels: `scripts/serve.sh:19-29`; every S0/S1 calib check copied the same
  `server_cmd.txt` (md5 `7603930…` for `load_s0` and all `load_r*`; only `parallel1`/`replay_p1` differ, as intended).
- Request body identical in both levels (`agentvar/serving/params.py:60-85`): same sampler chain, `n_probs=5`,
  `json_schema`, `cache_prompt=false`; S is not an input to the body builder.
- Pre/post episode procedure symmetric (`agentvar/runner/episode.py:90-92, 152-153`): `wait_idle` + `/metrics` in both.
  Only S1-specific steps are the manipulation itself (bg start, `lead_s` sleep, drain: `episode.py:95-107, 147-151`).
- Cache policy not mixed in: `--cache-ram 0 --no-cache-idle-slots --cache-reuse 0` + `cache_prompt=false` in both;
  history check (b) 18/18 identical supports that preceding requests do not leak.
- **Note (LOW, L1):** under S1 the focal request lands in different slots (`load_s0`: slot 0 ×27; `load_r0.05`:
  slots 0/1/3 = 13/9/5). Slot id is therefore a *mediator* of S, not a settings confound, and the overlap test
  (`runs/calib/overlap`, focal always slot 0, drift 18/18 under overlap, 0/18 idle) shows the logprob shift arises from
  concurrency even with the slot held fixed. An idle "same prompt in slot k≠0" check was not run; mention in limitations
  or add a 1-minute calib check.

## 2. Hidden variability — OK with notes

- No Python `hash()`; seeds via sha256 (`agentvar/seeds.py:26-33`). Background schedule RNG is
  `random.Random(f"{bg_seed}|client|{c}")` (`agentvar/serving/load.py:51`): string seeding is sha512-based and
  independent of `PYTHONHASHSEED` → deterministic. OK.
- No hidden retries in the focal client (`agentvar/serving/client.py:108-113`, `InfraError` surfaces). OK.
- Wall clock enters only (i) timing logs and (ii) the realised S1 load (Poisson arrivals at nominal wall times,
  `load.py:93-95`; `lead_s` sleep `episode.py:104`). See (c) below.
- Telemetry polling is identical in S0 and S1 (`client.py:107-119`, `telemetry.py:50-61`; `SlotSampler` is always
  attached, `episode.py:53-54`). OK.
- **L2 (LOW):** `serving.queue_wait_ms` (PROTOCOL.md:86-87, `agentvar/tracelog/schema.py:78`) is never populated for focal
  steps (`episode.py:125-131`). With `--parallel 4` and ≤3 bg clients the focal request can never queue for a slot, so it
  is 0 by construction — log it as 0 (or document) rather than leave `null`, so the schema field is not silently empty.
- **L3 (LOW):** selected rate lives as a code default (`episode.py:31`, 0.05) while `configs/calib.yaml:16` still says
  `rate_per_s: 0.1` (overridden by `--rate` in calib, so calib data are correct). For main/pilot put the rate explicitly in
  the YAML so it enters `config_hash`; a config that copies the calib `load:` block would silently run at 0.1.

## 3. Seeds / CRN — OK

- `episode_seeds(domain, task, rep)` has no cell component (`seeds.py:42-47`) → env and bg seeds shared by all 8 cells of
  a (task, rep); bg nominal schedule identical across the four S1 cells (`episode.py:97`). Decode seed per
  (domain, task, rep, call_idx) (`seeds.py:50-52`, `episode.py:144`). CRN preserved.
- Domain whitelist enforced (`seeds.py:11, 28-29`); calibration runs pass `domain="calib"` (`runner/calib.py:59`);
  single-call seeds `H("calib","decode","single",i,0)` (`calib.py:91`). No reuse of calib data for selection of anything
  except the pre-declared load criterion.
- **L4 (LOW):** PROTOCOL.md:43 specifies arrivals from `H(domain,"bg",task,rep,k)`; implementation derives one stream per
  client from `H(domain,"bg",task,rep)` via `random.Random` (`load.py:51-56`). Equivalent in determinism and CRN, but a
  letter-level deviation — record in DECISIONS (row 27 does not mention it) before the freeze, or align PROTOCOL text.

## 4. E1-v3 — not in scope this phase (no change since Phase 1). n/a

## (a) Background-rate selection

- **Rule predates data — partially verifiable.** The criterion "≥80 % of focal calls with ≥2 active slots and ≤2× S0
  duration" is in PLAN.md:75, committed 2026-11-16 21:22 (`8f5632c`), before the load runs (files 23:40-23:42). The
  operationalisation (median of samples) and the "lowest qualifying rate" tie-break (DECISIONS.md:28) were committed only
  together with the results (`4614c02`, 00:00). **L5 (LOW):** provenance of the tie-break cannot be shown from git. It is
  immaterial here because all candidates score 100 % under both the median and the all-samples definition and have
  near-identical duration ratios (1.26/1.24/1.26), but for Phase 4/5 rules: commit the rule *before* the run.
- **Applied as written:** `agentvar/reports/calib_select.py:21-24` implements exactly DECISIONS.md:28; spot check from raw
  logs reproduces 27/27 loaded calls at each rate, 0/27 at S0, 0 bg errors, `active_at_start` 2-3 in S1.
- **Adequacy — ISSUE M1 (MED, resolve before freeze).** The evidence shows the S1 machinery applies load, but it does
  **not** discriminate between rates: of 21 bg requests at 0.05/s, 18 are the three t=0 arrivals of the six episodes and
  only 3 have nominal time >0; bg requests last median 12.4 s (max 22 s) while focal episodes last 10.6-16.8 s. So every
  calibration episode lived entirely inside the t=0 burst; the rate parameter was essentially never exercised, and "lowest
  rate" was chosen among indistinguishable designs. At 0.05/s/client (mean gap 20 s) a long main episode (7-10 steps,
  E1 up to 12 attempts) will move from the burst regime (~3.8 active slots) to a sparser steady state (rough estimate
  ~60 % per-client busy fraction). CALIBRATION.md:71 and :99-100 acknowledge this, and the pilot re-check rule is
  pre-declared (DECISIONS.md:29). See M2 for why this matters for theta specifically.

## (b) Mechanism observation and claim strength — OK (wording), with a design note

- CALIBRATION.md:73-91 labels it "keşifsel kalibrasyon gözlemi", scopes it to "bu sürüm/donanım", contrasts with an idle
  control (81 pairs, 0 non-zero drift) and an overlap test with the slot fixed — the "not batch-invariant" statement is
  supported at the scope claimed. The causal story ("argmax not flipped because the model is confident; S effect will
  depend on small-margin decision points") is explicitly marked a hypothesis, and a null S effect is declared a valid
  §8 result (CALIBRATION.md:90-91). No outcome-hacking: DECISIONS.md:30 states the drift was not used for rate selection.
- **L6 (LOW):** "seçilen tokenların logprob'u ≈0" (CALIBRATION.md:88) is a quantitative statement with no number in
  `results/calib/summary.json`; either compute it (e.g. median chosen-token logprob / median top-1 vs top-2 margin) or
  drop the parenthetical. Same for the qualitative note hard-coded in `calib_select.py:26-30` (the "t=0 burst dominates"
  claim is true per raw logs, 18/21, but should be a computed number).
- **L7 (LOW, wording):** CALIBRATION.md:54 infers "S0/S1 not confounded with a settings difference" from the
  `--parallel 1` vs `4` test. The non-confounding follows from identical flags at both S levels (point 1), not from that
  test; rephrase.
- **Design consequence before freeze (no outcome-hacking needed):** do *not* raise the rate to provoke divergence. The
  legitimate pre-freeze actions are load-side only: resolve M2, and make sure the Phase 4 known-p simulation includes the
  realistic "sparse divergence / theta≈0" scenario so that the §8 "Hassas sınır" class is reachable at the chosen r
  (otherwise a null result will be "Sonuçsuz" by design). Optionally pre-register the token-level descriptive measures
  already in PROTOCOL §7 RQ3 (share of focal calls with non-zero logprob shift; top-1/top-2 margin at divergence) as
  descriptive, not confirmatory.

## (c) Telemetry symmetry, wall-clock dependence — OK as part of S, with M2

- Symmetry: confirmed (point 2). S0 at-start/samples all 1; S1 2-3.
- Wall-clock dependence of the realised load (Poisson timing, `lead_s`, drain, thermal throttling on a fanless Air,
  ENVIRONMENT.md:15) is acceptable **as part of the S1 treatment** provided S1 is defined in the paper as "a nominal
  seeded arrival process whose realised overlap is logged", and realised load is reported per cell. S1 episodes are not
  bit-replayable; that is inherent and must be stated.
- **ISSUE M2 (MED, resolve before Phase 5 freeze).** Because the load is front-loaded (t=0 burst) and then decays, the
  load *dose* a focal call receives depends on when the call happens, i.e. on episode length — which differs by E (faults
  add attempts, reordered lists change paths) and by D. With CRN the nominal schedule is the same across E0/E1, but E1
  calls are shifted later into the sparser regime. Hence the S1-vs-S0 contrast at E1 and at E0 may apply different
  realised doses, and `theta` would mix "load effect modified by perturbation" with "perturbation changes load exposure".
  The randomised total-effect interpretation stays valid, but the headline interpretation of C1 would be weakened.
  Fix options (choose on load data only, e.g. pilot `/slots` traces, never on divergence): (i) start the bg process at
  t=−W (warm-up, e.g. W≈60 s or ≥3 mean service times) so the focal episode sees an approximately stationary process;
  (ii) closed-loop clients (constant concurrency); (iii) at minimum pre-register a manipulation check: realised mean active
  slots per focal call and loaded-call share in S1 by E level (and by call index), reported next to theta. The pilot
  criterion should also be evaluated on the *late* calls of long episodes, not just pooled.
- Related: Phase 4 difficulty calibration is S0-only (PLAN.md:106), so main-task load evidence will come from just 4
  pilot tasks. Ensure at least some long (7-10 step) tasks run at S1 in the pilot domain before fixing the rate.

## 7. Integrity — OK with notes

- All CALIBRATION.md numbers are generated from `results/calib/summary.json` by `agentvar/reports/calib_doc.py`; spot
  checks (27/27 loaded, 0/27 S0, 21/22/25 bg requests, 0 errors, outcome counts) match raw logs. Only design constants
  (×3, ×10, "3 oran × 2 görev × 3 rep", 100 ms) are literal.
- **L8 (LOW):** `runs/calib/overlap_crashed_attempt1/` (1 call record, then abort) is not mentioned in CALIBRATION.md,
  PROGRESS or DECISIONS. Not dropped data in an analysis sense, but per rule 5 list it ("1 aborted attempt, re-run in
  `overlap`, cause …").
- **L9 (LOW):** all calib checks except `repeats` were logged with `git_sha = d90cb98…-dirty`. The committed diff
  d90cb98→4614c02 touches only the overlap mode, reports and the `DEFAULT_LOAD` default (overridden by `--rate`), so the
  episode path is unaffected; but for pilot/main the runner should refuse to start on a dirty tree.
- No silently dropped episodes: outcomes per check (success/fail_verifier) all present; no infra_error.

## 8. Reproducibility — OK for this phase

- llama.cpp commit, model SHA, uv/Python pinned (ENVIRONMENT.md:23-29, 53; `uv.lock`, `.python-version`); bg pool SHA in
  DECISIONS.md:26; `make calib` / `make calib-report` exist (Makefile:47-56) and include the overlap step.
  `make reproduce` is not expected until the analysis phase.

## 5-6. CALIBRATION.md claims — OK

- "Üç (ya da on) aynı çıktı determinizm kanıtı değildir" stated (CALIBRATION.md:6); data labelled calib-only (:5);
  idle reproducibility hedged ("görünüyor", :21); no "no effect" claim; no literature-priority claims. Minor wording items
  L6, L7 above.

---

## Summary of issues

| ID | Severity | Item | Fix by |
|---|---|---|---|
| M1 | MED | Rate selection not discriminative (all episodes inside t=0 burst) | Pilot re-check incl. long tasks at S1, late-call criterion |
| M2 | MED | Time-inhomogeneous load → dose may differ by E; threatens interpretation of theta | Warm-up/stationary or closed-loop load, or pre-registered dose-by-E manipulation check — before Phase 5 freeze |
| L1 | LOW | Slot id varies under S1 (mediator); idle slot-k check absent | Limitation note or quick check |
| L2 | LOW | `queue_wait_ms` always null for focal | Log 0 / document |
| L3 | LOW | Rate in code default vs `configs/calib.yaml` 0.1 | Put rate in main/pilot YAML |
| L4 | LOW | bg seed derivation differs from PROTOCOL letter | DECISIONS row or PROTOCOL text before freeze |
| L5 | LOW | Tie-break/median rule committed with results | Commit rules before runs |
| L6 | LOW | "logprob ≈0" and burst note not machine-computed | Compute or remove |
| L7 | LOW | CALIBRATION.md:54 reasoning | Rephrase |
| L8 | LOW | Crashed overlap attempt unreported | Mention |
| L9 | LOW | Calib runs on dirty tree | Dirty-tree guard for pilot/main |

No issue invalidates the main contrast at this stage (no confirmatory data exist yet); M1/M2 must be closed before the
`protocol-v3` freeze.

VERDICT: OK

---

## Re-check after fixes (HEAD `63dc59b`, commits `49662d1`, `bce53ea`, `63dc59b`)

`uv run pytest -q` → 227 passed. Spot checks against `runs/calib/load_closed`, `runs/calib/load_s0_e1`, `results/calib/summary.json`.

| ID | Status | Evidence |
|---|---|---|
| M2 | **CLOSED** | S1 now closed-loop (PROTOCOL.md §2 S1 paragraph; `agentvar/serving/load.py` `mode="closed"`, every arrival `nominal_s=0`; `agentvar/runner/episode.py` `DEFAULT_LOAD["mode"]="closed"`). Load intensity no longer depends on episode length. Measured: mean active slots E0 3.99 vs E1 3.97 (diff −0.013), loaded share 100 % overall and in the second half of episodes, 53 bg requests / 0 errors (`summary.json:e_closed_loop`). Focal decode slowed under load (median 21.6 vs 26.2 tok/s at S0), so the load is real. A pre-registered dose-by-E and dose-by-call-index check now sits next to θ (PROTOCOL.md §2, last line). The change was justified on load grounds only (DECISIONS 2026-11-17); it does not rely on divergence data. |
| M1 | **CLOSED** | The Poisson rate selection is explicitly marked non-informative and superseded (CALIBRATION.md §(e1), with the computed count of 18/21 t=0 burst requests). Closed-loop has no rate parameter. The acceptance rule (a)–(d) is committed in `49662d1` (00:05:55), before the `load_closed` run (directory created 00:06:20, `git_sha` `bce53ea`, clean). Remaining limitation (2 short example tasks) is stated, and the same rule is re-applied in the Phase 4 pilot on long tasks with a stop-and-report fallback. |
| L1 | CLOSED | Limitation note in CALIBRATION.md "Sınırlılıklar". |
| L2 | CLOSED | DECISIONS row: null = "not measured", with justification. I accept null over 0. |
| L3 | CLOSED | `configs/calib.yaml` load `mode: closed`. Pilot/main YAMLs must also carry `load.mode` explicitly so it enters `config_hash` (check in Phase 4). |
| L4 | CLOSED | PROTOCOL.md §2 now states the actual derivation `random.Random(f"{bg_seed}\|client\|{c}")`. |
| L5 | CLOSED | Rule committed before data (timestamps above). |
| L6 | CLOSED | Chosen-token logprob statistics and burst counts are generated from data (CALIBRATION.md mechanism section). |
| L7 | CLOSED | CALIBRATION.md (a) now bases non-confounding on identical `server_cmd.txt`. |
| L8 | CLOSED | Crashed overlap attempt documented, cause stated, kept, and excluded from analysis. |
| L9 | CLOSED | `RunContext.load` refuses domains pilot/main/diag/c2 on a dirty tree (`agentvar/runner/context.py`). |

New observations (all LOW; none block):
- **N1.** The dirty-tree guard is keyed on the config's `domain` field. The episode `domain` is passed separately to `EpisodeRunner.run(domain=...)`. When writing `runner/matrix.py` (Phase 4), take the domain from the config, or assert the two are equal, so the guard cannot be bypassed. `load_s0_e1` (calib) ran with `bce53ea-dirty`. That is allowed for calib and is covered by the limitations note.
- **N2.** Closed-loop S1 E0 episodes ran *faster* than the S0 reference (ratio 0.94), even though focal decoding is slower under load. The reason is that idle prefill throughput varies a lot between separately run checks (median 674–1047 tok/s). Wall-clock comparisons between blocks run at different times are therefore not meaningful. Criterion (d) holds regardless. In the main run, randomised interleaving inside blocks handles this. Wall-clock cost results must use within-block comparisons.
- **N3.** CALIBRATION.md open point 2: with `json_schema`, the returned top-k is probably the pre-grammar distribution. The chosen-token logprob goes as low as −17.86, which means grammar-forced tokens. Before the Phase 5 freeze, the RQ3 "top-1 vs top-2 margin at divergence" must be defined in the frozen code. Either restrict it to grammar-admissible candidates, or explicitly label it as the pre-grammar margin. As written now, it could misstate how close a decision was. This is descriptive only (RQ3), not the primary estimand.
- **N4.** Closed-loop caps each client at 400 requests (`load.py` `CLOSED_MAX_PER_CLIENT`). This is far beyond any episode's length. For robustness, log a warning or an `infra_error` if a schedule is exhausted, rather than letting the load end silently.

Conclusion: both MED issues are resolved by a design change made before any confirmatory data and justified on load grounds alone. The S manipulation is now isolated from settings and from E-dependent dose, as far as can be tested in calibration. Confirmation on long tasks is pre-registered for the pilot. Phase 2 gate passes.

VERDICT: OK
