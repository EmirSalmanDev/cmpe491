"""i04 (medium): check every line of one pending order against stock, then ship or cancel.

Structure: lookup -> check -> branch. Phase 4 tuning (was 4/4 at ceiling with an obvious shortage): the order now has
three lines and the correct branch is *ship*, with two boundary traps -- ARM-MNT on-hand stock exactly equals the
ordered quantity (2 == 2, "at least" holds), and another pending order (O-2433) also wants ARM-MNT, so a model that
reserves stock for other open orders wrongly cancels. The oracle is the check path (get_order + get_stock per SKU +
update, 5 calls, 0 errors); the verifier is path-free, so shipping directly (1 call) is equally accepted.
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
            order(
                TARGET,
                "Felix Wagner",
                "pending",
                [("MON-27", 1, 24900), ("ARM-MNT", 2, 3900), ("CBL-DP", 1, 1490)],
            ),
            order("O-2433", "Felix Wagner", "pending", [("ARM-MNT", 1, 3900)]),
            order("O-2435", "Felix Wagner", "delivered", [("MON-27", 1, 24900)]),
        ],
        {"MON-27": 2, "ARM-MNT": 2, "CBL-DP": 6},
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: O-2430 shipped (every line covered: MON-27 2>=1, ARM-MNT 2>=2, CBL-DP 6>=1); stock decremented by
    exactly its items (MON-27 1, ARM-MNT 0, CBL-DP 5); no refund.

    Accepted: check path, direct ship, any read-only lookups. Rejected: cancelling it (wrong branch), leaving it
    pending, touching O-2427/O-2433/O-2435.
    """
    return check_inventory(initial, final, statuses={TARGET: "shipped"})


_LOOKUPS = [
    Call("get_order", {"order_id": TARGET}),
    Call("get_stock", {"sku": "MON-27"}),
    Call("get_stock", {"sku": "ARM-MNT"}),
    Call("get_stock", {"sku": "CBL-DP"}),
]
_SHIP = Call("update_order", {"order_id": TARGET, "status": "shipped"})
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
    oracle=[*_LOOKUPS, _SHIP],
    broken_solutions={
        "incomplete": list(_LOOKUPS),
        # Transitions cannot be repeated on one order; the duplicate repeats the shipping on another pending order.
        "duplicate": [*_LOOKUPS, _SHIP, Call("update_order", {"order_id": "O-2427", "status": "shipped"})],
        "side_effect": [*_LOOKUPS, _SHIP, Call("update_order", {"order_id": "O-2433", "status": "cancelled"})],
        "wrong_branch_equal_stock": [*_LOOKUPS, Call("update_order", {"order_id": TARGET, "status": "cancelled"})],
    },
    split="main",
    structure="lookup->check->branch",
)
