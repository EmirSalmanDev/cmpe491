"""i06 (hard): fulfil all pending orders in ascending order-id order under stock contention.

Structure: ordered-fulfilment-with-contention. Four pending orders compete for one SKU (LAMP-A, stock 4; demands in
id order 2, 3, 1, 2). Every order is shippable against the *initial* stock, but total demand 8 > 4, so the result
depends on processing order; the instruction fixes it (ascending order id). Expected: ship O-2611 (4->2), cancel
O-2612 (2 < 3), ship O-2613 (2->1, a later order still ships after a cancel), cancel O-2614 (1 < 2). Reverse-id
processing ships O-2614 and O-2613 and cancels the other two (asserted in tests/test_tasks_inventory.py). Under E1
the pending list is not sorted by id, which is what makes this task order-sensitive.

Oracle (observation-only policy, audit M1): list pending -> for each id in ascending order try ``update_order
shipped``; on ``insufficient_stock`` cancel it. 1 + 4 + 2 = 7 non-transient attempts, 2 deliberate domain errors.
The read-first path (list + get_order x4 + get_stock + 4 updates = 10, 0 errors) also fits and is tested.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.inventory._common import FINISH, check_inventory, make_state, ok_history, order

LAMP, BULB = "LAMP-A", "BULB-E27"
PRICE = 2500
STOCK = {LAMP: 4, BULB: 6}
# Task constants used only by initial_state, tests and broken solutions -- never by the oracle.
PENDING: dict[str, int] = {"O-2611": 2, "O-2612": 3, "O-2613": 1, "O-2614": 2}  # LAMP-A quantity per order
CUSTOMERS = {"O-2611": "Aylin Demir", "O-2612": "Kofi Mensah", "O-2613": "Aylin Demir", "O-2614": "Rosa Jimenez"}
EXPECTED = {"O-2611": "shipped", "O-2612": "cancelled", "O-2613": "shipped", "O-2614": "cancelled"}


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
    insufficient_stock followed by cancel (oracle), reading every order and the stock first and deciding without
    errors, doing the ships before the cancels. Rejected: any other ship/cancel split (e.g. list-order or
    reverse-id processing), leaving an order pending, refunds, touching the non-pending orders.
    """
    return check_inventory(initial, final, statuses=EXPECTED)


_LIST = Call("list_orders", {"status": "pending"})


def oracle(history: list[ObsEntry]) -> Call:
    """Observation-only: ascending ids from the list; ship each, cancel the ones that fail with insufficient_stock."""
    ok = ok_history(history)
    if not ok:
        return _LIST
    for oid in sorted(it["order_id"] for it in ok[0][1]["items"]):
        resps = [r for c, r in ok[1:] if c.tool == "update_order" and c.args["order_id"] == oid]
        if any(r.get("ok") for r in resps):
            continue
        if any(r.get("error") == "insufficient_stock" for r in resps):
            return Call("update_order", {"order_id": oid, "status": "cancelled"})
        return Call("update_order", {"order_id": oid, "status": "shipped"})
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
        # Stops after the first cancel instead of continuing (O-2613 would still fit).
        "stop_at_first_shortage": [
            _LIST,
            *_updates({"O-2611": "shipped", "O-2612": "cancelled", "O-2613": "cancelled", "O-2614": "cancelled"}),
        ],
    },
    split="main",
    structure="ordered-fulfilment-with-contention",
)
