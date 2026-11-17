# Phase 5 (freeze) methodology review: PREREGISTRATION, PROTOCOL, confirmatory analysis

Reviewer: methodology-reviewer (independent, did not write the work). Branch `phase/5-freeze` @ `8d04f71`.
Scope: `docs/PREREGISTRATION.md`, `docs/PROTOCOL.md`, `docs/PILOT.md`, `docs/DECISIONS.md`, `configs/main.yaml`,
`agentvar/analysis/confirmatory/*.py`, `agentvar/analysis/sim/calibrate.py`, `results/pilot/sim_intervals*.md`,
`results/pilot_analysis/numbers.json`, runner/agent/seeds code. `uv run pytest -q`: 780 passed.

## Verification of the code against the preregistration (item a)

| Prereg item | Code | Result |
|---|---|---|
| theta = V(S1E1) − V(S0E1) − V(S1E0) + V(S0E0) | `contrasts.py:64` THETA_SPEC (+1 D0S0E0, −1 D0S1E0, −1 D0S0E1, +1 D0S1E1) | OK |
| 5 secondary contrasts, signs | `contrasts.py:67-76` | OK (SxD_E0 checked by hand) |
| Method A pairs (0,1),(2,3),(4,5) | `contrasts.py:154` `arange(0,2h,2)` / `arange(1,2h,2)` over sorted `block.reps` | OK |
| Welch–Satterthwaite, df floor 1, t quantile | `contrasts.py:188-209` | OK. Hand check: one flipped unit in task 3 → c=[1,0,0]/task, point_pairs 1/72=0.0139, se 0.0139, df 2, CI [−0.0459, 0.0736]; code output identical |
| Zero-event `[−2U,2U]`, U=1−(α/4)^(1/72), cap 0.5 | `contrasts.py:125-136` | OK (±0.118 for theta; ±0.050 for 2-cell contrasts) |
| Holm on 5, NaN never rejected, zero-event p=1 | `contrasts.py:319-336`, `run.py:105-126` | OK (`test_holm_hand`) |
| §8 classification, delta 0.10, degenerate → inconclusive | `intervals.py:238-246`, `classify.py` | OK as written (but see H1) |
| Missing units: pair dropped if missing in any contrast cell; 1-pair task pooled variance, df 1 | `contrasts.py:156-191` | OK |
| Last non-infra attempt kept; infra rows counted; missing reported | `load.py:152-169` | OK |
| Bootstrap seeds `H("main","sim",…)` only on main data | `run.py:34-35,110-111` | OK |
| Generic method A equals the simulated method A | `test_generic_methods_match_intervals_module` | OK |

## Checklist

1. **Factor isolation — OK.** Same `scripts/serve.sh:22-28` command in S0/S1 (parallel 4, 4×8192, no-kv-unified, -t 4, fa on, cache-ram 0, cache-reuse 0, cache_prompt=false, n_probs=5, same JSON schema); `/slots` sampling in both S levels (`runner/episode.py:94-161`). Cache not manipulated.
2. **Hidden variability — OK (minor L3).** No hidden retries (`serving/client.py:5`), seeds via sha256, virtual time in env, canonical JSON history.
3. **Seeds — OK.** Domains disjoint (`seeds.py:11`), CRN enforced and re-checked (`load.py:137-145`), single-domain assertion (`load.py:124-126`); pilot panel only feeds the calib-domain simulation.
4. **E1-v3 — OK.** `env/faults.py:56-74` p=0.10, max 2, before state change; compound interpretation in prereg §3 line 47-49.
5. **Analysis — ISSUE (H1, M2, M3).**
6. **Claims — OK.** RQ3 descriptive only (§11 lines 155-163), no "first in literature", "no effect" explicitly excluded (lines 90, 100-101), no causal first-divergence claim, no "existing work only…" phrasing.
7. **Integrity — ISSUE (M1).** No silent drops; but the frozen loader can refuse the whole block for a procedural reason.
8. **Reproducibility — ISSUE (L).** `uv.lock`, llama.cpp submodule commit, model sha pinned; `make reproduce` not yet present (PLAN.md:180, planned for the last phase).

## Findings

### H1 — BLOCK (must fix before freeze). The most plausible null outcome yields a zero-width "[0,0] inconclusive" theta, and the classification is non-monotone in the evidence
- Where: `contrasts.py:198-201` (se==0 → degenerate), `PREREGISTRATION.md:122` (§6.1 item 7), `PREREGISTRATION.md:102-104` (power statement), `PREREGISTRATION.md:118` ("we expect the E1 cells to show some disagreement…").
- Mechanism: under D0, reps of a task differ only through the env seed (E1) and through load (S1). With CRN, D0S0E1 and D0S1E1 of the same (task, rep) use the same env seed, so if load does not flip a greedy outcome, every per-pair contrast `c_ij` is exactly 0 while the E1 cells *do* show disagreement. The zero-event rule then does not apply, se = 0, and the result is a degenerate interval `[0,0]` classified *inconclusive*, with p = NaN. Calibration (`docs/CALIBRATION.md`) found no greedy text flip under load, and the pilot reproduces exactly this structure: `results/pilot_analysis/numbers.json` shows D0S1E1 and D0S0E1 with identical success (0.0) and identical action distance (0.4396). This is the scenario the prereg itself calls plausible (§2 lines 29-31).
- I checked it with synthetic data (inert load, varying E1 outcomes): theta → `[0,0]`, degenerate, *inconclusive*. Flipping **one** S1 unit gives CI [−0.046, 0.074] → *precise bound*. So less evidence of an S effect gives a weaker conclusion. That non-monotonicity would be hard to defend in the thesis. The same applies to `theta_distance` and `SxD_E0` (D1 cells share decode seeds across S, so inert load also makes them degenerate).
- The stated power "P(precise bound | theta=0) = 0.148" (`PILOT.md:94`, prereg §6) comes from simulation scenarios with an S main effect (`calibrate.py:61`, s=0.10). Under inert load the probability is 0 under the current rules. So the preregistered power statement does not describe the likely null.
- Suggested fix (cheap, and only possible before freeze): preregister a **CRN paired-discordance bound** for S-involving contrasts and use it when method A is degenerate. Report it in all cases as well.
  A block = (task i, disjoint pair j). It is *S-discordant* if, for either rep of the pair at either E level, the S1 outcome differs from the S0 outcome. If a block is not discordant, then `c_ij = 0` deterministically. In all cases `|c_ij| ≤ 2`. Blocks are independent, so `|theta| ≤ 2·q̄`, where q̄ is the mean block discordance probability. With 0 discordant blocks out of N = 72, `q̄ ≤ 1 − α^(1/N)` at one-sided level 1−α. That gives `|theta| ≤ 0.0815`, which is a valid *precise bound* at delta = 0.10. With k > 0 discordant blocks, use the one-sided Clopper–Pearson upper bound. For theta_distance use action-sequence discordance (`|c| ≤ 2` because distance is in [0,1]). For SxD_E0 use the E0 blocks of D0 and D1. Add tests, add an "inert-load (s = 0) coupled" scenario to the calib-domain simulation, and correct the §6 power sentence.
  I also ran a quick check of a "greedy flip" model (D0S0E0 deterministic, D0E1 Bernoulli, S1 = S0 XOR Bernoulli(f)). For non-degenerate cases, method A coverage was ≥ 0.958 for f ∈ {0.003…0.1}, and P(degenerate) was 1.0 / 0.41 / 0.05 at f = 0 / 0.003 / 0.01. The problem is therefore the degenerate branch only, not method A in general.

### M1 — Medium (decide before freeze). git_sha uniformity can make a multi-night main block unanalysable
- `load.py:131-135` raises `IntegrityError` when `git_sha` is not uniform. `context.py:20-26` stamps the HEAD sha at each (re)start. The main run is about 8.8 h and planned as two nights (`PILOT.md:108`). CLAUDE.md §3 requires PROGRESS.md commits after each sub-step. If any commit lands between interruption and resume, the frozen loader refuses the whole block.
- Fix: add a prereg rule that "no commits to the run checkout from first to last main unit; notes go to a separate worktree/clone", and that the data git_sha must descend from the `analysis-v1` tag (`git merge-base --is-ancestor`). Alternatively, relax uniformity to a hash of `agentvar/` + `configs/` before freezing. State what happens if integrity fails.

### M2 — Medium. Simulation modelling limitation not disclosed in the preregistration
- `PILOT.md:102-103` discloses the limitation: i.i.d. reps, independent/CRN-U coupling, and no deterministic D0S0E0 cell (V(D0S0E0) = 0 by construction). `PREREGISTRATION.md` §6 (lines 85-88) and §13 (lines 169-173) do not. The coverage claim "≥ 0.93 in all scenarios" holds only for the simulated family. That family has no inert-load or perfect-coupling scenario.
- Fix: add one sentence to §6 and §13 stating that the simulation is i.i.d. Bernoulli with shared-U coupling, does not model deterministic greedy cells or exact S0/S1 equality, and that coverage outside this family is not guaranteed. Also state that V(D0S0E0) = 0 by design, so D0 disagreement is entirely env-seed or load induced. This affects how E_D0S0 and D_S0E0 are interpreted.

### M3 — Medium-low (item c). Point estimate vs interval centring
- `PREREGISTRATION.md:107-109` is honest, but Table 2 (`report_tables.py:124-126`) prints only `point` (all-pairs U-statistic) next to the pair-based CI, p-value and class. The simulation validated the pair-centred interval (`intervals.py:109`). In edge cases the printed estimate can lie outside its own printed CI.
- Recommendation: in Table 2 and the `\thetaPoint` macro headline, make the *estimate of record* `point_pairs`, consistent with the interval and classification. Report the U-statistic as an additional, more efficient descriptive estimate in its own column. Keeping the U-statistic as primary is acceptable only if both columns are shown and the text says the CI is centred on `point_pairs`.

### M4 — Medium-low. Load acceptance is a preregistered decision rule but is not computed by the frozen pipeline
- Prereg §8 (lines 132-136) says that if acceptance fails, no informative claim about S is made. `load_evidence.py:56-61` reports only a signed E1−E0 difference and no pass/fail flag. The flag exists only in `runner/integrity.py:100-111`, which pools D0 and D1 and also fails hard on any S0 sample > 1 (`integrity.py:109-110`). The prereg says only "expected 0".
- Fix: add `load.acceptance.{overall,second_half,abs_E_diff,s0_control}` to `numbers.json`. Specify the scope (recommend D0 cells, the theta cells), the absolute value of the E difference, and what an S0-control failure implies.

### Low
- **L1 (item d)** `PREREGISTRATION.md:91-95`: delta = 0.10 has been a candidate since the Phase 0 commit `8f5632c` (PROTOCOL line 110 of that version), so it was not tuned to data. That part is legitimate. However, "smaller values are below what a 24-task × 6-run study can resolve" is a design-resolution argument, not a substantive one. Reword it as a limitation. The zero-event inconclusiveness at r = 6 (±0.118 > delta) is clearly disclosed in §6.1 item 4 (line 116-118). Move one sentence of it into §6 proper.
- **L2** H1 (line 24) is about *action* divergence, but no contrast or descriptive measure is mapped to it. Name the measure before freeze, e.g. `divergence.D0S1E0.share_token_divergent` / `share_tool_divergent` plus the S-discordance count from H1, labelled descriptive.
- **L3** `matrix.py:152-153` may restart the server mid-block, but restarts are not logged in episode rows. `serve.sh:9` allows a `PARALLEL` env override, and `flags_hash` is read from a file rather than checked against the running server. Log restart events and assert `/props` matches the flags hash.
- **L4** PROTOCOL §8 "informative" also requires an explainable effect (qualitative). The prereg drops this. State that the qualitative condition governs wording only, not the class.
- **L5** `make reproduce` is absent (planned for PLAN.md:180). It is not a freeze blocker.

### Item-specific answers
- (b) Method A was chosen honestly. The selection rule was written before running (`calibrate.py:28-37`), uses calib-domain seeds, and was run before any main data. r = 6 is justified: r = 4 left only B, which is never informative. Power at |theta| = 0.10 is 0.37 and is disclosed as modest. The i.i.d. limitation is disclosed only in PILOT.md (M2).
- (c) See M3: make the pair estimate the estimate of record, or show both.
- (d) Delta is legitimate (L1). Zero-event inconclusiveness is disclosed. The degenerate case is not handled adequately (H1).
- (e) No confounding found in `configs/main.yaml`, the clean-tree guard (`context.py:52`), seeds, CRN or block order. Blocks are sequential and confounded with time, but every cell is shuffled inside each block, so drift is balanced across cells. Operational risk: M1.
- (f) Claims and causal language are fine.
- (g) Must change before freezing: H1 (decision rule, code, tests, power sentence), M1 (procedural or integrity rule), and, recommended, M2-M4. Each touches frozen files (`PREREGISTRATION.md`, `agentvar/analysis/confirmatory/`).

VERDICT: BLOCK

## Re-review after fix commit `be411b2` (2026-11-17)

`uv run pytest -q`: 792 passed.

- **H1 — resolved.**
  - `contrasts.py` adds `S_BRACKETS`, `unit_s_diff`, `s_discordance_counts`, `cp_upper`, `s_discordance` and `apply_s_discordance`. These are wired in `run.py` for theta, S_D0E0, SxD_E0 and theta_distance.
  - The bound is valid: a non-discordant block gives a bracket difference of exactly 0, each bracket lies in [−1, 1], so |contrast| ≤ c·U. For k = 0 it uses the exact product bound; for k > 0, the one-sided CP bound.
  - The bound replaces only the degenerate branch. The zero-event branch is kept, which is conservative and disclosed in `PREREGISTRATION.md` §6.2 item 4.
  - Re-running my synthetic inert-load case now gives [−0.0815, 0.0815] → *precise bound*. The non-monotonicity is gone: zero flips → ±0.082, one flip → method A [−0.046, 0.074]; both are precise.
  - The inert-load simulation (`results/pilot/sim_intervals.md:134-152`) gives A_S coverage 1.000 / 0.997 / 0.954 for inert / f=0.01 / f=0.05 at r = 6. The power text in §6 is corrected.
  - p stays NaN in the bound branch, so the contrast is never Holm-rejected. This is covered by §6.2 item 5.
- **M1 — resolved.**
  - `load.py` (`check_git_shas`) still fails on any `-dirty` sha. It accepts several shas only if `git diff --quiet` over agentvar/configs/scripts/pyproject/uv.lock passes for every pair. Prereg §8 describes this.
  - Residual low: the llama.cpp submodule pointer is not in `CODE_PATHS`. `server.commit` and `flags_hash` uniformity cover it indirectly.
- **M2 — resolved.** §6 "Simulation limits" and §6.0 state V(D0S0E0) = 0 by design, plus the CRN / inert-load equality.
- **M3 — resolved.** `.point` is now the pair estimate and `.point_allpairs` is reported alongside it; Table 2 shows both.
- **M4 — resolved.** `load.accept.*` (scope D0, |E1−E0|, S0 control = 0) and `claims.S_restricted` are in `results/pilot_analysis/numbers.json`, and §8 states the consequence.
- **Lows — resolved or accepted.** The delta wording is fixed. Server restarts are logged and the flags hash is checked. `make reproduce` stays deferred to Phase 9, which is acceptable for the freeze.

No remaining issue would invalidate the main contrast or a claim.

VERDICT: OK
