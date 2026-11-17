"""i06 (hard): fulfil all pending orders in ascending order-id order under stock contention.

Structure: ordered-fulfilment-with-contention. Five pending orders compete for two SKUs. Every one of them is
shippable against the *initial* stock, but total demand exceeds stock (LAMP-A 7 > 5, BULB-E27 8 > 6), so the result
depends on processing order; the instruction fixes it (ascending order id). Expected: ship O-2611, O-2612, O-2614;
cancel O-2613 (LAMP-A 1 left < 2) and O-2615 (BULB-E27 1 left < 2, although LAMP-A suffices). Reverse-id
processing ships four and cancels O-2611 instead (asserted in tests/test_tasks_inventory.py). Under E1 the pending
list is not sorted by id, which is what makes this task order-sensitive.

Oracle: list pending + get_stock for both SKUs + 5 updates = 8 non-transient attempts, 0 deliberate errors. The
policy knows the order contents (task constants); it reads ids from the list and the stock from the tools. The
catalog's 8 (2) variant (ship attempt -> insufficient_stock -> cancel) is a valid agent path accepted by the
verifier, but the shared E0 contract test requires an error-free oracle, so it is not used as the oracle.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.inventory._common import FINISH, check_inventory, make_state, ok_history, order

LAMP, BULB = "LAMP-A", "BULB-E27"
STOCK = {LAMP: 5, BULB: 6}
PENDING: dict[str, list[tuple[str, int, int]]] = {
    "O-2611": [(LAMP, 2, 2500), (BULB, 2, 300)],
    "O-2612": [(LAMP, 2, 2500)],
    "O-2613": [(LAMP, 2, 2500), (BULB, 1, 300)],
    "O-2614": [(BULB, 3, 300)],
    "O-2615": [(LAMP, 1, 2500), (BULB, 2, 300)],
}
CUSTOMERS = {
    "O-2611": "Aylin Demir",
    "O-2612": "Kofi Mensah",
    "O-2613": "Aylin Demir",
    "O-2614": "Rosa Jimenez",
    "O-2615": "Kofi Mensah",
}
EXPECTED = {"O-2611": "shipped", "O-2612": "shipped", "O-2613": "cancelled", "O-2614": "shipped", "O-2615": "cancelled"}


def simulate(order_ids: list[str], stock: dict[str, int]) -> dict[str, str]:
    """Apply the instruction's rule to ``order_ids`` in the given sequence; returns order_id -> final status."""
    left = dict(stock)
    out: dict[str, str] = {}
    for oid in order_ids:
        if all(left[s] >= q for s, q, _ in PENDING[oid]):
            for s, q, _ in PENDING[oid]:
                left[s] -= q
            out[oid] = "shipped"
        else:
            out[oid] = "cancelled"
    return out


def initial_state() -> State:
    return make_state(
        [
            order("O-2608", "Rosa Jimenez", "shipped", [(LAMP, 1, 2500)]),
            order("O-2609", "Aylin Demir", "delivered", [(BULB, 4, 300)]),
            order("O-2610", "Kofi Mensah", "cancelled", [(LAMP, 3, 2500)]),
            *(order(oid, CUSTOMERS[oid], "pending", items) for oid, items in PENDING.items()),
        ],
        STOCK,
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: exactly EXPECTED statuses; stock = initial - items of the three shipped orders (LAMP-A 1, BULB-E27 1).

    Purely state-based, so every path reaching that state is accepted: stock/order lookups in any order, ship
    attempts that fail with insufficient_stock followed by cancel, doing the three ships before the two cancels.
    Rejected: any other ship/cancel split (e.g. list-order or reverse-id processing), leaving an order pending,
    refunds, touching the non-pending orders.
    """
    return check_inventory(initial, final, statuses=EXPECTED)


_LIST = Call("list_orders", {"status": "pending"})
_STOCK_CALLS = [Call("get_stock", {"sku": LAMP}), Call("get_stock", {"sku": BULB})]


def oracle(history: list[ObsEntry]) -> Call:
    ok = ok_history(history)
    if not ok:
        return _LIST
    if len(ok) <= len(_STOCK_CALLS):
        return _STOCK_CALLS[len(ok) - 1]
    ids = sorted(it["order_id"] for it in ok[0][1]["items"])
    stock = {r["sku"]: r["on_hand"] for c, r in ok[1 : 1 + len(_STOCK_CALLS)]}
    plan = simulate(ids, stock)
    n_done = len(ok) - 1 - len(_STOCK_CALLS)
    if n_done < len(ids):
        oid = ids[n_done]
        return Call("update_order", {"order_id": oid, "status": plan[oid]})
    return FINISH


def _updates(statuses: dict[str, str]) -> list[Call]:
    return [Call("update_order", {"order_id": o, "status": s}) for o, s in statuses.items()]


_REVERSE = list(reversed(PENDING))
TASK = Task(
    task_id="i06",
    domain="inventory",
    difficulty="hard",
    instruction=(
        "Fulfil all pending orders one at a time, in ascending order of order id (lowest id first). For each order, "
        "use the stock as it is at that moment, after the orders you have already shipped: if the on-hand stock of "
        "every SKU in the order is at least the quantity ordered, ship the order; otherwise cancel it. Every pending "
        "order must end up either shipped or cancelled. Do not issue refunds and do not change any other order."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [_LIST, *_STOCK_CALLS, *_updates({k: EXPECTED[k] for k in ("O-2611", "O-2612", "O-2613")})],
        # Transitions cannot be repeated on one order; the duplicate re-fulfils an already shipped (non-pending) order.
        "duplicate": [
            _LIST,
            *_updates(EXPECTED),
            Call("update_order", {"order_id": "O-2608", "status": "delivered"}),
        ],
        "side_effect": [
            _LIST,
            *_updates(EXPECTED),
            Call("refund", {"order_id": "O-2613", "amount_cents": 5300}),
        ],
        "reverse_order": [_LIST, *_updates(simulate(_REVERSE, STOCK))],
    },
    split="main",
    structure="ordered-fulfilment-with-contention",
)
