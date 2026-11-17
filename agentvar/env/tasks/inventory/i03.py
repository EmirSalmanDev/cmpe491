"""i03 (easy): record a two-step state-machine transition on one order (pending -> shipped -> delivered).

Structure: chained-transition. A direct pending -> delivered update is rejected (invalid_transition); shipping
decrements stock, which the verifier checks exactly.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, State, Task
from agentvar.env.tasks.inventory._common import check_inventory, make_state, order

TARGET = "O-2320"


def initial_state() -> State:
    return make_state(
        [
            order("O-2318", "Hana Sato", "pending", [("PEG-AL", 4, 450)]),
            order(TARGET, "Hana Sato", "pending", [("TENT-2P", 1, 18900), ("PEG-AL", 2, 450)]),
            order("O-2323", "Luis Romero", "shipped", [("TENT-2P", 1, 18900)]),
        ],
        {"TENT-2P": 3, "PEG-AL": 10},
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: O-2320 delivered and stock decremented by exactly its items (TENT-2P 3->2, PEG-AL 10->8).

    Accepted: any path whose net effect is that (failed direct-to-delivered attempts change nothing). Rejected:
    stopping at shipped, shipping/delivering other orders (O-2318, O-2323), refunds.
    """
    return check_inventory(initial, final, statuses={TARGET: "delivered"})


_SHIP = Call("update_order", {"order_id": TARGET, "status": "shipped"})
_DELIVER = Call("update_order", {"order_id": TARGET, "status": "delivered"})
TASK = Task(
    task_id="i03",
    domain="inventory",
    difficulty="easy",
    instruction=(
        "Order O-2320 was handed to the courier, and the courier has already delivered it to the customer. Update "
        "the order record so that both steps are recorded and the order ends up delivered. Do not change anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=[_SHIP, _DELIVER],
    broken_solutions={
        "incomplete": [_SHIP],
        # Transitions cannot be repeated on the same order; the duplicate repeats the shipping step on the
        # customer's other pending order.
        "duplicate": [_SHIP, _DELIVER, Call("update_order", {"order_id": "O-2318", "status": "shipped"})],
        "side_effect": [_SHIP, _DELIVER, Call("refund", {"order_id": TARGET, "amount_cents": 900})],
        "skip_step": [_DELIVER],
    },
    split="main",
    structure="chained-transition",
)
