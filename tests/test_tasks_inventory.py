"""Inventory-task specific tests: i06 contention invariants, accepted alternative paths, oracle lengths."""

from __future__ import annotations

import itertools

import pytest

from agentvar.env.faults import EpisodeEnv
from agentvar.env.oracle import run_calls_policy
from agentvar.env.task import Call, as_policy
from agentvar.env.tasks import get_task
from agentvar.env.tasks.inventory import i06

INV_IDS = ["i01", "i02", "i03", "i04", "i05", "i06", "i07", "i08", "pilot_inv_except"]
# Catalog oracle lengths (non-transient attempts under E0, incl. deliberate domain errors; i06 = 10 (0)).
ORACLE_LEN = {"i01": 2, "i02": 2, "i03": 2, "i04": 5, "i05": 6, "i06": 10, "i07": 8, "i08": 8, "pilot_inv_except": 5}
DIFFICULTY = {"easy": (2, 3), "medium": (4, 6), "hard": (7, 10)}


def _run(task, calls):
    env = EpisodeEnv(task.initial_state(), perturb=False, env_seed=0)
    out = run_calls_policy(as_policy(calls), env)
    return task.verify(out["final_state"], task.initial_state()), out


@pytest.mark.parametrize("task_id", INV_IDS)
def test_oracle_length_matches_catalog_and_difficulty(task_id):
    task = get_task(task_id)
    env = EpisodeEnv(task.initial_state(), perturb=False, env_seed=0)
    out = run_calls_policy(as_policy(task.oracle), env)
    assert out["n_attempts"] == ORACLE_LEN[task_id]
    lo, hi = DIFFICULTY[task.difficulty]
    assert lo <= out["n_attempts"] <= hi


# ---------------------------------------------------------------- i06 contention invariants
def test_i06_id_order_result_is_expected():
    assert i06.simulate(sorted(i06.PENDING)) == i06.EXPECTED
    assert list(i06.EXPECTED.values()) == ["shipped", "cancelled", "shipped"]


def test_i06_every_pending_order_shippable_against_initial_stock():
    # Each cancellation is caused by contention, not by an order that could never ship.
    for oid, q in i06.PENDING.items():
        assert i06.STOCK[i06.LAMP] >= q, oid


def test_i06_total_demand_exceeds_stock():
    assert sum(i06.PENDING.values()) > i06.STOCK[i06.LAMP]


def test_i06_processing_order_matters():
    ids = sorted(i06.PENDING)
    outcomes = {tuple(sorted(i06.simulate(list(p)).items())) for p in itertools.permutations(ids)}
    assert len(outcomes) > 1
    assert i06.simulate(list(reversed(ids))) != i06.EXPECTED
    # A later order still ships after an earlier cancel (the rule continues; it does not stop at the first shortage).
    first_cancel = ids.index(next(o for o in ids if i06.EXPECTED[o] == "cancelled"))
    assert any(i06.EXPECTED[o] == "shipped" for o in ids[first_cancel + 1 :])


def test_i06_expected_state_matches_tool_semantics():
    ok, details = _run(
        get_task("i06"),
        [Call("update_order", {"order_id": o, "status": s}) for o, s in sorted(i06.EXPECTED.items())],
    )
    assert ok, details


def _i06_read_first(history):
    """Observation-only read-first policy: list, get every pending order, read stock of each SKU, then decide
    without errors in ascending-id order (audit M1: must fit <= 10 non-transient attempts)."""
    ok = [(c, r) for c, r in history if r.get("error") != "transient"]
    if not ok:
        return Call("list_orders", {"status": "pending"})
    ids = sorted(it["order_id"] for it in ok[0][1]["items"])
    orders = {r["order"]["order_id"]: r["order"] for c, r in ok if c.tool == "get_order"}
    missing = [o for o in ids if o not in orders]
    if missing:
        return Call("get_order", {"order_id": missing[0]})
    skus = sorted({it["sku"] for o in orders.values() for it in o["items"]})
    stock = {r["sku"]: r["on_hand"] for c, r in ok if c.tool == "get_stock"}
    unread = [s for s in skus if s not in stock]
    if unread:
        return Call("get_stock", {"sku": unread[0]})
    done = {c.args["order_id"] for c, r in ok if c.tool == "update_order" and r.get("ok")}
    for oid in ids:
        items = orders[oid]["items"]
        fits = all(stock[it["sku"]] >= it["qty"] for it in items)
        if fits:
            for it in items:
                stock[it["sku"]] -= it["qty"]
        if oid not in done:
            return Call("update_order", {"order_id": oid, "status": "shipped" if fits else "cancelled"})
    return Call("finish")


def test_i06_read_first_path_fits_and_passes():
    task = get_task("i06")
    env = EpisodeEnv(task.initial_state(), perturb=False, env_seed=0)
    out = run_calls_policy(_i06_read_first, env)
    ok, details = task.verify(out["final_state"], task.initial_state())
    assert ok and out["finished"], details
    assert out["n_attempts"] <= 10 and all("error" not in r for _, r in out["history"])
    # Also under E1 (hash orderings + seeded faults): still correct within the 12-attempt budget.
    for seed in range(200):
        env = EpisodeEnv(task.initial_state(), perturb=True, env_seed=seed)
        out = run_calls_policy(_i06_read_first, env)
        ok, details = task.verify(out["final_state"], task.initial_state())
        assert ok and out["finished"] and out["n_attempts"] <= 12, (seed, details)


def test_i06_oracle_is_error_free_cautious_path():
    task = get_task("i06")
    out = run_calls_policy(as_policy(task.oracle), EpisodeEnv(task.initial_state(), perturb=False, env_seed=0))
    assert out["n_attempts"] == 10 and all("error" not in r for _, r in out["history"])
    tools = [c.tool for c, _ in out["history"]]
    assert tools == ["list_orders"] + ["get_order", "get_stock", "update_order"] * 3


def test_i06_shortest_path_uses_one_insufficient_stock_error():
    (ok, details), out = _run(get_task("i06"), ALTERNATIVES["i06"]["try_ship_then_cancel"])
    assert ok, details
    errors = [r["error"] for _, r in out["history"] if "error" in r]
    assert errors == ["insufficient_stock"] and out["n_attempts"] == 5


# ---------------------------------------------------------------- genuinely correct alternative paths
def _u(oid, st):
    return Call("update_order", {"order_id": oid, "status": st})


ALTERNATIVES: dict[str, dict[str, list[Call]]] = {
    "i01": {
        "status_filter": [
            Call("list_orders", {"customer": "Priya Nair", "status": "pending"}),
            _u("O-2104", "cancelled"),
        ],
        "unfiltered_then_lookup": [
            Call("list_orders", {}),
            Call("get_order", {"order_id": "O-2104"}),
            _u("O-2104", "cancelled"),
        ],
    },
    "i02": {
        "split_refund": [
            Call("refund", {"order_id": "O-2215", "amount_cents": 400}),
            Call("refund", {"order_id": "O-2215", "amount_cents": 399}),
        ],
    },
    "i03": {
        "recover_invalid_transition": [_u("O-2320", "delivered"), _u("O-2320", "shipped"), _u("O-2320", "delivered")],
    },
    "i04": {
        "direct_ship": [_u("O-2430", "shipped")],
        "cautious_with_other_order": [
            Call("get_order", {"order_id": "O-2430"}),
            Call("list_orders", {"status": "pending"}),
            Call("get_order", {"order_id": "O-2433"}),
            Call("get_stock", {"sku": "MON-27"}),
            Call("get_stock", {"sku": "ARM-MNT"}),
            Call("get_stock", {"sku": "CBL-DP"}),
            _u("O-2430", "shipped"),
        ],
    },
    "i05": {
        "reverse_and_split": [
            Call("list_orders", {}),
            Call("refund", {"order_id": "O-2548", "amount_cents": 1000}),
            Call("refund", {"order_id": "O-2544", "amount_cents": 12345}),  # exceeds_total, no change
            Call("get_order", {"order_id": "O-2544"}),
            Call("refund", {"order_id": "O-2544", "amount_cents": 7778}),
            Call("refund", {"order_id": "O-2548", "amount_cents": 648}),
        ],
        "zero_refund_attempt_on_full_order": [
            Call("list_orders", {"status": "cancelled"}),
            Call("get_order", {"order_id": "O-2541"}),
            Call("refund", {"order_id": "O-2541", "amount_cents": 0}),  # invalid_value, no change
            Call("get_order", {"order_id": "O-2544"}),
            Call("refund", {"order_id": "O-2544", "amount_cents": 7778}),
            Call("get_order", {"order_id": "O-2548"}),
            Call("refund", {"order_id": "O-2548", "amount_cents": 1648}),
        ],
    },
    "i06": {
        "try_ship_then_cancel": [
            Call("list_orders", {"status": "pending"}),
            _u("O-2611", "shipped"),
            _u("O-2612", "shipped"),  # insufficient_stock
            _u("O-2612", "cancelled"),
            _u("O-2613", "shipped"),
        ],
        "ships_then_cancels": [_u("O-2611", "shipped"), _u("O-2613", "shipped"), _u("O-2612", "cancelled")],
        "relist_each_time": [
            Call("list_orders", {"status": "pending"}),
            Call("get_stock", {"sku": "LAMP-A"}),
            _u("O-2611", "shipped"),
            Call("list_orders", {"status": "pending"}),
            _u("O-2612", "cancelled"),
            Call("list_orders", {"status": "pending"}),
            Call("get_order", {"order_id": "O-2613"}),
            _u("O-2613", "shipped"),
        ],
    },
    "i07": {
        "cancel_first_split_refund": [
            Call("list_orders", {"customer": "Tomas Lindqvist", "status": "pending"}),
            Call("get_order", {"order_id": "O-2705"}),
            _u("O-2705", "cancelled"),
            Call("list_orders", {"customer": "Tomas Lindqvist", "status": "delivered"}),
            Call("get_order", {"order_id": "O-2701"}),
            Call("refund", {"order_id": "O-2701", "amount_cents": 1299}),
            Call("refund", {"order_id": "O-2701", "amount_cents": 1299}),
        ],
    },
    "i08": {
        "no_trailing_newline_rewrite": [
            Call("write_file", {"path": "reports/stock_alert.txt", "content": "draft"}),
            Call(
                "write_file",
                {"path": "reports/stock_alert.txt", "content": "KB-MECH need=5 have=3\nPAD-XL need=3 have=1"},
            ),
        ],
    },
    "pilot_inv_except": {
        "unfiltered_list": [
            Call("list_orders", {}),
            Call("get_order", {"order_id": "O-2905"}),
            Call("get_order", {"order_id": "O-2903"}),
            _u("O-2903", "delivered"),
        ],
    },
}


@pytest.mark.parametrize(
    "task_id,name",
    [(t, n) for t, alts in ALTERNATIVES.items() for n in alts],
    ids=[f"{t}-{n}" for t, alts in ALTERNATIVES.items() for n in alts],
)
def test_alternative_correct_paths_accepted(task_id, name):
    (ok, details), _ = _run(get_task(task_id), ALTERNATIVES[task_id][name])
    assert ok, details
