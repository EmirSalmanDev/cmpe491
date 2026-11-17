# Preregistration — agentvar main experiment (protocol Ev-v3)

**Status:** frozen at tag `protocol-v3`. Main data collection starts only after the advisor approves this document
(human gate, PLAN.md Phase 5). Any later change must be logged in `docs/DECISIONS.md` and gets a tag `protocol-v3.x`.
**Date:** 2026-11-17. **Repository:** this repo; analysis code frozen at tag `analysis-v1`
(`agentvar/analysis/confirmatory/`). The working protocol is `docs/PROTOCOL.md` (Turkish, same tag). Where the two
documents differ, this document takes precedence.
**Data domain:** `main`. No `calib`/`pilot` data enters any analysis described here.

## 1. Research questions
We repeatedly run the same task with the same tool-using agent on a fixed local quantised model and ask why outcomes
and action sequences differ across runs. Three interventions are switched on and off in a full 2×2×2 design:
**D** decoding (greedy / sampling), **S** server load (focal episode alone / with concurrent background load),
**E** environment (clean / bounded compound perturbation E1-v3).

- **RQ1.** How much run-to-run outcome disagreement does each intervention produce on its own?
- **RQ2 (main).** Under greedy decoding, does the effect of server load on disagreement differ between the
  clean and the perturbed environment? (S×E interaction at D0)
- **RQ3 (descriptive only).** Where do runs first diverge, and how often does divergence change the verified outcome?
- **RQ4 (optional, exploratory, separate domain `c2`).** Adaptive repetition. Not part of this preregistration's claims.

## 2. Hypotheses
Directional expectations, all reported whatever the outcome:
- **H1.** Under D0, S1 produces more than zero divergence compared with S0. Measured by the S_D0E0 contrast (on V; confirmatory, secondary family) and, descriptively, by the same contrast on action distance and by the S-discordance count `k/N` (§6.1). Zero is possible on this hardware and is itself a finding.
- **H2.** D1 is the largest single source of disagreement. An S effect may be visible under D0 and vanish in sampling noise under D1.
- **H3.** E1 *changes* disagreement. If E1 lowers success, `2p(1−p)` need not rise.
- **H_main.** `theta ≠ 0` (two-sided; no direction is claimed in advance).

Calibration (domain `calib`, `docs/CALIBRATION.md`) found that concurrent load shifts the focal-call logprobs
numerically, but greedy text never flipped on two easy example tasks. A small or zero S effect is therefore a
plausible outcome and is reported as such.

## 3. System, factors and constants
- **Model:** Qwen3-4B-Instruct-2507, Q8_0 GGUF, sha256 `260b5b5b6ad73e44df81a43ea1f5c11c37007b6bac18eb3cd2016e8667c19662`.
- **Server:** llama.cpp `dd099a6bf30c50627f6ae18915fbb687539a704d` (Metal). Flags are fixed and identical in S0 and S1
  (`docs/ENVIRONMENT.md` §4): `--parallel 4`, 4 × 8192 context, `--no-kv-unified`, `-t 4`, `-fa on`, `--cache-ram 0`,
  `--no-cache-idle-slots`, `--cache-reuse 0`, `--reasoning off`. Every request sets `cache_prompt=false`.
  `n_probs = 5` in every cell. Every call is constrained by the same JSON schema.
- **D0:** `temperature=0, top_p=1`. **D1:** `temperature=0.7, top_p=0.95`. The sampler chain is explicit and identical
  in both levels; the per-call seed is `H(main,"decode",task,rep,call)`.
- **S1:** closed-loop background load. Three background clients keep three requests in flight throughout the focal
  episode. Requests come from a fixed pool of 240 synthetic prompts (`configs/bg_prompts.jsonl`, sha256
  `181503966493fb2176c97d3409f99ee75add887e6dcd363bf713c7f1b946100a`). The sequence is seeded by `H(main,"bg",task,rep)`.
  The focal episode starts 1.0 s after the background starts; the background is drained after each focal episode.
  Realised load is logged through `/slots` sampling every 100 ms during every focal call, in S0 and S1 alike.
  Because the realised load depends on wall-clock timing, S1 episodes cannot be replayed bit-for-bit; the nominal sequence is seeded.
- **E1 (E1-v3):** on each eligible tool attempt, before any state change, a transient error occurs with p=0.10, at
  most 2 per episode. List-returning tools permute item order with an identity-preserving permutation seeded by
  `H(main,"env",task,rep)`. Order and fault effects are interpreted as one compound perturbation.
- **Agent loop:** framework-free, one JSON action per LLM call. Budgets: 12 tool attempts (faulted and rejected
  attempts included), at most 2 parse re-generations per step, at most 30 LLM calls, at most 256 output tokens per call.
  After the 12th attempt the agent may still emit `finish`; any other tool call is not executed and the episode ends
  `fail_budget`. History uses the canonical JSON of each parsed action.
- **Tasks:** the fixed panel of 24 main tasks at tag `tasks-v2` (`docs/TASKS.md`): 8 easy, 8 medium, 8 hard, over files /
  inventory / calendar. Success is decided **only** by each task's code-based final-state verifier (no LLM judge).
- **Design:** 24 tasks × 8 cells × **r = 6** repetitions = 1152 episodes. Block = repetition index; within a block the
  192 (task, cell) units are shuffled by `H(main,"order",r)`. Exactly one focal episode runs at a time.
  CRN: a given (task, rep) uses the same decode/env/bg seed streams in all cells.

## 4. Outcomes and estimators
- **Success** `y ∈ {0,1}` = verifier result. `fail_verifier`, `fail_budget` and `fail_parse` all count as 0.
- **Primary outcome — disagreement probability.** For task *i*, cell *c* with *r* runs and *k* successes,
  `v_ic = 2k(r−k) / (r(r−1))`; `V_c = mean_i v_ic` over the 24-task panel.
- **Secondary outcome — action distance.** Normalised Levenshtein distance between two runs' canonical tool-call
  sequences (divided by the longer length). `D_c` = panel mean of per-task mean pairwise distance.
- **Main estimand:** `theta = [V(D0,S1,E1) − V(D0,S0,E1)] − [V(D0,S1,E0) − V(D0,S0,E0)]` on the fixed panel.

## 5. Contrast family and multiplicity
| id | contrast | role |
|---|---|---|
| theta | `[V(D0S1E1) − V(D0S0E1)] − [V(D0S1E0) − V(D0S0E0)]` | **primary**, not adjusted |
| S_D0E0 | `V(D0S1E0) − V(D0S0E0)` | secondary |
| E_D0S0 | `V(D0S0E1) − V(D0S0E0)` | secondary |
| D_S0E0 | `V(D1S0E0) − V(D0S0E0)` | secondary |
| SxD_E0 | `[V(D1S1E0) − V(D1S0E0)] − [V(D0S1E0) − V(D0S0E0)]` | secondary |
| theta_distance | theta form on `D_c` | secondary |

Secondary contrasts: Holm correction at family-wise α = 0.05 on two-sided method-A p-values. Their CIs are reported
unadjusted, together with the Holm decision.

## 6. Interval method, delta and classification
- **Primary interval method: A (split-pair blocks).** The 6 repetitions form 3 disjoint pairs (0,1), (2,3), (4,5).
  Within a pair the indicator `1[y_a ≠ y_b]` is unbiased for `2p(1−p)`; for distance the pair statistic is the
  normalised distance. Each task's 3 pair-level contrasts are combined into a panel-mean contrast with a
  Welch–Satterthwaite t interval at 95%. Method A was chosen *before* main data by a known-p calibration simulation
  (≥1000 replicates per scenario, theta ∈ {0, ±0.05, ±0.10, ±0.20}, rare-event scenarios, pilot-derived task
  probabilities): it was the only candidate with coverage ≥ 0.93 in all scenarios at r = 6 that was not trivially
  wide (`docs/PILOT.md` §5, `results/pilot/sim_intervals.json`).
- **Zero events.** If no disagreement occurs in any of the four cells, the interval is the exact simultaneous upper-bound
  interval `[−2U, 2U]` with `U = 1 − (α/4)^(1/N)`, N = 24 × 3 pairs. A zero-width interval is never reported as "no effect".
- **Practical significance threshold `delta = 0.10`** (absolute difference in disagreement probability). Justification:
  a change of 0.10 means that 1 in 10 pairs of identical runs changes from agreeing to disagreeing on the verified
  outcome — a change a practitioner judging the reproducibility of an agent result would notice. 0.10 has been the
  protocol's candidate value since the start of the project (PROTOCOL §8, first commit) and is fixed before any main
  data; it is not tuned to results.
- **Classification (PROTOCOL §8), applied to the primary theta and to each secondary contrast:**
  - *informative effect* if the 95% CI excludes 0;
  - otherwise *precise bound* if the CI lies entirely within [−0.10, +0.10];
  - otherwise *inconclusive*.
  Allowed claims follow PROTOCOL §8. "No effect" and "contribution established" are never claimed from an
  inconclusive result.
- **Expected power (stated in advance).** The calibration simulation implies modest power for |theta| = 0.10 at r = 6
  (`docs/PILOT.md` §5, `results/pilot/sim_intervals.json`). When load is inert (S1 runs equal S0 runs), the §6.1 rule
  makes a *precise bound* the expected classification (inert-load scenario in the same file). When load acts but theta
  is small, an *inconclusive* result is likely and valid; it will be reported as such, with the interval and its width.
- **Simulation limits (disclosed).** The interval-method simulation draws repetitions as Bernoulli trials (CRN-coupled
  across the four D0 cells by a shared uniform per task × rep; independent Bernoulli as robustness). It does not model the
  deterministic D0·S0·E0 cell, nor the exact S0 = S1 equality under inert load except in the dedicated inert-load scenario.

### 6.0 Design facts the analysis must respect
- Under D0·S0·E0 every repetition of a task is identical by construction (greedy decoding, no perturbation, no
  load), so `V(D0,S0,E0) = 0` by design (verified in calibration). Variability in D0 cells comes only from the E1
  environment seeds (which differ across reps) and from S1 load.
- Under CRN, S0 and S1 runs of the same (task, rep) share all seeds. If load never changes an outcome, the S1 runs
  reproduce the S0 runs exactly and every S-difference contrast is exactly 0 at the pair level (§6.1).

### 6.1 S-discordance bound (for S-difference contrasts: theta, S_D0E0, SxD_E0, theta_distance)
A (task, disjoint rep pair) block is *S-discordant* for a contrast if, in any of the contrast's S-difference brackets,
an S1 run differs from its CRN-paired S0 run (outcome for V; action sequence for distance). With k discordant blocks
among N complete blocks, let U be the one-sided 95% Clopper–Pearson upper bound for k/N (k = 0: `U = 1 − 0.05^(1/N)`).
Each bracket's pair statistic is 0 in a non-discordant block and lies in [−1, 1], so `|contrast| ≤ c·U` with c the
number of brackets (theta: 2). **Rule:** if the method-A interval is degenerate (zero width) and the zero-event rule (§6.2 item 4) does not apply, the
reported interval is `[−c·U, c·U]` and §8 classification is applied to it (flag `contrast.<id>.s_discordance.used`). With N = 72 and k = 0 this gives a precise bound for theta.
k, N and the bound are always reported for these contrasts. This rule was added before freezing in response to the
preregistration review (`docs/reviews/prereg_review.md`, H1): without it, an inert load would yield a degenerate,
uninformative result.

### 6.2 Implementation details fixed with the analysis code (`analysis-v1`)
1. **Point estimate vs interval.** The reported point estimate `theta.point` is the disjoint-pair estimate on which the
   method-A interval, p-value and classification are built. The all-pairs unbiased estimate is reported alongside as
   `theta.point_allpairs` (Table 2 shows both).
2. **Number of pairs.** With r = 6 there are 3 pairs per task. (If r were odd, the last rep would be ignored by
   method A; if fewer than 2 pairs remained, method A would be marked not estimable and the class would be inconclusive.)
3. **Missing units.** A pair is dropped for a task if either member is missing in *any* cell of the contrast. A task
   with exactly one usable pair enters with the pooled variance (1 df). A task with none is excluded from that contrast.
   All counts are reported (`pairs_dropped`, `pairs_unusable`).
4. **Zero events.** The bound uses N = 24 × 3 = 72 disjoint pairs per cell, Bonferroni across the contrast's cells, and
   is capped at 0.5 per cell. At r = 6 the resulting zero-event bound on theta is wider than delta, so if no
   disagreement occurs in any of the four theta cells, the result is *inconclusive*. (The E1 cells are expected to
   show disagreement through the env seeds; the more relevant degenerate case — inert load — is handled by §6.1.)
   The §6.1 bound does **not** replace the zero-event interval: if no disagreement occurs in any of the four theta cells,
   the (wider) zero-event interval is reported even if the S-discordance bound would be tighter. This is a deliberate,
   conservative choice fixed before data.
5. **Holm with non-estimable contrasts.** A contrast with an undefined p-value stays in the family of 5 and is never
   rejected; a zero-event contrast gets p = 1.
6. **delta for the distance contrast:** the same 0.10.
7. **Degenerate intervals.** A zero-width interval in the presence of observed events is classified *inconclusive*.
8. **Resampling seeds.** Bootstrap seeds come from `H("main","sim",...)` for main data, with B = 2000.
9. **Loaded call.** A focal call is "loaded" if the median of its `/slots` samples is ≥ 2 processing slots.

## 7. Sensitivity analyses (labelled, not confirmatory)
- Method C (within-cell rep bootstrap, paired by rep index) and method B (simultaneous Clopper–Pearson) for theta.
- Task bootstrap for theta and theta_distance, labelled *"approximate sensitivity analysis; does not guarantee coverage for future tasks"*.
- The primary claim is never switched to a sensitivity method.

## 8. Preregistered load and integrity checks
- **Realised S1 load (scope: D0 cells),** computed by the frozen pipeline and reported next to theta
  (`numbers.json` keys `load.accept.*`): the share of focal calls whose median `/slots` sample is ≥ 2 processing slots,
  overall and in the second half of each episode's calls, and the mean number of active slots by E level.
  Acceptance: loaded share ≥ 80% overall and in the second half, and |E1 − E0| mean-active difference ≤ 0.25.
- **S0 control:** the share of D0·S0 focal calls that see more than one processing slot must be exactly 0.
- If any acceptance item fails (`load.accept.all = false`), theta and all S contrasts are still reported, with the
  statement that the S manipulation was not realised as specified (`claims.S_restricted = true`); no informative-effect
  or precise-bound claim about S is then made. Server restarts during the block are logged (`runs/main/server_restarts.log`)
  and the server flags hash is checked against the protocol value at start and after every restart.
- **Integrity** (`make check-integrity BLOCK=main`): every unit present exactly once; seeds equal to the `H(...)`
  recomputation; model/server/config/domain constants uniform; every episode logged from a clean git tree. The git
  commit may change between sessions of the multi-night main block (e.g. progress notes), but the analysis accepts the
  block only if all recorded commits have identical code and configuration (`agentvar/`, `configs/`, `scripts/`, the llama.cpp submodule,
  `pyproject.toml`, `uv.lock`); otherwise it fails.

## 9. Exclusions, infrastructure errors, missing data
- No episode is deleted. Every episode row is kept with its `outcome`.
- **`infra_error`** (server down, HTTP 5xx, timeout): the same unit is re-run with the same seeds (`attempt` + 1), and
  both rows are kept. The analysis uses the last non-infra attempt. After 3 infra attempts the unit is
  `infra_error_final` and counts as missing.
- **Missing units:** a method-A pair with a missing member is dropped for that task × cell. Counts of missing units and
  dropped pairs are reported per cell. If more than 5% of units are missing, this is reported prominently as a limitation.
- Tasks that never (or always) succeed stay in the fixed panel and contribute `v = 0`. Their number is reported.

## 10. Stopping rule
r = 6 is fixed before main data. **No repetitions are added after looking at results.** Interrupted runs resume from
the precomputed schedule (`runs/main/schedule.json`). Any further data collection would need a new domain, a new
preregistration and a pre-specified budget rule.

## 11. Descriptive analyses (RQ3; no inferential claims)
- First divergent tool-call index and first divergent completion-token position, for every within-task × cell run pair.
- Gap between the top-1 and top-2 candidate logprobs at the first divergent token. This uses the **pre-grammar**
  top-k distribution returned by the server and is labelled as such.
- Action–outcome categories: same path & both success / different path & both success / both fail on the same path /
  both fail on different paths / discordant outcome.
- The pairs from r runs are not independent observations; no tests are run on them. Statements of the form
  "the first divergent action caused the failure" are not made. Only the randomised interventions D/S/E have a causal
  interpretation, as total effects.

## 12. Exploratory analyses
Any analysis not listed here is written under `agentvar/analysis/exploratory/`, outputs to `results/exploratory/`,
and is labelled *exploratory* in every report.

## 13. Known limitations (stated in advance)
- One small quantised model, one machine (Apple M5, Metal), one llama.cpp commit; the server is not batch-invariant.
- 24 tasks: several tasks were at the floor or ceiling in pilot-domain difficulty runs even after tuning (`docs/PILOT.md` §3).
- r = 6 gives modest power (§6). There is no latency-level factor and no external benchmark. Inference is for the fixed task panel.
- S1 realised load depends on wall-clock timing (§3).

## 14. AI assistance
The experiment code, tasks, analysis code and this document were written with an AI assistant (Claude); see the
paper's Methods "AI assistance" section. The agent under test is the local model above. No LLM is used to judge success.
