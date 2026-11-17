---
name: task-authoring
description: Template and rules for writing agentvar benchmark tasks (initial state, instruction, verifier, oracle, broken solutions) that satisfy the E1-v3 fault budget. Use when creating, editing or testing tasks in agentvar/env/tasks.
---
# Task authoring

## File template (`agentvar/env/tasks/<domain>/<task_id>.py`)
```python
from agentvar.env.task import Task, Call

TASK = Task(
    task_id="inv_07",  # stable, unique; pilot tasks use prefix "pilot_"
    domain="inventory",  # files | inventory | calendar | mixed
    difficulty="medium",  # easy (2-3 calls) | medium (4-6) | hard (7-10, branching/recovery)
    instruction="Cancel every open order that contains an out-of-stock item, then issue a refund for each cancelled order.",
    initial_state=lambda: {...},  # pure function returning a fresh deep structure; IDs explicit, no randomness
    oracle=[
        Call("list_orders", {"status": "open"}),
        ...,
    ],  # model-free; may branch via a function oracle(state, obs) if needed
    broken_solutions={
        "incomplete": [...],  # misses part of the goal
        "duplicate": [...],  # repeats a state-changing op (e.g. double refund)
        "side_effect": [...],  # achieves goal but also does something forbidden
    },
)


def verify(final_state, initial_state) -> tuple[bool, dict]:
    # check goal AND forbidden side effects; return details for logging
    ...
```
If list orderings change which IDs the oracle must touch, write the oracle as a function of observations (`oracle_policy(obs_history) -> Call`), not a fixed list.

## Rules
- Instruction in English, unambiguous, no hints about tool names unless natural. No reliance on list order unless the task is about order.
- Verifier checks final state relative to initial state: goal predicates + "nothing else changed" (diff whitelist). Accept every correct path.
- Oracle ≤10 non-transient attempts (successful calls + deliberate domain errors such as no_slot / insufficient_stock). Budget is 12 attempts; E1-v3 may add ≤2 faulted attempts. A plausible model path (e.g. read-before-write) must also fit in ≤10.
- Hard tasks need structure: conditional branch on looked-up data, multi-entity aggregation, or recovery from a tool error message.
- Distinctness: different goal structure, not renamed entities. Keep a one-line "structure" tag in `docs/TASKS.md` (e.g. `filter→bulk-update→aggregate-write`).
- Difficulty is tuned in Phase 4 via instruction/initial state, never by loosening the verifier.

## Required tests (`tests/test_tasks.py`, parametrized over all tasks)
1. `oracle` passes under E0.
2. Under E1-v3: for every allowed list ordering (enumerate if ≤ 720 orderings, else ≥200 seeded samples + reversed + identity) × every fault placement of 0, 1, 2 faults over eligible attempts → oracle passes and uses ≤12 attempts.
3. Each broken solution fails the verifier.
4. `initial_state()` returns equal structures on repeated calls; no shared mutable state between episodes.
5. Faults never mutate state (state before faulted attempt == state after).
