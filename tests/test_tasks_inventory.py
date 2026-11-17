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
# Catalog oracle lengths (non-transient attempts under E0). i06: catalog 8 (2) -> implemented 8 (0), see i06 docstring.
ORACLE_LEN = {"i01": 2, "i02": 2, "i03": 2, "i04": 4, "i05": 6, "i06": 8, "i07": 8, "i08": 8, "pilot_inv_except": 5}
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
    assert i06.simulate(sorted(i06.PENDING), i06.STOCK) == i06.EXPECTED
    assert sorted(i06.EXPECTED.values()).count("cancelled") == 2


def test_i06_every_pending_order_shippable_against_initial_stock():
    # Each cancellation is caused by contention, not by an order that could never ship.
    for oid, items in i06.PENDING.items():
        assert all(i06.STOCK[s] >= q for s, q, _ in items), oid


def test_i06_total_demand_exceeds_stock_for_every_sku():
    for sku, have in i06.STOCK.items():
        need = sum(q for items in i06.PENDING.values() for s, q, _ in items if s == sku)
        assert need > have, sku


def test_i06_processing_order_matters():
    ids = sorted(i06.PENDING)
    outcomes = {tuple(sorted(i06.simulate(list(p), i06.STOCK).items())) for p in itertools.permutations(ids)}
    assert len(outcomes) > 1
    assert i06.simulate(list(reversed(ids)), i06.STOCK) != i06.EXPECTED
    # The cancelled order O-2615 fails on BULB-E27 while LAMP-A would still suffice ("every SKU" matters).
    left = dict(i06.STOCK)
    for oid in ("O-2611", "O-2612", "O-2614"):
        for s, q, _ in i06.PENDING[oid]:
            left[s] -= q
    assert left[i06.LAMP] >= 1 and left[i06.BULB] < 2


def test_i06_expected_state_matches_tool_semantics():
    ok, details = _run(
        get_task("i06"),
        [Call("update_order", {"order_id": o, "status": s}) for o, s in sorted(i06.EXPECTED.items())],
    )
    assert ok, details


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
        "insufficient_stock_recovery": [_u("O-2430", "shipped"), _u("O-2430", "cancelled")],
    },
    "i05": {
        "reverse_and_split": [
            Call("list_orders", {}),
            Call("refund", {"order_id": "O-2548", "amount_cents": 1000}),
            Call("refund", {"order_id": "O-2544", "amount_cents": 9800}),  # exceeds_total, no change
            Call("get_order", {"order_id": "O-2544"}),
            Call("refund", {"order_id": "O-2544", "amount_cents": 6800}),
            Call("refund", {"order_id": "O-2548", "amount_cents": 1650}),
        ],
    },
    "i06": {
        # Catalog path: try to ship in id order, cancel on insufficient_stock (8 attempts, 2 domain errors).
        "ship_attempt_recovery": [
            Call("list_orders", {"status": "pending"}),
            _u("O-2611", "shipped"),
            _u("O-2612", "shipped"),
            _u("O-2613", "shipped"),  # insufficient_stock
            _u("O-2613", "cancelled"),
            _u("O-2614", "shipped"),
            _u("O-2615", "shipped"),  # insufficient_stock
            _u("O-2615", "cancelled"),
        ],
        "ships_then_cancels": [
            _u("O-2611", "shipped"),
            _u("O-2612", "shipped"),
            _u("O-2614", "shipped"),
            _u("O-2615", "cancelled"),
            _u("O-2613", "cancelled"),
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


def test_i06_ship_attempt_path_uses_two_domain_errors():
    (_, _), out = _run(get_task("i06"), ALTERNATIVES["i06"]["ship_attempt_recovery"])
    errors = [r["error"] for _, r in out["history"] if "error" in r]
    assert errors == ["insufficient_stock", "insufficient_stock"] and out["n_attempts"] == 8
