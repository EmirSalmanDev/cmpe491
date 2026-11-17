"""i07 (hard): faulty-product report -> refund the SKU line on delivered orders, cancel pending orders with it.

Structure: filter -> lookup -> conditional-mixed-mutation. The customer has five orders: delivered with HDMI-2M
(refund that line), delivered without it, pending with it (cancel), pending without it, and shipped with it (trap:
neither rule applies). Another customer also has HDMI-2M orders (must stay untouched). Each order must be opened to
see its items; under E1 the list order (and so the lookup order) is permuted, hence a policy oracle.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.inventory._common import FINISH, check_inventory, make_state, ok_history, order

CUSTOMER = "Tomas Lindqvist"
SKU = "HDMI-2M"
PRICE = 1299
REFUND_ORDER, REFUND = "O-2701", 2 * PRICE
CANCEL_ORDER = "O-2705"


def initial_state() -> State:
    return make_state(
        [
            order(REFUND_ORDER, CUSTOMER, "delivered", [(SKU, 2, PRICE), ("TV-WM", 1, 3999)]),
            order("O-2702", "Nora Quist", "delivered", [(SKU, 1, PRICE)]),
            order("O-2703", CUSTOMER, "delivered", [("TV-WM", 1, 3999)]),
            order("O-2704", "Nora Quist", "pending", [(SKU, 2, PRICE)]),
            order(CANCEL_ORDER, CUSTOMER, "pending", [(SKU, 1, PRICE), ("RMT-UNI", 1, 1899)]),
            order("O-2706", CUSTOMER, "pending", [("RMT-UNI", 1, 1899)]),
            order("O-2708", CUSTOMER, "shipped", [(SKU, 3, PRICE)]),
        ],
        {SKU: 7, "TV-WM": 2, "RMT-UNI": 5},
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: O-2701 refunded exactly +2598 (status stays delivered) and O-2705 cancelled without refund.

    Accepted: any lookup order, either mutation first, the refund split into several refunds, filtered or
    unfiltered listings. Rejected: refunding only one unit, double refund, refunding/cancelling O-2705 with refund,
    touching O-2703/O-2706/O-2708 (shipped trap) or the other customer's orders.
    """
    return check_inventory(initial, final, statuses={CANCEL_ORDER: "cancelled"}, refunds={REFUND_ORDER: REFUND})


_LIST = Call("list_orders", {"customer": CUSTOMER})


def oracle(history: list[ObsEntry]) -> Call:
    """List the customer's orders, open all of them (observed order), then apply the rules. 1 + 5 + 2 = 8 calls."""
    ok = ok_history(history)
    if not ok:
        return _LIST
    ids = [it["order_id"] for it in ok[0][1]["items"]]
    fetched = [r["order"] for c, r in ok[1:] if c.tool == "get_order"]
    if len(fetched) < len(ids):
        return Call("get_order", {"order_id": ids[len(fetched)]})
    actions: list[Call] = []
    for o in fetched:
        line = sum(it["qty"] * it["unit_price_cents"] for it in o["items"] if it["sku"] == SKU)
        if line and o["status"] == "delivered":
            actions.append(Call("refund", {"order_id": o["order_id"], "amount_cents": line}))
        elif line and o["status"] == "pending":
            actions.append(Call("update_order", {"order_id": o["order_id"], "status": "cancelled"}))
    n_done = len(ok) - 1 - len(ids)
    return actions[n_done] if n_done < len(actions) else FINISH


_GETS = [Call("get_order", {"order_id": o}) for o in ("O-2701", "O-2703", "O-2705", "O-2706", "O-2708")]
_REF = Call("refund", {"order_id": REFUND_ORDER, "amount_cents": REFUND})
_CAN = Call("update_order", {"order_id": CANCEL_ORDER, "status": "cancelled"})
TASK = Task(
    task_id="i07",
    domain="inventory",
    difficulty="hard",
    instruction=(
        "Customer Tomas Lindqvist reports that the HDMI cables (SKU HDMI-2M) he bought are faulty. For each of his "
        "delivered orders that contains HDMI-2M, refund the HDMI-2M line (quantity times unit price). Cancel each of "
        "his pending orders that contains HDMI-2M, without refunding it. Leave his orders in any other status, his "
        "orders without HDMI-2M, and all other customers' orders unchanged."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [_LIST, *_GETS, _REF],
        "duplicate": [_LIST, *_GETS, _REF, _CAN, _REF],
        "side_effect": [_LIST, *_GETS, _REF, _CAN, Call("update_order", {"order_id": "O-2706", "status": "cancelled"})],
        "shipped_trap": [
            _LIST,
            *_GETS,
            _REF,
            _CAN,
            Call("update_order", {"order_id": "O-2708", "status": "delivered"}),
            Call("refund", {"order_id": "O-2708", "amount_cents": 3 * PRICE}),
        ],
        "wrong_amount": [_LIST, *_GETS, Call("refund", {"order_id": REFUND_ORDER, "amount_cents": PRICE}), _CAN],
    },
    split="main",
    structure="filter->lookup->conditional-mixed-mutation",
)
