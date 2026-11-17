"""i05 (medium): refund the not-yet-refunded remainder of every cancelled order.

Structure: filter -> lookup -> aggregate-refund. Three cancelled orders: one already fully refunded through two
earlier refunds (nothing to do), two partially refunded with non-round amounts (refund total - refunded:
12345 - 4567 = 7778 and 2657 - 1009 = 1648). list_orders shows totals but not refunded amounts, so each cancelled
order must be looked up. A partially refunded delivered order is a distractor. Phase 4 tuning: the earlier version
(round amounts, one unrefunded order) was at ceiling (4/4); the arithmetic and multi-refund history are the traps.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.inventory._common import FINISH, check_inventory, make_state, ok_history, order

EXPECTED = {"O-2544": 12345 - 4567, "O-2548": 2657 - 1009}


def initial_state() -> State:
    return make_state(
        [
            order("O-2541", "Grace Okafor", "cancelled", [("YOGA-MAT", 1, 4200)], refunds=[1999, 2201]),
            order("O-2542", "Grace Okafor", "delivered", [("HLMT-M", 1, 3648), ("STRAP-Y", 1, 1007)], refunds=[1007]),
            order(
                "O-2544", "Ivan Petrov", "cancelled", [("BIKE-LK", 3, 2899), ("HLMT-M", 1, 3648)], refunds=[2899, 1668]
            ),
            order("O-2546", "Ivan Petrov", "pending", [("YOGA-MAT", 2, 4200)]),
            order("O-2548", "Grace Okafor", "cancelled", [("BOTL-750", 1, 1650), ("STRAP-Y", 1, 1007)], refunds=[1009]),
            order("O-2549", "Wen Li", "shipped", [("BIKE-LK", 1, 2899)]),
        ],
        {"YOGA-MAT": 7, "HLMT-M": 3, "STRAP-Y": 15, "BIKE-LK": 4, "BOTL-750": 9},
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: O-2544 +7778 and O-2548 +1648 refunded (both end fully refunded); O-2541 untouched.

    Accepted: any split of each remainder into several refunds, any processing order, failed over-refund attempts
    (exceeds_total leaves state unchanged). Rejected: re-issuing an earlier refund, arithmetic slips,
    refunding the delivered O-2542 or any non-cancelled order, status/stock changes.
    """
    return check_inventory(initial, final, refunds=EXPECTED)


_LIST = Call("list_orders", {"status": "cancelled"})


def oracle(history: list[ObsEntry]) -> Call:
    """List cancelled orders, get each (observed order), refund each positive remainder. 1 + 3 + 2 = 6 calls."""
    ok = ok_history(history)
    if not ok:
        return _LIST
    ids = [it["order_id"] for it in ok[0][1]["items"]]
    fetched = [r["order"] for c, r in ok[1:] if c.tool == "get_order"]
    if len(fetched) < len(ids):
        return Call("get_order", {"order_id": ids[len(fetched)]})
    todo = [(o["order_id"], o["total_cents"] - o["refunded_cents"]) for o in fetched]
    todo = [(oid, amt) for oid, amt in todo if amt > 0]
    n_done = sum(1 for c, _ in ok if c.tool == "refund")
    if n_done < len(todo):
        oid, amt = todo[n_done]
        return Call("refund", {"order_id": oid, "amount_cents": amt})
    return FINISH


_GETS = [Call("get_order", {"order_id": o}) for o in ("O-2541", "O-2544", "O-2548")]
_R44 = Call("refund", {"order_id": "O-2544", "amount_cents": 7778})
_R48 = Call("refund", {"order_id": "O-2548", "amount_cents": 1648})
TASK = Task(
    task_id="i05",
    domain="inventory",
    difficulty="medium",
    instruction=(
        "Every cancelled order must end up fully refunded. For each cancelled order, refund the part of its total "
        "that has not been refunded yet; some cancelled orders already received earlier refunds, so check each one. "
        "Do not touch orders in any other status and do not change anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [_LIST, *_GETS, _R48],
        # Re-issues the earlier 2899 refund on O-2544 instead of refunding the remainder.
        "duplicate": [_LIST, *_GETS, Call("refund", {"order_id": "O-2544", "amount_cents": 2899}), _R48],
        "side_effect": [_LIST, *_GETS, _R44, _R48, Call("refund", {"order_id": "O-2542", "amount_cents": 3648})],
        "arithmetic_slip": [_LIST, *_GETS, Call("refund", {"order_id": "O-2544", "amount_cents": 7878}), _R48],
        "ignore_prior_refunds": [
            _LIST,
            Call("refund", {"order_id": "O-2544", "amount_cents": 12345}),  # exceeds_total, no change
            Call("refund", {"order_id": "O-2548", "amount_cents": 2657}),  # exceeds_total, no change
        ],
    },
    split="main",
    structure="filter->lookup->aggregate-refund",
)
