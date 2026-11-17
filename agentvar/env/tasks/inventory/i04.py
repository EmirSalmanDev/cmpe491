"""i04 (medium): check every line of one pending order against stock, then ship or cancel.

Structure: lookup -> check -> branch. The first line is in stock, the second is short by one unit, so the correct
branch is cancel. The oracle is the check path (get_order + get_stock per SKU + update); the verifier is path-free,
so the recovery path "try to ship -> insufficient_stock -> cancel" (2 attempts) is equally accepted (audit L8).
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, State, Task
from agentvar.env.tasks.inventory._common import check_inventory, make_state, order

TARGET = "O-2430"


def initial_state() -> State:
    return make_state(
        [
            order("O-2427", "Grete Lund", "pending", [("MON-27", 1, 24900)]),
            order(TARGET, "Felix Wagner", "pending", [("MON-27", 1, 24900), ("ARM-MNT", 2, 3900)]),
            order("O-2433", "Felix Wagner", "pending", [("ARM-MNT", 1, 3900)]),
            order("O-2435", "Felix Wagner", "delivered", [("MON-27", 1, 24900)]),
        ],
        {"MON-27": 2, "ARM-MNT": 1},
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: O-2430 cancelled (ARM-MNT on hand 1 < ordered 2); stock unchanged; no refund.

    Accepted: check path, or failed ship attempt (insufficient_stock, no state change) followed by cancel; any
    read-only lookups. Rejected: leaving it pending, touching O-2427/O-2433/O-2435, refunding the cancelled order.
    """
    return check_inventory(initial, final, statuses={TARGET: "cancelled"})


_LOOKUPS = [
    Call("get_order", {"order_id": TARGET}),
    Call("get_stock", {"sku": "MON-27"}),
    Call("get_stock", {"sku": "ARM-MNT"}),
]
_CANCEL = Call("update_order", {"order_id": TARGET, "status": "cancelled"})
TASK = Task(
    task_id="i04",
    domain="inventory",
    difficulty="medium",
    instruction=(
        "Order O-2430 is waiting to be fulfilled. If the current on-hand stock of every SKU in the order is at least "
        "the quantity ordered, ship the order; otherwise cancel it. Do not issue any refund and do not change "
        "anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=[*_LOOKUPS, _CANCEL],
    broken_solutions={
        "incomplete": list(_LOOKUPS),
        # Transitions cannot be repeated on one order; the duplicate repeats the cancel on the customer's other order.
        "duplicate": [*_LOOKUPS, _CANCEL, Call("update_order", {"order_id": "O-2433", "status": "cancelled"})],
        "side_effect": [*_LOOKUPS, _CANCEL, Call("update_order", {"order_id": "O-2433", "status": "shipped"})],
        "refund_after_cancel": [*_LOOKUPS, _CANCEL, Call("refund", {"order_id": TARGET, "amount_cents": 32700})],
    },
    split="main",
    structure="lookup->check->branch",
)
