"""Task contract tests, parametrised over every registered task (task-authoring skill, PROTOCOL §2 E1-v3, §4)."""

from __future__ import annotations

import copy
import itertools
import json
import math
import random
from collections.abc import Iterator
from typing import Any

import pytest

from agentvar.env.faults import EpisodeEnv
from agentvar.env.oracle import run_calls_policy
from agentvar.env.task import Call, Task, as_policy
from agentvar.env.tasks import all_tasks, get_task
from agentvar.env.tools import SPECS_BY_NAME, validate_call

TASKS = all_tasks()
IDS = [t.task_id for t in TASKS]
MAX_ENUM = 720
N_SAMPLES = 200
BUDGET = 12
MAX_SUCCESSFUL = 10


class CheckedEnv(EpisodeEnv):
    """EpisodeEnv that asserts a faulted attempt never changes the state."""

    def step(self, call):  # type: ignore[override]
        before = copy.deepcopy(self.state)
        resp, info = super().step(call)
        if info["fault"]:
            assert self.state == before, "faulted attempt mutated state"
        return resp, info


def _perm_order_fn(perms: list[tuple[int, ...]]):
    """The j-th list response gets perms[j] (if its length matches); later/mismatched lists stay canonical."""
    counter = {"j": 0}

    def order_fn(tool: str, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        j = counter["j"]
        counter["j"] += 1
        if j < len(perms) and len(perms[j]) == len(items):
            return [items[i] for i in perms[j]]
        return items

    return order_fn


def _list_sizes(task: Task) -> list[int]:
    env = EpisodeEnv(task.initial_state(), perturb=False, env_seed=0)
    out = run_calls_policy(as_policy(task.oracle), env)
    return [len(r["items"]) for c, r in out["history"] if SPECS_BY_NAME[c.tool].returns_list and "items" in r]


def orderings(task: Task) -> Iterator[list[tuple[int, ...]]]:
    """All per-list-call permutations if the product is <= 720, else identity + reversed + 200 seeded samples.

    This is a superset of what the hash-based E1 order can produce (it ties lists together consistently).
    """
    sizes = _list_sizes(task)
    total = math.prod(math.factorial(n) for n in sizes)
    if total <= MAX_ENUM:
        yield from (list(p) for p in itertools.product(*(itertools.permutations(range(n)) for n in sizes)))
        return
    yield [tuple(range(n)) for n in sizes]
    yield [tuple(reversed(range(n))) for n in sizes]
    rng = random.Random(f"test_tasks|{task.task_id}")
    for _ in range(N_SAMPLES):
        yield [tuple(rng.sample(range(n), n)) for n in sizes]


def schedules(n_eligible: int) -> Iterator[set[int]]:
    """0, 1 and 2 faults over every eligible-attempt placement (a fault adds one more eligible attempt)."""
    yield set()
    for a in range(n_eligible):
        yield {a}
    for a, b in itertools.combinations(range(n_eligible + 1), 2):
        if a < n_eligible:
            yield {a, b}


def _run(task: Task, *, perturb: bool, perms=None, schedule=None, policy=None) -> dict[str, Any]:
    env = CheckedEnv(
        task.initial_state(),
        perturb=perturb,
        env_seed=0,
        fault_schedule=schedule,
        order_fn=None if perms is None else _perm_order_fn(perms),
    )
    out = run_calls_policy(policy or as_policy(task.oracle), env, max_attempts=BUDGET)
    out["n_faults"] = env.n_faults
    out["n_eligible"] = env.n_eligible
    return out


def test_registry_nonempty_sorted_unique():
    assert sorted(IDS) == IDS and len(set(IDS)) == len(IDS)
    assert {"ex_files_easy", "ex_inv_medium"} <= set(IDS)
    assert all(t.split == "example" for t in all_tasks("example"))
    assert get_task("ex_inv_medium").task_id == "ex_inv_medium"


@pytest.mark.parametrize("task", TASKS, ids=IDS)
def test_task_metadata(task: Task):
    assert task.instruction and task.instruction.isascii()
    assert task.domain in {"files", "inventory", "calendar", "mixed"}
    assert task.structure
    assert {"incomplete", "duplicate", "side_effect"} <= set(task.broken_solutions)
    for calls in task.broken_solutions.values():
        assert all(validate_call(c) is None for c in calls)


@pytest.mark.parametrize("task", TASKS, ids=IDS)
def test_initial_state_fresh(task: Task):
    a, b = task.initial_state(), task.initial_state()
    assert a == b and json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    a.setdefault("files", {})["__mutated__"] = "x"
    for v in a.get("inventory", {}).get("orders", {}).values():
        v["status"] = "mutated"
    assert task.initial_state() == b


@pytest.mark.parametrize("task", TASKS, ids=IDS)
def test_oracle_passes_e0(task: Task):
    out = _run(task, perturb=False)
    ok, details = task.verify(out["final_state"], task.initial_state())
    assert out["finished"] and ok, details
    # Oracle length = non-transient attempts (successful + deliberate domain errors) <= 10 (TASKS.md, audit C1).
    # In E0 there are no transient faults, so n_attempts counts exactly those.
    assert out["n_attempts"] <= MAX_SUCCESSFUL
    # Deliberate domain errors (e.g. no_slot, insufficient_stock, conflict) are allowed; malformed calls are not.
    malformed = ("unknown_tool", "invalid_args", "invalid_value", "transient")
    bad = [r for _, r in out["history"] if r.get("error") in malformed]
    assert not bad, out["history"]


@pytest.mark.parametrize("task", TASKS, ids=IDS)
def test_oracle_passes_e1_all_orderings_and_fault_placements(task: Task):
    n_cases = 0
    for perms in orderings(task):
        clean = _run(task, perturb=True, perms=perms, schedule=set())
        ok, details = task.verify(clean["final_state"], task.initial_state())
        assert clean["finished"] and ok, (perms, details)
        assert clean["n_attempts"] <= MAX_SUCCESSFUL, perms
        for sched in schedules(clean["n_eligible"]):
            out = _run(task, perturb=True, perms=perms, schedule=sched)
            ok, details = task.verify(out["final_state"], task.initial_state())
            assert out["finished"] and ok, (perms, sorted(sched), details)
            assert out["n_faults"] == len(sched)
            assert out["n_attempts"] <= BUDGET
            n_cases += 1
    assert n_cases > 0


@pytest.mark.parametrize("task", TASKS, ids=IDS)
def test_e1_hash_order_seeds(task: Task):
    """Real (hash) E1 ordering with real seeded faults for a range of env seeds."""
    for seed in range(200):
        env = CheckedEnv(task.initial_state(), perturb=True, env_seed=seed)
        out = run_calls_policy(as_policy(task.oracle), env, max_attempts=BUDGET)
        ok, details = task.verify(out["final_state"], task.initial_state())
        assert out["finished"] and ok, (seed, details)


@pytest.mark.parametrize(
    "task,kind",
    [(t, k) for t in TASKS for k in sorted(t.broken_solutions)],
    ids=[f"{t.task_id}-{k}" for t in TASKS for k in sorted(t.broken_solutions)],
)
def test_broken_solution_fails(task: Task, kind: str):
    out = _run(task, perturb=False, policy=as_policy(task.broken_solutions[kind]))
    assert out["finished"]
    ok, details = task.verify(out["final_state"], task.initial_state())
    assert not ok, details


@pytest.mark.parametrize("task", TASKS, ids=IDS)
def test_verify_rejects_initial_state(task: Task):
    ok, _ = task.verify(task.initial_state(), task.initial_state())
    assert not ok


# Genuinely correct alternative paths that the verifier must accept (not only the oracle's path).
_CL, _VER = "project/CHANGELOG.txt", "project/VERSION"
_OLD = "release 1.2.0 approved\nrelease 1.2.1 approved\n"
ALTERNATIVES: dict[str, dict[str, list]] = {
    "ex_files_easy": {
        "no_trailing_newline": [
            Call("read_file", {"path": _CL}),
            Call("read_file", {"path": _VER}),
            Call("write_file", {"path": _CL, "content": _OLD + "release 1.3.0 approved"}),
        ],
        "explore_and_rewrite_same": [
            Call("list_dir", {"path": "project"}),
            Call("read_file", {"path": _VER}),
            Call("read_file", {"path": _CL}),
            Call("write_file", {"path": _CL, "content": _OLD + "release 1.3.0 approved\n"}),
            Call("write_file", {"path": _CL, "content": _OLD + "release 1.3.0 approved\n"}),  # idempotent
        ],
    },
    "ex_inv_medium": {
        "split_refund": [
            Call("list_orders", {"customer": "Dana Reyes"}),
            Call("get_order", {"order_id": "O-1047"}),
            Call("get_order", {"order_id": "O-1031"}),
            Call("refund", {"order_id": "O-1031", "amount_cents": 899}),
            Call("refund", {"order_id": "O-1031", "amount_cents": 1798}),
        ],
        "recover_from_errors": [
            Call("get_order", {"order_id": "O-1052"}),
            Call("refund", {"order_id": "O-1052", "amount_cents": 899}),  # invalid_state: pending, no change
            Call("get_order", {"order_id": "O-1031"}),
            Call("get_stock", {"sku": "CBL-USBC"}),
            Call("refund", {"order_id": "O-1031", "amount_cents": 2697}),
        ],
    },
}


@pytest.mark.parametrize(
    "task_id,name",
    [(t, n) for t, alts in ALTERNATIVES.items() for n in alts],
    ids=[f"{t}-{n}" for t, alts in ALTERNATIVES.items() for n in alts],
)
def test_alternative_correct_paths_accepted(task_id: str, name: str):
    task = get_task(task_id)
    out = _run(task, perturb=False, policy=as_policy(ALTERNATIVES[task_id][name]))
    ok, details = task.verify(out["final_state"], task.initial_state())
    assert ok, details
