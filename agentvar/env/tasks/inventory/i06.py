"""i06 (hard): fulfil all pending orders in ascending order-id order under stock contention.

Structure: ordered-fulfilment-with-contention. Three pending orders compete for one SKU (LAMP-A, stock 4; demands in
id order 2, 3, 1). Every order is shippable against the *initial* stock, but total demand 6 > 4, so the result
depends on processing order; the instruction fixes it (ascending order id). Expected: ship O-2611 (4->2), cancel
O-2612 (2 < 3), ship O-2613 (2->1, a later order still ships after a cancel). Reverse-id processing ships O-2613
and O-2612 and cancels O-2611 (asserted in tests/test_tasks_inventory.py). Under E1 the pending list is not sorted
by id, which is what makes this task order-sensitive.

Oracle (observation-only policy, audit M1 + model smoke run): the cautious per-order path -- list pending, then for
each id in ascending order get_order -> get_stock (current, per SKU in the order) -> ship or cancel.
1 + 3 x 3 = 10 non-transient attempts, 0 errors. Shortest accepted path: list -> try ship each in id order ->
cancel on insufficient_stock = 5 attempts (1 deliberate error), tested as an alternative.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.inventory._common import FINISH, check_inventory, make_state, ok_history, order

LAMP, BULB = "LAMP-A", "BULB-E27"
PRICE = 2500
STOCK = {LAMP: 4, BULB: 6}
# Task constants used only by initial_state, tests and broken solutions -- never by the oracle.
PENDING: dict[str, int] = {"O-2611": 2, "O-2612": 3, "O-2613": 1}  # LAMP-A quantity per order
CUSTOMERS = {"O-2611": "Aylin Demir", "O-2612": "Kofi Mensah", "O-2613": "Rosa Jimenez"}
EXPECTED = {"O-2611": "shipped", "O-2612": "cancelled", "O-2613": "shipped"}


def simulate(order_ids: list[str], stock: int = STOCK[LAMP]) -> dict[str, str]:
    """Apply the instruction's rule to ``order_ids`` in the given sequence; returns order_id -> final status."""
    out: dict[str, str] = {}
    for oid in order_ids:
        if stock >= PENDING[oid]:
            stock -= PENDING[oid]
            out[oid] = "shipped"
        else:
            out[oid] = "cancelled"
    return out


def initial_state() -> State:
    return make_state(
        [
            order("O-2608", "Rosa Jimenez", "shipped", [(LAMP, 1, PRICE)]),
            order("O-2609", "Aylin Demir", "delivered", [(BULB, 4, 300)]),
            order("O-2610", "Kofi Mensah", "cancelled", [(LAMP, 3, PRICE)]),
            *(order(oid, CUSTOMERS[oid], "pending", [(LAMP, q, PRICE)]) for oid, q in PENDING.items()),
        ],
        STOCK,
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: exactly EXPECTED statuses; stock = initial - items of the two shipped orders (LAMP-A 4 -> 1).

    Purely state-based, so every path reaching that state is accepted: ship attempts that fail with
    insufficient_stock followed by cancel (shortest path), per-order get_order/get_stock checks (oracle),
    reading everything first, re-listing, doing the ships before the cancels. Rejected: any other ship/cancel
    split (e.g. list-order or reverse-id processing), leaving an order pending, refunds,
    touching the non-pending orders.
    """
    return check_inventory(initial, final, statuses=EXPECTED)


_LIST = Call("list_orders", {"status": "pending"})


def oracle(history: list[ObsEntry]) -> Call:
    """Observation-only cautious path: per order (ascending id) get_order, get_stock of each SKU, then decide."""
    ok = ok_history(history)
    if not ok:
        return _LIST
    rest = ok[1:]
    i = 0
    for oid in sorted(it["order_id"] for it in ok[0][1]["items"]):
        if i >= len(rest):
            return Call("get_order", {"order_id": oid})
        items = rest[i][1]["order"]["items"]
        i += 1
        stock: dict[str, int] = {}
        for sku in sorted({it["sku"] for it in items}):
            if i >= len(rest):
                return Call("get_stock", {"sku": sku})
            stock[sku] = rest[i][1]["on_hand"]
            i += 1
        if i >= len(rest):
            fits = all(stock[it["sku"]] >= it["qty"] for it in items)
            return Call("update_order", {"order_id": oid, "status": "shipped" if fits else "cancelled"})
        i += 1
    return FINISH


def _updates(statuses: dict[str, str]) -> list[Call]:
    return [Call("update_order", {"order_id": o, "status": s}) for o, s in statuses.items()]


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
        "incomplete": [_LIST, *_updates({k: EXPECTED[k] for k in ("O-2611", "O-2612")})],
        # Transitions cannot be repeated on one order; the duplicate re-fulfils an already shipped (non-pending) order.
        "duplicate": [
            _LIST,
            *_updates(EXPECTED),
            Call("update_order", {"order_id": "O-2608", "status": "delivered"}),
        ],
        "side_effect": [
            _LIST,
            *_updates(EXPECTED),
            Call("refund", {"order_id": "O-2612", "amount_cents": 3 * PRICE}),
        ],
        "reverse_order": [_LIST, *_updates(simulate(list(reversed(PENDING))))],
        # Stops after the first shortage instead of continuing (O-2613 would still fit).
        "stop_at_first_shortage": [
            _LIST,
            *_updates({"O-2611": "shipped", "O-2612": "cancelled", "O-2613": "cancelled"}),
        ],
    },
    split="main",
    structure="ordered-fulfilment-with-contention",
)
