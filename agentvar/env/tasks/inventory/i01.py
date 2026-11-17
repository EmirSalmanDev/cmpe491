"""i01 (easy): find a customer's single not-yet-shipped order among her orders and cancel it.

Structure: filter -> update. The customer has three orders in different statuses (the agent must filter the list),
and a near-namesake customer plus another customer have pending orders (distractors for an unfiltered listing).
Under E1 the position of the target in the list is permuted, so the oracle is a policy reading the observation.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.inventory._common import FINISH, check_inventory, make_state, ok_history, order

CUSTOMER = "Priya Nair"
TARGET = "O-2104"


def initial_state() -> State:
    return make_state(
        [
            order("O-2101", CUSTOMER, "delivered", [("DESK-LMP", 1, 3450)]),
            order("O-2102", "Priya Natarajan", "pending", [("NB-A5", 1, 499)]),
            order(TARGET, CUSTOMER, "pending", [("NB-A5", 3, 499), ("PEN-GEL", 2, 250)]),
            order("O-2107", CUSTOMER, "shipped", [("MUG-CER", 2, 1200)]),
            order("O-2109", "Omar Haddad", "pending", [("DESK-LMP", 1, 3450)]),
        ],
        {"DESK-LMP": 4, "NB-A5": 10, "PEN-GEL": 20, "MUG-CER": 6},
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: O-2104 cancelled; nothing else changed (stock untouched, no refund).

    Accepted: any read-only path (filtered or unfiltered list_orders, get_order lookups, failed attempts that leave the
    state unchanged) ending in that single status change. Rejected: cancelling other pending orders (incl. the
    near-namesake's), refunding the cancelled order, shipping anything.
    """
    return check_inventory(initial, final, statuses={TARGET: "cancelled"})


_LIST = Call("list_orders", {"customer": CUSTOMER})


def oracle(history: list[ObsEntry]) -> Call:
    """List the customer's orders, cancel the one whose status is pending. 2 calls in every ordering."""
    ok = ok_history(history)
    if not ok:
        return _LIST
    if len(ok) == 1:
        target = next(it["order_id"] for it in ok[0][1]["items"] if it["status"] == "pending")
        return Call("update_order", {"order_id": target, "status": "cancelled"})
    return FINISH


_CANCEL = Call("update_order", {"order_id": TARGET, "status": "cancelled"})
TASK = Task(
    task_id="i01",
    domain="inventory",
    difficulty="easy",
    instruction=(
        "Customer Priya Nair asked us to cancel her order that has not been shipped yet (she has exactly one such "
        "order). Cancel that order. Do not issue any refund and do not change anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [_LIST],
        # Transitions cannot be applied twice (invalid_transition), so the duplicate repeats the cancel on a second
        # pending order (the near-namesake's, as an unfiltered listing would suggest).
        "duplicate": [_LIST, _CANCEL, Call("update_order", {"order_id": "O-2102", "status": "cancelled"})],
        "side_effect": [_LIST, _CANCEL, Call("refund", {"order_id": TARGET, "amount_cents": 1997})],
        "wrong_customer": [
            Call("list_orders", {"status": "pending"}),
            Call("update_order", {"order_id": "O-2102", "status": "cancelled"}),
        ],
    },
    split="main",
    structure="filter->update",
)
