"""i02 (easy): look up a delivered order and refund the unit price of one missing unit of a SKU.

Structure: lookup -> partial-refund. The target line has quantity 2 (refunding the whole line is wrong), the order has
other lines, and the same customer has another delivered order with the same SKU (distractor).
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, State, Task
from agentvar.env.tasks.inventory._common import check_inventory, make_state, order

TARGET = "O-2215"
SKU = "CBL-AUX"
UNIT = 799


def initial_state() -> State:
    return make_state(
        [
            order("O-2211", "Marco Bellini", "delivered", [("CBL-AUX", 1, UNIT), ("ADP-35", 1, 350)]),
            order(TARGET, "Marco Bellini", "delivered", [("SPK-BT", 1, 5999), (SKU, 2, UNIT), ("ADP-35", 3, 350)]),
            order("O-2218", "Marco Bellini", "pending", [("SPK-BT", 1, 5999)]),
            order("O-2219", "Elif Kaya", "delivered", [(SKU, 2, UNIT)]),
        ],
        {"SPK-BT": 5, "CBL-AUX": 12, "ADP-35": 30},
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: O-2215 refunded exactly 799 cents more than initially; status unchanged.

    Accepted: one refund of 799 or several refunds summing to 799; any read-only lookups. Rejected: refunding the
    whole line (1598), refunding twice, refunding another order, any status/stock change.
    """
    return check_inventory(initial, final, refunds={TARGET: UNIT})


_GET = Call("get_order", {"order_id": TARGET})
_REFUND = Call("refund", {"order_id": TARGET, "amount_cents": UNIT})
TASK = Task(
    task_id="i02",
    domain="inventory",
    difficulty="easy",
    instruction=(
        "Order O-2215 was delivered, but one unit of SKU CBL-AUX was missing from the package. Refund the price of "
        "that single missing unit on order O-2215. Do not change anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=[_GET, _REFUND],
    broken_solutions={
        "incomplete": [_GET],
        "duplicate": [_GET, _REFUND, _REFUND],
        "side_effect": [_GET, _REFUND, Call("refund", {"order_id": "O-2211", "amount_cents": UNIT})],
        "wrong_amount": [_GET, Call("refund", {"order_id": TARGET, "amount_cents": 2 * UNIT})],
    },
    split="main",
    structure="lookup->partial-refund",
)
