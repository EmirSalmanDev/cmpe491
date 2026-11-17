"""pilot_inv_except (pilot, medium): mark a customer's shipped orders delivered, except those containing a SKU.

Structure: filter -> lookup -> exclusion-update (absent from the main set, audit C2). The customer has three shipped
orders; two contain the held SKU VASE-GLS and must stay shipped, one is delivered. The customer's pending and
delivered orders and another customer's shipped order are distractors. Policy oracle (list order is permuted).
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.inventory._common import FINISH, check_inventory, make_state, ok_history, order

CUSTOMER = "Lena Hoffmann"
HELD = "VASE-GLS"
TARGET = "O-2903"


def initial_state() -> State:
    return make_state(
        [
            order("O-2901", CUSTOMER, "shipped", [(HELD, 1, 3500), ("CANDLE-S", 2, 600)]),
            order("O-2902", CUSTOMER, "pending", [(HELD, 1, 3500)]),
            order(TARGET, CUSTOMER, "shipped", [("CANDLE-S", 4, 600)]),
            order("O-2904", CUSTOMER, "delivered", [("FRAME-A4", 1, 1800)]),
            order("O-2905", CUSTOMER, "shipped", [("FRAME-A4", 1, 1800), (HELD, 2, 3500)]),
            order("O-2906", "Jonas Berg", "shipped", [("CANDLE-S", 1, 600)]),
        ],
        {HELD: 4, "CANDLE-S": 25, "FRAME-A4": 6},
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: O-2903 delivered; O-2901 and O-2905 (contain VASE-GLS) stay shipped; nothing else changed.

    Accepted: filtered or unfiltered listings, any lookup order. Rejected: delivering the held orders, touching
    O-2902/O-2904 or the other customer's shipped O-2906, refunds.
    """
    return check_inventory(initial, final, statuses={TARGET: "delivered"})


_LIST = Call("list_orders", {"customer": CUSTOMER, "status": "shipped"})


def oracle(history: list[ObsEntry]) -> Call:
    """List her shipped orders, open each (observed order), deliver those without VASE-GLS. 1 + 3 + 1 = 5 calls."""
    ok = ok_history(history)
    if not ok:
        return _LIST
    ids = [it["order_id"] for it in ok[0][1]["items"]]
    fetched = [r["order"] for c, r in ok[1:] if c.tool == "get_order"]
    if len(fetched) < len(ids):
        return Call("get_order", {"order_id": ids[len(fetched)]})
    todo = [o["order_id"] for o in fetched if all(it["sku"] != HELD for it in o["items"])]
    n_done = len(ok) - 1 - len(ids)
    if n_done < len(todo):
        return Call("update_order", {"order_id": todo[n_done], "status": "delivered"})
    return FINISH


_GETS = [Call("get_order", {"order_id": o}) for o in ("O-2901", "O-2903", "O-2905")]
_DELIVER = Call("update_order", {"order_id": TARGET, "status": "delivered"})
TASK = Task(
    task_id="pilot_inv_except",
    domain="inventory",
    difficulty="medium",
    instruction=(
        "The courier confirms that every shipped order of customer Lena Hoffmann has arrived, except any order that "
        "contains SKU VASE-GLS, which is still held at the depot. Mark each of her arrived orders as delivered. "
        "Do not change any other order."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [_LIST, *_GETS],
        # Transitions cannot be repeated on one order; the duplicate repeats the delivery on another customer's
        # shipped order.
        "duplicate": [_LIST, *_GETS, _DELIVER, Call("update_order", {"order_id": "O-2906", "status": "delivered"})],
        "side_effect": [_LIST, *_GETS, _DELIVER, Call("update_order", {"order_id": "O-2902", "status": "shipped"})],
        "ignore_exception": [
            _LIST,
            *(Call("update_order", {"order_id": o, "status": "delivered"}) for o in ("O-2901", "O-2903", "O-2905")),
        ],
    },
    split="pilot",
    structure="filter->lookup->exclusion-update",
)
