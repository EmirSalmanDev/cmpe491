# Phase 3 task audit: implemented task set (24 main + 4 pilot)

Auditor: independent `env-auditor`. I did not write these tasks. Branch `phase/3-tasks` @ `3ef8ed2`.
Inputs read: `docs/TASKS.md` (including "Yazım sonrası notlar"), `docs/reviews/tasks_catalog_audit.md`, `docs/PROTOCOL.md`
§2–§4, `.claude/skills/task-authoring/SKILL.md`, `agentvar/env/{tools,faults,task,oracle}.py`, every module under
`agentvar/env/tasks/{files,inventory,calendar,pilot}/` plus `_common.py`, `_cal.py`, `_verify.py`, and
`tests/test_tasks*.py` and `tests/test_task_catalog.py`.

Evidence:
- `uv run pytest tests/test_tasks.py tests/test_task_catalog.py tests/test_tasks_{files,inventory,calendar}.py` gave
  **498 passed**.
- Scratch probe `adv.py` (session scratchpad, not committed) ran 26 hand-built call sequences (alternative correct
  paths and wrong solutions) through `EpisodeEnv` and `verify`. It also ran an observation-derived i06 policy under
  all 120 list orders × every placement of 0–2 faults (8040 cases).
- Read-only look at the running smoke log `runs/calib/tasks_smoke/episodes.jsonl` (Qwen3-4B, D0S0E0) for c03, c05 and c08.

Severity: **critical** = invalidates measurement or the E1-v3 guarantee; **medium** = must be fixed before `tasks-v1`;
**low** = polish or documentation.

---

## Critical

None.

---

## Medium

### M1. i06: the oracle uses hidden task constants, and the natural "check first" path cannot fit the budget
`agentvar/env/tasks/inventory/i06.py:10-13` and `:83-96`; `docs/TASKS.md:30` and `:56`.

**Hidden constants.** The oracle never calls `get_order`. Its plan comes from `simulate(ids, stock)`, which reads
order contents from the module constant `PENDING` (`i06.py:47`). `list_orders` returns only id, customer, status and
total, never items. So an agent cannot reproduce the oracle's "8 (0)" from what it observes. The probe's trace
shows the oracle's tools as `['list_orders', 'get_stock', 'get_stock', 'update_order' ×5]`.

**Budget.** The obvious careful path, which reads every order before deciding, needs:
list (1) + `get_order` ×5 + `get_stock` ×2 + 5 updates = **13 attempts**. That is over the 12-attempt budget even with
zero faults (probe: `i06 check-first path: 13 calls; success=False`). The only agent-reachable path that fits is the
error-driven one: list (1) + try to ship each order + cancel on `insufficient_stock` = 8 non-transient attempts
(2 domain errors). I checked that path with an observation-derived policy: it passes all 120 orderings × all 0–2 fault
placements, worst case 10 attempts.

**Consequences.**
- The "≤10 under every ordering" guarantee holds only for that blind-attempt strategy.
- The contract test `test_oracle_passes_e1_all_orderings_and_fault_placements` exercises a policy no agent can execute.
- A model that reads before acting is certain to hit `fail_budget`. That makes the difficulty depend on the agent's
  strategy instead of the task's logic.

**Fix:**
- (a) Replace `TASK.oracle` with the observation-derived ship-attempt policy (list → sort ids → ship → on
  `insufficient_stock` cancel). Record it as `8 (2)` in `TASKS.md:30` and fix the note at `:56`.
  `test_oracle_passes_e0` already allows deliberate domain errors.
- (b) Also shrink the instance so that a check-first path fits in ≤10 non-transient attempts. Options:
  - 3 pending orders over 2 SKUs (1+3+2+3 = 9).
  - 4 pending orders on a single contended SKU (1+4+1+4 = 10), e.g. stock 5 with demands 2, 2, 2, 1. Id order gives
    ship, ship, cancel, ship; reverse order gives a different result.

  Keep the existing invariants: every order shippable against the initial stock, total demand above stock, and
  id-order result different from reverse-order result. Add a test asserting that the check-first sequence has ≤10
  attempts.

### M2. pilot_mixed_summary: "sorted alphabetically by customer name" has two readings that give different files
`agentvar/env/tasks/pilot/pilot_mixed_summary.py:18` (`SUMMARY`) and `:92` (instruction).

- Sorting by the full string gives `Lena Ortiz, Marco Bell, Priya Nair`, which is the only order the verifier accepts.
- Sorting by surname, which many people do for person lists, gives `Marco Bell, Priya Nair, Lena Ortiz`.

A competent human can produce either. The pilot is the data used to fix r, delta and the interval method
(PROTOCOL §9). An instruction ambiguity here turns into measured outcome variability, which is exactly the
confound the design must avoid.

**Fix:** pick names whose first-name order and surname order agree (e.g. `Ada Baker`, `Ben Carter`, `Cleo Dunn`), or
change the instruction to "sorted by the full customer name exactly as shown (first name first)". Add a test asserting
both sort keys give the same order.

---

## Low

- **L1. "Move" wording in calendar tasks with no move tool** (`calendar/c03.py:84`, `calendar/c08.py:137`). In the
  smoke run the model answered both tasks with `move_file` on invented paths such as
  `events/2026-03-24/evt-124.txt`, and in c08 it also wrote a stray file. That is a fair failure, but it is
  inconsistent: `pilot_cal_trim` (`pilot_cal_trim.py:90-91`) says explicitly "Events cannot be edited in place, so
  delete … and create it again", while c03 only implies it and c08 does not say it at all. So pilot difficulty for
  this operation will under-estimate main difficulty. **Fix:** use the same wording everywhere, either adding the
  pilot sentence to c03 and c08 or removing it from the pilot.
- **L2. Difficulty labels vs shortest legal paths.** The table counts oracle length, not the minimum. Shortest paths
  I verified:

  | Task | Shortest path | Label |
  |---|---|---|
  | c06 | 3 (global `list_events` + delete + create) | hard |
  | c08 | 5 (list + 2 × create/delete) | hard |
  | f07 | 6 (no `list_dir`; probe `minimal_6_no_list` accepted) | hard |
  | f08 | 6–7 (probe used `list_orders` + an `exceeds_total` refund that reveals the remainder) | hard |
  | c07 | 6 | hard |
  | i07 | 7 (skip opening the shipped order) | hard |
  | i04 | 2 | medium |

  This is harmless for the confirmatory estimand (difficulty is only logged), but `TASKS.md:57` claims only c06/c05.
  The c05 entry is wrong: c05 needs at least 4 attempts (1 list + 3 deletes), not 2. **Fix:** correct the note and
  list all shortest paths so Phase 4 calibration knows what to look at.
- **L3. f07 "conditional move" is nominal** (`files/f07.py:90-91`). `app/RELEASE_NOTES.txt` always exists, so the
  "if it exists" branch is never taken the other way, and a model that ignores the condition succeeds. The task is
  still hard by length and by the archive-before-overwrite ordering. **Fix:** relabel the structure tag
  (`read -> compute -> multi-write -> archive-before-overwrite`) or accept it as is.
- **L4. Mixed-domain accounting (catalog audit L10 only partly applied).** `TASKS.md:11` counts f08, i08 and c07
  under files, inventory and calendar to reach 8/8/8, but `Task.domain == "mixed"` for all three. `i08.py:6` even says
  "Counted under domain 'mixed'". Any stratification by `Task.domain` will see four groups (7/7/7/3). **Fix:** add a
  `primary_domain` field (or a fixed mapping in `TASKS.md`) and test it against line 11.
- **L5. SKILL.md is out of date** (`.claude/skills/task-authoring/SKILL.md:38`). It still says "Oracle ≤10
  successful calls". `DECISIONS.md:35` redefined this as non-transient attempts. **Fix:** update the skill line.
- **L6. Pilot vs main structural overlap.** Each pilot maps onto a main template plus one twist:
  - `pilot_inv_except` ≈ i05/i07 (list a customer's orders → open each → conditional per-order mutation on SKU membership).
  - `pilot_mixed_summary` ≈ i08 (list → open each → aggregate per key → sorted report).
  - `pilot_cal_trim` ≈ c03/c08 (delete + re-create an event with a changed time).
  - `pilot_files_bak` ≈ f04 (list → filter by name → bulk move, plus a collision branch).

  These were the catalog audit's own M3 suggestions, the agent has no cross-episode memory, and the pilot does not
  enter the main analysis, so the risk is low. Note it in `docs/PILOT.md` when r and delta are fixed.
- **L7. Cross-domain isomorphic easy tasks.** f01 (list → pick by extension → move), i01 (list → pick by status →
  cancel) and c01 (list → pick by title → delete) share one abstract template across three domains. Tool semantics
  differ, so they are not renamed copies under PROTOCOL §4. Mention it in the paper's task description.
- **L8. Entity reuse.** `Priya Nair` and `MUG-CER` appear in i01 and pilot_mixed_summary; `MON-27` appears in i04 and
  f08. There is no functional effect. Rename for hygiene if any of these files are touched again.
- **L9. "Duplicate" broken solutions are over-application.** For state-machine and calendar tasks, the env rejects
  repeated transitions and identical creates, so a literal duplicate cannot happen. Idempotent duplicates (rewriting
  a file with the same content) are correctly accepted. Already disclosed in `TASKS.md:59`; no action.

---

## Checks that passed

**Catalog audit follow-through** (`tasks_catalog_audit.md`):
- Applied as proposed: C1 (definition, error sub-counts, DECISIONS entry), C2 (i03 chained transition, pilot
  exclusion task), C3 (HOLD on 03-13, outside the range; instruction says "earliest such slot on that day").
- M1/M2: i06 pinned with contention, and its invariants are tested.
- M3–M6, M8, M9: applied. c08 has state-based predicates and delete-first, create-first and pair-2-first alternatives
  in tests.
- M7: c05 was restructured to per-day rank and trim (4 calls) instead of the suggested fix. The result is acceptable.
- L1–L9 and L11: applied. L10: see L4 above.

**Verifier soundness.** Every verifier is state-based with a diff whitelist (`_verify.unexpected_changes`):
- `check_inventory` allows stock changes only for the exact decrement implied by the expected ships.
- `check_calendar` checks untouched events by id and new events by content multiset.

My wrong solutions were all rejected:
- i01: cancel plus ship another order.
- i06: correct statuses plus delivering an extra order.
- f06: blank line between the parts.
- f07: quoted notes line.
- c08: mover placed on another day; kept event re-created at the same time.

**Verifier completeness.** All of these correct alternatives were accepted:
- f01: copy without newline + delete.
- f04: copy+delete and move in reverse order.
- f06: move a→full then overwrite.
- f07: archive by copy+overwrite; 6-call path without `list_dir`.
- f08: `list_orders` path, log written first, `exceeds_total` probe, split refund.
- i05: failed refund on a pending order, then correct refunds.
- i06: cancels before ships.
- i07: 7-call path skipping the shipped order.
- i08: different lookup orders.
- c03: find-first.
- c05: reverse delete order.
- c06: per-day lists with delete-before-create.
- c07: date-order booking with file-order report.
- c08: touching slots (13:30–14:30, 16:15–17:00).
- pilot_cal_trim, pilot_files_bak (failed collision move), pilot_mixed_summary (any lookup order).

Newline tolerance is consistent across the file outputs. f02 rejects `"4 \n"` and `"4\r\n"`, which is consistent with
"digits only".

**Instruction clarity.** Everything else is answerable from the instruction plus observations:
- Calendar instructions state the 09:00–17:00 window, have unique earliest slots, and no duration ties (c05).
- Ordering rules that matter are fixed explicitly: file order for f08/c07, ascending id for i06, SKU sort for i08.
- Traps are unambiguous: `Tentative:` prefix, "directly inside", strictly greater, remainder = total − refunded.

**E1-v3.**
- `CheckedEnv` confirms faults never mutate state, and `max_faults` = 2.
- Permutation is identity-preserving; no instruction relies on list position.
- Every oracle stays ≤10 non-transient attempts under all orderings (exhaustive, or identity + reversed + 200
  samples) and ≤12 attempts under every placement of 0–2 faults.
- Transient faults are announced as no-effect in `agent/prompts/system.txt`, so a retry is never ambiguous.

**Hidden nondeterminism.** None found:
- No `random`, time, `hash()` or uuid in any task module.
- Set iteration in `_verify.diff_paths` is sorted before output.
- Oracles iterate lists or insertion-ordered dicts.
- `initial_state()` returns fresh, equal structures (tested).

**Budget plausibility** (besides i06). Natural careful paths fit in ≤10 non-transient attempts for every other task.
Tightest cases:
- c07 at 8: a model that runs both `list_events` and `find_free_slot` per request needs 11, which fails only when it
  also gets faults.
- i08 at 8.
- f08 at 8.
- c06 at 8.

AUDIT: FIX REQUIRED

---

## Re-check after fixes (HEAD `2e8d962`, commits `6698025`, `a6a416b`, `2e8d962`)

Evidence: `uv run pytest -q` gave **706 passed**. I read the diffs of `i06.py`, `pilot_mixed_summary.py`, `c03.py`,
`c08.py`, `agent/loop.py`, `tests/test_agent_loop.py`, `tests/test_tasks_inventory.py`, `TASKS.md`, `SKILL.md` and
`DECISIONS.md`.

**M1 i06: resolved.**
- The new instance is 3 pending orders on one SKU (LAMP-A stock 4, demands 2/3/1). Id order gives ship, cancel, ship;
  reverse order gives a different result. Both invariants are tested.
- The oracle is now observation-only: it derives everything from `get_order`/`get_stock` responses and never uses
  `PENDING`. It takes 1 + 3×3 = 10 non-transient attempts with 0 errors, and passes all orderings × every placement
  of 0–2 faults (≤12 attempts).
- The careful per-order path is now the oracle, so a model that reads before acting can finish.
- The try-to-ship / cancel-on-error path, 5 attempts (1 error), is accepted.
- Residual (low): the cautious path uses all 10 non-transient attempts. A model that also adds one extra read and
  then gets 2 faults will hit `fail_budget`. i06 is now structurally close to i04 looped three times; the shared
  sequential stock still makes it distinct. Watch both in Phase 4 calibration.

**M2 pilot_mixed_summary: resolved.** The names are now Lena Adams, Marco Bell and Priya Nair, so first-name and
surname order agree. The instruction now says "full customer name exactly as shown (first name first, ascending)".

**L1, L2, L4, L5: resolved.** c03 and c08 now say "there is no move tool for events: create the new event and delete
the old one". The `TASKS.md` notes are corrected, including mixed-domain accounting and shortest paths. `SKILL.md:38`
now says non-transient attempts.

**New loop semantics (`agent/loop.py`): no loophole found.**
- **Old behaviour:** once 12 tool attempts were used, the loop returned `fail_budget` immediately.
- **New behaviour:** after 12 attempts the model still gets LLM calls (capped by the 30-call LLM budget). If it says
  `finish`, the final state is verified. Any other tool call is logged with `observation=None`, is **not executed**
  (`env.step` is never reached), and ends the episode with `fail_budget`.
- **Budget logic:** no 13th tool call can reach the environment. The test checks this: `len(env.calls) ==
  MAX_TOOL_ATTEMPTS`.
- **E1-v3 ≤12 reasoning:** this change now matches the model-free runner `oracle.run_calls_policy`, which already
  checked `finish` before the budget. An oracle with ≤10 non-transient attempts plus ≤2 faults (12 attempts) can
  finish, and its final state is verified. The old loop wrongly sent `fail_budget` an agent that solved the task on
  exactly its 12th attempt.
- **Minor note (low, no fix needed):** after the budget is used up, unparseable outputs can still end the episode as
  `fail_parse` instead of `fail_budget`. That changes only which failure label is recorded, never success. The
  outcome-category definitions in the report should say so.

No critical or medium findings remain.

AUDIT: PASS
