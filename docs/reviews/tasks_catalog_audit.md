# Phase 3 catalog audit — docs/TASKS.md (before task code)

Auditor: independent `env-auditor` (did not write the catalog). Branch `phase/3-tasks` @ `72f0ee4`.
Scope: catalog only (24 main + 4 pilot rows); no task code exists yet. Inputs read: `docs/TASKS.md`, `docs/PROTOCOL.md`
§2 (E1-v3) and §4, `.claude/skills/task-authoring/SKILL.md`, `agentvar/env/{tools,task,faults,oracle}.py`,
`agentvar/env/tasks/examples/*`, `agentvar/runner/calib.py`, `agentvar/agent/prompts/system.txt`.
Evidence script: scratch `budget.py` (c06-like state; run with `uv run python`), results quoted below.

Severity: **critical** = must change before task code is written (blocks catalog approval);
**medium** = fix while writing the task file (the author must follow the stated constraint); **low** = polish.

---

## Critical

### C1. Oracle length is defined as *successful* calls, but deliberate tool errors also consume the 12-attempt budget
`docs/TASKS.md:3-4` ("Oracle uzunluğu = başarılı araç çağrısı sayısı (E0, tüm sıralamalarda ≤10)").
The budget (PROTOCOL §3, `agentvar/env/oracle.py:22-30`) counts every attempt, including domain errors
(`no_slot`, `insufficient_stock`, `conflict`, `exceeds_total`). The PROTOCOL §2 arithmetic "≤10 successful ⇒ ≤2 faults fit
in 12" only holds if the oracle makes no deliberate errors. Several catalog tasks are built *around* such errors:
c06 (iterative `no_slot`), i06 (`insufficient_stock` → cancel), i04 (recovery path), c03 (`conflict` fallback).
Demonstrated on a c06-like state: oracle = 4 successful calls but **7 attempts**; with 2 faults → 9 attempts
(`['transient','transient','no_slot','no_slot','no_slot',None,None,None,None]`). With 5 search days the same oracle is
8 attempts / 4 successes, so the catalog's "8" for c06 is apparently an attempt count while the header calls it a
success count; i06 "5–10" successful plus k `insufficient_stock` errors can exceed 10 non-transient attempts and fail
the ≤12 test under 2 faults.
**Fix:** redefine in `TASKS.md:3-4`: "oracle length = number of **non-transient attempts** (successful calls + deliberate
domain errors), must be ≤10 under every ordering". Add an `errors` sub-count to the oracle column for c03, c06, i04, i06
(e.g. `7 (3 no_slot)`) and recount every row under that definition. (PROTOCOL wording can stay; it is the special case
with zero deliberate errors — note this in `docs/DECISIONS.md`.)

### C2. i01 and i03 are the same goal template (renamed status + cardinality); pilot_inv_cancel is the same template again
`docs/TASKS.md:22`, `:24`, `:43`. i01 = `list_orders(customer,status)` → `update_order` on each result (n=1, →cancelled);
i03 = identical with n=2 and →delivered; pilot_inv_cancel = identical with →cancelled, n=2. Changing the target status
and the number of hits is exactly the "renamed template" PROTOCOL §4 excludes, and the pilot task is a direct pretest of
both main tasks.
**Fix:** keep i01 as is; replace i03 with a structurally different easy task, e.g. *chained transition on one entity*
("Order O-x was handed to the courier and has already arrived: record both steps" → `update_order shipped` then
`update_order delivered`; 2–3 calls, tests the state machine and the stock decrement) or *argmax select*
("cancel the pending order of customer X with the largest total"; totals strictly distinct). Replace pilot_inv_cancel with a structure absent from the main set, e.g. "mark every shipped order of customer X as delivered **except** the one containing SKU Y" (filter → per-order lookup → exclusion).

### C3. c06 is order-dependent and its "placeholder" has a natural second reading
`docs/TASKS.md:35`. If 'HOLD workshop' lies inside 16–20 March (the natural design for a workshop placeholder), deleting
it before searching changes the answer. Scratch run: on the HOLD day, `find_free_slot(90)` returns 10:30–12:00 before
deletion and **09:00–10:30 after** deletion. Both orders satisfy the instruction text, and a competent human would
likely read "HOLD workshop" as *the slot reserved for this workshop* (i.e. put the Workshop where the HOLD is). The
verifier cannot judge this fairly.
**Fix (pick one, write it into the instruction):** (a) place 'HOLD workshop' outside the search window (e.g. 2026-03-13)
and call it "the stale placeholder from the cancelled plan", and ensure no day's `no_slot` status depends on it; or
(b) state explicitly "the placeholder is to be removed first; its time counts as free", and compute the expected slot
from the post-deletion state. Also state "at the earliest 90-minute slot within 09:00–17:00 on that day".

---

## Medium

### M1. i06 oracle range "5–10" contradicts the hard label and "no stock contention" is not guaranteed by the summary
`docs/TASKS.md:27`. With no contention, the oracle length is fixed by the initial state, so a range means the state is
undecided; the lower bound 5 is below the hard minimum 7. Also, shipping decrements stock, so "no contention" must be a
stated invariant: every unshippable order must be short against the **initial** stock, and per SKU the summed demand of
all shippable orders must be ≤ initial stock (otherwise processing order changes which orders ship).
**Fix:** pin the state (e.g. 5 pending, 2 short → 1 list + 5 ship attempts + 2 cancels = 8 non-transient attempts) and
assert both invariants in a unit test. Consider instead (see M2) adding contention with an explicit priority rule.

### M2. i04 and i06 are single-order vs bulk versions of the same rule ("ship if in stock, else cancel")
`docs/TASKS.md:25`, `:27`. Not a pure rename (i06 adds a loop), but the decision rule and tool path are identical.
**Fix:** differentiate i06 by introducing deliberate contention resolved by an instruction-stated rule
("fulfil pending orders in ascending order-id order; cancel any that can no longer be fully shipped"). This is
order-*about* by design (allowed by SKILL.md), the verifier stays deterministic, and it becomes one of the most
E1-sensitive tasks (E0 lists come sorted by id, E1 lists do not).

### M3. Pilot tasks mirror main templates
pilot_mixed_refunds (`:45`) ≈ f08 (`:21`): read a file of order ids → look up status → conditional inventory mutation
→ write log. pilot_cal_morning (`:44`) ≈ c04 (`:33`): filter-delete on one day → create (c04 only adds a search).
pilot_files_bak (`:42`) ≈ f04/f01 (scan → bulk move, filter by name instead of content). Risk is moderate (the agent has
no memory, and PROTOCOL §9 already runs main tasks in the `pilot` domain for difficulty calibration), but pilot results
are used to fix r, delta and the interval method and should not be tuned on near-copies of main tasks.
**Fix:** keep domains/tools, change goal structures, e.g. pilot_files_bak → "rename every `*.bak` in `data/` by removing
the suffix unless the target exists" (rename-with-collision branch); pilot_cal_morning → "shorten every event on day D
that runs past 17:00 to end at 17:00" (recreate with trimmed end); pilot_mixed_refunds → "write `finance/summary.txt`
with the total refunded cents per customer" (read-only aggregation, no mutation).

### M4. Main tasks overlap with the example tasks that were already run by the agent in calibration
`agentvar/runner/calib.py:166` runs `ex_files_easy` and `ex_inv_medium` (domain `calib`). i07 (`:28`) uses the same SKU
`CBL-USBC` and the same "refund the cable line on a customer's delivered order" core as `ex_inv_medium`; f07 (`:20`) uses
`project/VERSION` + changelog line insertion like `ex_files_easy`. Structures differ enough to count as distinct tasks,
but entity reuse links calib observations to main tasks.
**Fix:** use different SKUs/customers/paths in i07 and f07 (e.g. SKU `HDMI-2M`, `app/VERSION`, `HISTORY.md`).

### M5. Calendar instructions must state the working-hours window
c02, c03, c04, c06, c07 (`:31-36`) say "earliest free slot". `find_free_slot` searches 09:00–17:00 only
(`tools.py:452-468`), but `create_event` accepts 00:00–23:59; "earliest free 60 minutes" read literally is 00:00.
**Fix:** every such instruction says "the earliest free N-minute slot between 09:00 and 17:00"; verifiers accept the
result reached by `list_events` + manual gap computation as well as via `find_free_slot`.

### M6. c07: same-date requests make the outcome processing-order dependent
`docs/TASKS.md:36`. If two requests share a date, whichever is booked first takes the earliest slot; the report line
order is also unspecified.
**Fix:** either give all requests distinct dates, or state "process the requests in file order" (file content is not a
permuted list, so this is E1-stable) and "one line per request in file order, format `<title>;<date>;<start>-<end>`".
Verifier accepts a trailing newline or not.

### M7. c05 has a 2-call path and needs a tie / feasibility guarantee
`docs/TASKS.md:34`. `list_events()` without `date` returns all events, so `list_events` + `create_event` solves it in 2
calls (easy). Also the fewest-events day must be unique and must have 12:00–13:00 free.
**Fix:** make it genuinely medium with a branch: "the day with the fewest events **on which 12:00–13:00 is free**", with
the global minimum day blocked at 12:30 (so a naive argmax fails); assert uniqueness of the answer in a test. Record the
oracle as the shortest path.

### M8. f08 needs a third branch and an output spec
`docs/TASKS.md:21`. Behaviour for a listed order that is `shipped` (or already cancelled) is undefined; log line format
and order are unspecified; "full refund" must mean `total_cents − refunded_cents` (not `total_cents`) if any order
already has a partial refund.
**Fix:** state the rule for every status in the file ("otherwise leave it unchanged and log `skipped`"), include one such
order as a trap, fix the line format `<order_id> <action>` and "in file order". Note `list_orders` returns status and
total, so a `read` + `list_orders` + mutations + `write` path must be accepted.

### M9. c08: verifier must be fully state-based
`docs/TASKS.md:37`. Valid answers are many (any free time of the same duration). The verifier must identify moved events
by title/date/duration (new ids from `next_seq`), require: kept events unchanged, both moved events on 2026-03-24 within
09:00–17:00, no overlaps on that day, nothing else changed. Pairs must be disjoint (no chain A–B–C), titles unique.
Note that create-before-delete is constrained by the old event still existing; both orders must remain solvable.
**Fix:** write those predicates into the verifier docstring and add an alternative-path test (delete-first and
create-first; moving the higher-id event of pair 2 first).

---

## Low

- **L1** f04 `:17` "5–6" — fix the number of ERROR files; avoid substrings like `NO ERRORS`/`error` (case) or state
  "contains the uppercase word ERROR"; make sure `logs/errors/` names cannot collide.
- **L2** f02 `:15` — state "files directly inside `inbox/`" and keep no subdirectory there (or add one as a trap and say
  so); accept `"3"` and `"3\n"`.
- **L3** f05 `:18` — roster names must be safe single path segments (e.g. lowercase single tokens) and the instruction
  must give the exact filename rule; accept `pending` with or without newline.
- **L4** f06 `:19` — parts must end in `\n` so concatenation is unambiguous; accept the `move a→full` + `write` path.
- **L5** f07 `:20` — give the exact changelog line; use a version whose patch is not 9 (or say "1.4.9 → 1.4.10").
- **L6** c04 `:33` — "starts with 'Tentative'" also matches "Tentatively…"; either avoid such titles or say
  "titles beginning with `Tentative:`".
- **L7** c03 `:32` — choose a Mon–Thu source date so "next day" is not a weekend; verifier keys on title/date/time,
  not event id.
- **L8** i04 `:25` — the `insufficient_stock` path solves it in 2 attempts (easy-length); acceptable, but say in the
  catalog that the oracle is the check path and the verifier is path-free.
- **L9** i08 `:29` — say "strictly exceeds"; include one SKU with need == have as a trap; every pending SKU must exist in
  `stock` (no `not_found`); keep n_pending + n_skus ≤ 8.
- **L10** Domain column `mixed` (f08, i08, c07) vs per-domain counts in `:8` — record which domain each mixed task is
  counted under in the `Task.domain` field / analysis stratification.
- **L11** E1 exposure: ~10 tasks never act on a list of ≥2 items (f03, f05, f06, f07, f08, i02, i04, c02, c06, c07), so
  only faults (P(≥1 fault) ≈ 19% at 2 attempts, ≈ 57% at 8) can affect them. Balance is acceptable, but in list-using
  easy tasks (f01, i01, c01) make the list contain ≥3 items with distractors so permutation actually moves the target
  (i01: `list_orders(customer, pending)` returns 1 item — use a list the agent must filter, or add a second customer
  order in another status).

## Checks that passed

- Domain × difficulty spread matches `:8` (files 3/3/2, inventory 3/2/3, calendar 2/3/3; 8/8/8 overall); all calendar
  dates are weekdays (Mar 3, 4, 9, 10–12, 16–20, 24, 2026).
- Feasibility: under the corrected definition (C1) every row can be built with ≤10 non-transient attempts in every list
  ordering (file contents and fixed ids are order-free; list permutation never changes the set of ids to touch).
- Money is integer cents throughout; no task needs rounding. No task depends on list order (except the proposed M2).
- Remaining main pairs are structurally distinct (f01/f03/f04/f05/f06/f07; i02/i05/i07/i08; c01–c08 compositions add
  real dependencies, e.g. c04 deletion frees the slot).

CATALOG: CHANGES REQUIRED
