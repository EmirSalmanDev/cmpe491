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

## Phase 4 re-audit (tuned tasks)

Scope: c03, c05, c07, c08, f05, f07, f08, i04, i05, i08 (`git diff tasks-v1 -- agentvar/env/tasks tests docs/TASKS.md`),
plus a read-only look at the pilot-domain traces in `runs/difficulty2/episodes.jsonl`. The auditor did not write
these changes.

### 1. No verifier was loosened
- The shared checkers (`_cal.py`, `files/_common.py`, `inventory/_common.py`) and `env/tools.py` are unchanged since
  `tasks-v1`. The only diffs under `agentvar/env` outside the ten task files are none.
- In every tuned task, the `verify()` body still calls the same checker with the same arguments. Only the expected
  constants changed, and each change follows from the new initial state:
  - c03 `EXPECTED` 15:00→14:00 (the slot is now free, though neighbours touch it).
  - c05 `TO_DELETE` loses evt-045 (that event was removed from the state).
  - c07 `EXPECTED`→`NEW_EVENTS` plus `EXISTING`. The 'Team photo' event already exists, so it is no longer an
    allowed addition. This tightens the check.
  - c08 is unchanged; its `movers()` derives the expected result from the state.
  - f05 `NEW` = the roster minus cem, with cem.txt now part of the initial state. Under `check_files`, overwriting it
    counts as a change.
  - f07: the new version, header and archive name are computed from the new constants.
  - f08: `verify` is unchanged; the log text drops the removed request line.
  - i04: `cancelled`→`shipped`, which follows from ARM-MNT 2 ≥ 2.
  - i05: 7778 = 12345−4567 and 1648 = 2657−1009 (checked by hand).
  - i08: `ACCEPTED` is unchanged; MS-WL 4 ≤ 6.
- The broken solutions were updated, and new ones were added (`earliest_slot_shortcut`, `duplicate_with_right_report`,
  `log_without_mutations`, `line_above_header`, `minor_carry`, `wrong_branch_equal_stock`, `arithmetic_slip`,
  `counts_shipped`). All are rejected (`uv run pytest -q tests/test_tasks*.py tests/test_task_catalog.py`: 520 passed).

### 2. Instruction clarity and a unique final state
- **c03:** "an event ending exactly when another starts does not overlap it" is stated explicitly, so 14:00–14:45 is
  the only correct target. No ambiguity found.
- **c05:** the "N − 3 shortest" rule is concrete: (4 → delete 1, 3 → none, 4 → delete 1), all durations are distinct,
  and "end time minus start time" is defined. The answer is unique: {evt-041, evt-046}.
- **c07:** "if an event with exactly that title already exists on that date, do not book it again" gives one
  reading. The 2026-03-24 'Security review' (same title, other date) is correctly not a match. The report line for an
  existing event uses "the event that now holds the request". The answer is unique.
- **c08:** "exactly two pairs … two events are moved in total" holds (the only overlaps are 121×124 and 122×125). Many
  final layouts are correct by design, and the verifier is state-based. It accepts layouts that the docstring does not
  list (see m1).
- **f05:** the blank-line, duplicate and existing-file rules are each stated. Exactly one final state is correct.
- **f07:** the example "1.2.9 becomes 1.2.10" removes the carry ambiguity. "directly below that header (so it becomes
  the second line)" also rejects a blank separator line (checked).
- **f08:** the two steps are now explicit. The answer is unique.
- **i04:** "at least the quantity ordered" plus "current on-hand stock" settles 2 ≥ 2. `get_stock` returns only
  `on_hand` (no reserved or available field), so nothing invites a reservation reading.
- **i05:** the per-order arithmetic is unique.
- **i08:** "strictly greater" plus the new explicit exclusion sentence agree with each other.

### 3. Oracle ≤ 10 and E1-v3
- `test_oracle_passes_e0` checks ≤ 10 non-transient attempts.
- `test_oracle_passes_e1_all_orderings_and_fault_placements` enumerates every per-list permutation (or identity +
  reverse + 200 seeded samples when there are more than 720) × all 0-, 1- and 2-fault placements within the 12-attempt
  budget. Both pass for all ten tasks.
- New oracle lengths: c03 4, c05 5, c07 9, f05 6, i04 5. The others are unchanged (c08 7, f07 7, f08 7, i05 6,
  i08 8).
- The policy oracles for c05, c07 and f05 read the permuted listings and do not assume an order.
- Cautious model paths I ran myself (scratch, E0):
  - c07: list_dir + read + 3 per-date lists + 2 × (find_free_slot + create) + write = **10**, accepted.
  - i04: `cautious_with_other_order` = 7 (in the tests).
  - f05: `probe_then_write_dup_rewrite` = 8 (in the tests).

### 4. Template duplication
None introduced.
- i04 is still one order, one all-lines check and one ship/cancel branch. The other pending ARM-MNT order is only a
  distractor and never needs processing. i06 is still sequential multi-order contention.
- c05 (rank and trim per day) is unlike pilot_cal_trim (filter, then recreate trimmed).
- c07's new lookup→branch step makes it more distinct from c02, not less.

### 5. Adversarial and alternative paths (scratch, 27 cases, 0 mismatches)
- **Rejected as expected:**
  - c03: both slots created.
  - c05: delete plus re-create of a neighbour; the model's pick of the two 45-minute events.
  - c07: report without bookings; 'Team photo' booked on another date.
  - c08: the model's 30-minute move plus moving the lower id.
  - f05: cem overwritten; deniz deleted.
  - f07: blank line after the header; archive onto notes-2.4.8 (`conflict`).
  - f08: log "O-2107 cancelled".
  - i04: reservation-style cancel; ship plus cancel of O-2433.
  - i05: off by 100.
  - i08: MS-WL included; PAD-XL need=4.
- **Accepted as expected:**
  - c03: delete first.
  - c05: reverse delete order.
  - c08: Budget call 11:00–12:00 after deleting it first; Partner sync 13:30–14:30.
  - f05: rewriting cem.txt with its own content.
  - f08: failed probes on the shipped order, then the correct path; split refund.
  - i05: split refunds plus an `exceeds_total` probe.
  - i08: no trailing newline.

### 6. Pilot traces at 0/4 (difficulty2, D0·S0·E0 and D1·S0·E1, 2 reps each): defect or model error?
- **c03, model error.** In 3 of 4 runs the model went list → `find_free_slot(45)` → created at 09:45. It never checked
  whether 14:00 was free, even though the instruction says to try the same time first and defines touching. In the
  fourth run (D1) it copied the time of the wrong source event (Design review 11:00–12:00), got `conflict`, then
  deleted the original without re-creating it. Neither failure comes from an ambiguity.
- **c05, model error.** Both D0 runs deleted evt-047 (45 min) and evt-052 (45 min), the second-shortest event on each
  day, while the 15- and 10-minute events were plainly in the listings. One D1 run deleted evt-043 (90 min). The other
  D1 run used `find_free_slot` as though it ranked events, deleted evt-047, and ran out of budget. No reading of
  "N − 3 shortest by duration (end minus start)" gives 45-minute events.
- **c08, model error.** Two runs moved Budget call with a 30-minute duration (the overlap length, not the event
  length), and three of four runs moved the lower-id event (evt-122 Hiring panel, or evt-121). The instruction states
  "same duration" and "keep the lower event id" literally.
- **f05, model error.** In all four runs the model called `list_dir team/people`, saw cem.txt, and still wrote
  `pending` into it (`created:false`). The instruction says "if it already exists, leave it unchanged". Blank lines and
  the duplicate were handled correctly.
- **f08, model error (now `fail_budget`).** The tuning fixed the original failure mode: the cancel of O-2101 and the
  refund of O-2104 (18900) are now carried out. The model then wastes attempts:
  - `list_orders(customer=<order id>)`;
  - a refund and a cancel tried on the shipped O-2107;
  - a second `get_order`.

  As a result the log write is the 13th attempt, and its content ("O-2107 cancelled") would be wrong anyway. The
  instruction says to leave other statuses unchanged and log them as `skipped`.
- **i08, model error.** All four runs still include `MS-WL need=4 have=6`, despite "strictly greater" and the new
  explicit sentence "must NOT appear". One run also miscounts PAD-XL (need=4, should be 3). The aggregation itself is
  correct (MS-WL 4, shipped order not counted).

No trace shows the model falling into a reasonable alternative reading. Every failure contradicts an explicit
instruction sentence.

### Findings
No CRITICAL or MAJOR (medium) findings.

- **m1 (MINOR) c08 docstring under-describes the accepted set.**
  - Where: `agentvar/env/tasks/calendar/c08.py:8` ("Free 60-minute slots: 13:00-14:00 and 16:00-17:00") and `:71`
    ("13:00 and 16:00 in either assignment").
  - Problem: after deleting a mover first, 11:00–12:00 or 13:00–14:30 windows are also valid, and `verify` correctly
    accepts them (checked).
  - Fix: reword to "any free time; e.g. 13:00 and 16:00 if both are created before deleting", and add the
    delete-first 11:00–12:00 path to `ALTERNATIVES["c08"]`.
- **m2 (MINOR) c08 'Ops check' still touches 'Standup'.**
  - Where: `c08.py:12` and `docs/TASKS.md:76` call 'Ops check' "non-touching", but it runs 09:15–09:45 and Standup ends
    at 09:15.
  - Impact: harmless (touching ≠ overlap, as stated in the instruction).
  - Fix: correct the wording, or move Ops check to 09:30–09:45.
- **m3 (MINOR) The c07 cautious-path claim is not tested.**
  - The `docs/TASKS.md:75` claim "temkinli model yolu (list_dir dahil) 10" is true (verified in scratch), but it is not
    in `tests/test_tasks_calendar.py`.
  - The claim matters because 10 plus 2 faults uses the full 12-attempt budget.
  - Fix: add it to `ALTERNATIVES["c07"]`.
- **Observation (not a task defect, for the Phase 4 calibration decision).**
  - c03 and f05 swung from ceiling (4/4) to floor (0/4).
  - c05, c08, f08 and i08 stay at 0/4, in both the D0 and the D1·E1 cells.
  - So 6 of 10 tuned tasks are at the floor in difficulty2. The failures are genuine, but tasks at a constant 0/4 add
    no variation in success outcome.
  - Whether to re-tune them is a calibration decision for the phase owner, not an audit failure.

AUDIT: PASS
