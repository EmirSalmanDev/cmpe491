"""E1-v3 wrapper: bounded faults, fault purity, list permutation, determinism, E0 canonical behaviour."""

from __future__ import annotations

import copy
import itertools

import pytest
from test_env_tools import base_state

from agentvar.env.clock import VirtualClock
from agentvar.env.faults import TRANSIENT, EpisodeEnv
from agentvar.env.oracle import run_calls_policy
from agentvar.env.task import Call, as_policy
from agentvar.env.tools import call_tool

LIST_CALLS = [Call("list_orders", {}), Call("list_events", {}), Call("list_dir", {"path": "a"})]
KEY = {"list_orders": "order_id", "list_events": "event_id", "list_dir": "path"}


def _many_state() -> dict:
    s = base_state()
    for i in range(10):
        s["inventory"]["orders"][f"O-{100 + i}"] = {
            "order_id": f"O-{100 + i}", "customer": "Zed", "status": "delivered",
            "items": [{"sku": "S1", "qty": 1, "unit_price_cents": 100}],
            "total_cents": 100, "refunded_cents": 0, "refunds": [],
        }  # fmt: skip
    return s


@pytest.mark.parametrize("seed", range(50))
def test_at_most_max_faults_and_state_untouched(seed):
    env = EpisodeEnv(base_state(), perturb=True, env_seed=seed, p=0.9)
    for i in range(12):
        before = copy.deepcopy(env.state)
        call = Call("refund", {"order_id": "O-2", "amount_cents": 10}) if i % 2 else Call("get_stock", {"sku": "S1"})
        resp, info = env.step(call)
        if info["fault"]:
            assert resp == TRANSIENT and env.state == before
    assert env.n_faults == 2 and env.n_attempts == 12


def test_fault_schedule_and_eligibility():
    env = EpisodeEnv(base_state(), perturb=True, env_seed=0, fault_schedule={1})
    _, i0 = env.step(Call("bogus", {}))  # not eligible: does not consume an eligible index
    _, i1 = env.step(Call("read_file", {"path": 3}))  # invalid args: not eligible
    r2, i2 = env.step(Call("get_stock", {"sku": "S1"}))  # eligible k=0
    r3, i3 = env.step(Call("get_stock", {"sku": "nope"}))  # eligible k=1 -> faulted (domain error still eligible)
    r4, i4 = env.step(Call("get_stock", {"sku": "nope"}))  # k=2 -> real not_found
    assert [i["eligible"] for i in (i0, i1, i2, i3, i4)] == [False, False, True, True, True]
    assert [i["fault"] for i in (i0, i1, i2, i3, i4)] == [False, False, False, True, False]
    assert r3 == TRANSIENT and r4["error"] == "not_found" and r2["on_hand"] == 3
    assert [i["attempt_idx"] for i in (i0, i1, i2, i3, i4)] == [0, 1, 2, 3, 4]
    assert [i["virtual_time"] for i in (i0, i1, i2, i3, i4)] == [1, 2, 3, 4, 5]


def test_fault_on_mutating_call_skips_transition():
    env = EpisodeEnv(base_state(), perturb=True, env_seed=0, fault_schedule={0, 1, 2})
    for _ in range(2):
        resp, info = env.step(Call("refund", {"order_id": "O-2", "amount_cents": 100}))
        assert info["fault"] and env.state == base_state()
    resp, info = env.step(Call("refund", {"order_id": "O-2", "amount_cents": 100}))  # budget of 2 exhausted
    assert not info["fault"] and resp["refunded_cents"] == 100


@pytest.mark.parametrize("seed", range(30))
def test_permutation_preserves_items_and_is_stable(seed):
    s = _many_state()
    env = EpisodeEnv(s, perturb=True, env_seed=seed, p=0.0)
    for call in LIST_CALLS:
        _, canonical = call_tool(s, call)
        r1, _ = env.step(call)
        r2, _ = env.step(call)
        assert r1 == r2  # stable within an episode
        key = lambda it, t=call.tool: it[KEY[t]]  # noqa: E731
        assert sorted(r1["items"], key=key) == canonical["items"]  # same multiset, canonical = sorted by identity


def test_permutation_depends_on_seed_and_is_deterministic():
    s = _many_state()
    orders = set()
    for seed in range(20):
        a, ia = EpisodeEnv(s, perturb=True, env_seed=seed, p=0.0).step(Call("list_orders", {}))
        b, _ = EpisodeEnv(s, perturb=True, env_seed=seed, p=0.0).step(Call("list_orders", {}))
        assert a == b
        ids = tuple(i["order_id"] for i in a["items"])
        assert ia["list_permuted"] == (ids != tuple(sorted(ids)))
        orders.add(ids)
    assert len(orders) > 10


def test_relative_order_consistent_across_filtered_lists():
    s = _many_state()
    env = EpisodeEnv(s, perturb=True, env_seed=7, p=0.0)
    full = [i["order_id"] for i in env.step(Call("list_orders", {}))[0]["items"]]
    sub = [i["order_id"] for i in env.step(Call("list_orders", {"customer": "Zed"}))[0]["items"]]
    assert sub == [x for x in full if x in set(sub)]


def test_order_fn_override_and_validation():
    env = EpisodeEnv(base_state(), perturb=True, env_seed=0, p=0.0, order_fn=lambda t, items: items[::-1])
    r, info = env.step(Call("list_orders", {}))
    assert [i["order_id"] for i in r["items"]] == ["O-3", "O-2", "O-1"] and info["list_permuted"]
    bad = EpisodeEnv(base_state(), perturb=True, env_seed=0, p=0.0, order_fn=lambda t, items: items[:1])
    with pytest.raises(ValueError):
        bad.step(Call("list_orders", {}))


@pytest.mark.parametrize("seed", range(20))
def test_e0_canonical_and_no_faults(seed):
    s = _many_state()
    env = EpisodeEnv(s, perturb=False, env_seed=seed, p=1.0, fault_schedule={0, 1})
    for call in LIST_CALLS * 3:
        r, info = env.step(call)
        assert r == call_tool(s, call)[1] and not info["fault"] and not info["list_permuted"]
    assert env.n_faults == 0


def test_fault_rate_close_to_p():
    # fraction of seeds whose k-th eligible attempt would fault, ignoring the cap
    hits = n = 0
    for seed in range(2000):
        env = EpisodeEnv(base_state(), perturb=True, env_seed=seed, max_faults=10**9)
        for _ in range(5):
            _, info = env.step(Call("get_stock", {"sku": "S1"}))
            hits += info["fault"]
            n += 1
    assert abs(hits / n - 0.10) < 0.015


def test_env_does_not_mutate_initial_state_and_finish_rejected():
    s = base_state()
    env = EpisodeEnv(s, perturb=True, env_seed=1)
    env.step(Call("delete_file", {"path": "root.md"}))
    assert s == base_state()
    with pytest.raises(ValueError):
        env.step(Call("finish"))


def test_run_calls_policy_budget():
    env = EpisodeEnv(base_state(), perturb=True, env_seed=0, fault_schedule={0, 1})
    out = run_calls_policy(as_policy([Call("get_stock", {"sku": "S1"})] * 11), env)
    assert out["n_attempts"] == 12 and not out["finished"]  # 2 faults + 10 successes, 11th never made
    env = EpisodeEnv(base_state(), perturb=False, env_seed=0)
    out = run_calls_policy(as_policy([Call("get_stock", {"sku": "S1"})] * 3), env)
    assert out["n_attempts"] == 3 and out["finished"]


def test_virtual_clock():
    c = VirtualClock()
    assert c.now == 0 and [c.advance() for _ in range(3)] == [1, 2, 3]


def test_fault_placements_cover_all_pairs():
    # sanity of the enumeration helper semantics used in test_tasks: schedule {a, b} with a < b yields 2 faults
    for a, b in itertools.combinations(range(4), 2):
        env = EpisodeEnv(base_state(), perturb=True, env_seed=0, fault_schedule={a, b})
        out = run_calls_policy(as_policy([Call("get_stock", {"sku": "S1"})] * 3), env)
        assert env.n_faults == 2 and out["finished"] and out["n_attempts"] == 5
