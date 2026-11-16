"""ex_inv_medium: find which of a customer's delivered orders holds a SKU, refund only that line.

Structure: filter-list -> per-item lookup -> compute amount -> partial refund. The list order of the customer's
delivered orders is perturbed under E1, so the oracle is a policy that reads the order ids from the observation.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks._verify import unexpected_changes

CUSTOMER = "Dana Reyes"
SKU = "CBL-USBC"
TARGET = "O-1031"
REFUND = 3 * 899  # qty x unit price of the CBL-USBC line in O-1031


def _order(oid: str, customer: str, status: str, items: list[tuple[str, int, int]]) -> dict[str, Any]:
    lines = [{"sku": s, "qty": q, "unit_price_cents": p} for s, q, p in items]
    return {
        "order_id": oid,
        "customer": customer,
        "status": status,
        "items": lines,
        "total_cents": sum(q * p for _, q, p in items),
        "refunded_cents": 0,
        "refunds": [],
    }


def initial_state() -> State:
    orders = [
        _order("O-1031", CUSTOMER, "delivered", [("CBL-USBC", 3, 899), ("CHG-65W", 1, 3499)]),
        _order("O-1047", CUSTOMER, "delivered", [("CHG-65W", 1, 3499), ("CASE-13", 1, 2599)]),
        _order("O-1052", CUSTOMER, "pending", [("CBL-USBC", 1, 899)]),
        _order("O-1060", "Ari Moss", "delivered", [("CBL-USBC", 2, 899)]),
        _order("O-1063", "Ari Moss", "shipped", [("CASE-13", 2, 2599)]),
    ]
    return {
        "files": {},
        "inventory": {
            "orders": {o["order_id"]: o for o in orders},
            "stock": {"CBL-USBC": 12, "CHG-65W": 4, "CASE-13": 0},
        },
        "calendar": {"today": "2026-03-02", "next_seq": 1, "events": {}},
    }


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: O-1031 refunded exactly 2697 cents more than initially; status still delivered.

    Accepted: one refund of 2697 or several partial refunds summing to 2697 (same end state of money); any
    read-only lookups in any order. Rejected: wrong order, wrong amount, double refund, any status/stock change,
    any change to other orders or other domains.
    """
    o0 = initial["inventory"]["orders"][TARGET]
    o1 = final.get("inventory", {}).get("orders", {}).get(TARGET)
    goal = (
        o1 is not None
        and o1["refunded_cents"] - o0["refunded_cents"] == REFUND
        and sum(o1["refunds"]) == o1["refunded_cents"]
        and o1["refunds"][: len(o0["refunds"])] == o0["refunds"]
    )
    allowed = {
        ("inventory", "orders", TARGET, "refunded_cents"),
        ("inventory", "orders", TARGET, "refunds"),
    }
    extra = unexpected_changes(initial, final, allowed)
    return bool(goal) and not extra, {"goal": bool(goal), "unexpected_changes": extra}


def oracle(history: list[ObsEntry]) -> Call:
    """List delivered orders, open each one (in observed list order), refund the line on the one holding SKU.

    Retries the same call after a transient error. Always 2 + (#delivered orders of the customer) = 4 calls.
    """
    ok = [(c, r) for c, r in history if r.get("error") != "transient"]
    if not ok:
        return Call("list_orders", {"customer": CUSTOMER, "status": "delivered"})
    ids = [it["order_id"] for it in ok[0][1]["items"]]
    fetched = [r["order"] for c, r in ok[1:] if c.tool == "get_order"]
    if len(fetched) < len(ids):
        return Call("get_order", {"order_id": ids[len(fetched)]})
    if any(c.tool == "refund" for c, _ in ok):
        return Call("finish")
    target = next(o for o in fetched if any(it["sku"] == SKU for it in o["items"]))
    amount = sum(it["qty"] * it["unit_price_cents"] for it in target["items"] if it["sku"] == SKU)
    return Call("refund", {"order_id": target["order_id"], "amount_cents": amount})


_LIST = Call("list_orders", {"customer": CUSTOMER, "status": "delivered"})
TASK = Task(
    task_id="ex_inv_medium",
    domain="inventory",
    difficulty="medium",
    instruction=(
        "Customer Dana Reyes reports that the USB-C cables (SKU CBL-USBC) in her delivered order arrived broken. "
        "Refund her for exactly those cables (quantity times unit price) on that order. Do not change anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [
            _LIST,
            Call("get_order", {"order_id": "O-1031"}),
            Call("get_order", {"order_id": "O-1047"}),
        ],
        "duplicate": [
            _LIST,
            Call("get_order", {"order_id": "O-1031"}),
            Call("refund", {"order_id": TARGET, "amount_cents": REFUND}),
            Call("refund", {"order_id": TARGET, "amount_cents": REFUND}),
        ],
        "side_effect": [
            _LIST,
            Call("get_order", {"order_id": "O-1031"}),
            Call("refund", {"order_id": TARGET, "amount_cents": REFUND}),
            Call("update_order", {"order_id": "O-1052", "status": "cancelled"}),
        ],
        "wrong_amount": [
            _LIST,
            Call("get_order", {"order_id": "O-1031"}),
            Call("refund", {"order_id": TARGET, "amount_cents": 899}),
        ],
        "wrong_order": [
            Call("list_orders", {"customer": CUSTOMER}),
            Call("refund", {"order_id": "O-1047", "amount_cents": REFUND}),
        ],
    },
    split="example",
    structure="filter-list -> per-item lookup -> compute amount -> partial refund",
)
