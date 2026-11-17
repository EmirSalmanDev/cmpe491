"""f08 (mixed files+inventory; counted under files): process a file of cancellation requests.

Structure: read -> lookup -> branch -> mutate -> report. Three-way branch on order status (audit M8):
pending -> cancel (no refund); delivered -> refund the remaining refundable amount (total - already refunded; one
order already has a partial refund); any other status (here: shipped) -> leave unchanged, log 'skipped'.
O-2113 (pending) and O-2110 (cancelled, still refundable) are NOT in the file and must stay untouched. The file is
not a permuted list, so the oracle is a fixed list. Oracle: read + 3 get_order + cancel + refund + write log = 7.

Phase 4 tuning (was at floor, 0/4): every calibration episode wrote the log without performing the cancel and the
refund. The request file now has 3 ids (one per branch) instead of 4 (the already-cancelled request was removed),
and the instruction is split into explicit steps, stating that the order changes must be made with the order tools
before the log is written and that the log only reports them. The verifier is unchanged.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, State, Task
from agentvar.env.tasks._verify import unexpected_changes
from agentvar.env.tasks.files._common import TODAY, text_variants

REQUESTS = "ops/cancel_requests.txt"
LOG = "ops/cancel_log.txt"
FILE_ORDER = ("O-2107", "O-2101", "O-2104")
CANCEL, REFUND_ID, REFUND = "O-2101", "O-2104", 18900  # 22800 total - 3900 already refunded
LOG_TEXT = "O-2107 skipped\nO-2101 cancelled\nO-2104 refunded\n"


def _order(oid: str, customer: str, status: str, items: list[tuple[str, int, int]], refunds: list[int]) -> dict:
    lines = [{"sku": s, "qty": q, "unit_price_cents": p} for s, q, p in items]
    return {
        "order_id": oid,
        "customer": customer,
        "status": status,
        "items": lines,
        "total_cents": sum(q * p for _, q, p in items),
        "refunded_cents": sum(refunds),
        "refunds": list(refunds),
    }


def initial_state() -> State:
    orders = [
        _order("O-2101", "Hugo Brandt", "pending", [("LMP-DESK", 2, 2450)], []),
        _order("O-2104", "Iris Kahn", "delivered", [("CHR-ERG", 1, 18900), ("MAT-FLR", 1, 3900)], [3900]),
        _order("O-2107", "Hugo Brandt", "shipped", [("MON-27", 1, 24900)], []),
        _order("O-2110", "Jonas Weber", "cancelled", [("KBD-MECH", 1, 6400)], []),
        _order("O-2113", "Iris Kahn", "pending", [("LMP-DESK", 1, 2450)], []),
    ]
    return {
        "files": {
            REQUESTS: "".join(o + "\n" for o in FILE_ORDER),
            "ops/README.txt": "Requests are processed once per day by the assistant.\n",
        },
        "inventory": {
            "orders": {o["order_id"]: o for o in orders},
            "stock": {"LMP-DESK": 6, "CHR-ERG": 2, "MAT-FLR": 9, "MON-27": 1, "KBD-MECH": 3},
        },
        "calendar": {"today": TODAY, "next_seq": 1, "events": {}},
    }


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: O-2101 cancelled (no refund); O-2104 fully refunded (+18900, prior refunds kept); log in file order.

    Accepted: the remainder refunded in one or several positive refunds summing to 18900; statuses looked up via
    get_order or list_orders (list_orders + reads is a valid shorter path); any order of the mutations; log with or
    without the final newline. Rejected: refund of total_cents (impossible: exceeds_total, so remainder must be
    used), refunding the unlisted cancelled O-2110, touching shipped O-2107 or unlisted O-2113, stock changes,
    wrong log, a correct-looking log without the order changes.
    """
    orders0 = initial["inventory"]["orders"]
    orders = final.get("inventory", {}).get("orders", {})
    c = orders.get(CANCEL, {})
    r = orders.get(REFUND_ID, {})
    r0 = orders0[REFUND_ID]
    cancel_ok = c.get("status") == "cancelled" and c.get("refunds") == [] and c.get("refunded_cents") == 0
    refund_ok = (
        r.get("status") == "delivered"
        and r.get("refunded_cents") == r0["total_cents"]
        and r.get("refunded_cents", 0) - r0["refunded_cents"] == REFUND
        and r.get("refunds", [])[: len(r0["refunds"])] == r0["refunds"]
        and sum(r.get("refunds", [])) == r.get("refunded_cents")
    )
    log_ok = final.get("files", {}).get(LOG) in text_variants(LOG_TEXT)
    allowed = {
        ("inventory", "orders", CANCEL, "status"),
        ("inventory", "orders", REFUND_ID, "refunded_cents"),
        ("inventory", "orders", REFUND_ID, "refunds"),
        ("files", LOG),
    }
    extra = unexpected_changes(initial, final, allowed)
    goal = cancel_ok and refund_ok and log_ok
    details = {"goal": goal, "cancel": cancel_ok, "refund": refund_ok, "log": log_ok, "unexpected_changes": extra}
    return goal and not extra, details


_GETS = [Call("get_order", {"order_id": o}) for o in FILE_ORDER]
_READ = Call("read_file", {"path": REQUESTS})
_CANCEL = Call("update_order", {"order_id": CANCEL, "status": "cancelled"})
_REFUND = Call("refund", {"order_id": REFUND_ID, "amount_cents": REFUND})
_LOG = Call("write_file", {"path": LOG, "content": LOG_TEXT})
TASK = Task(
    task_id="f08",
    domain="mixed",
    difficulty="hard",
    instruction=(
        "The file ops/cancel_requests.txt lists order ids, one per line, for which customers asked to cancel. "
        "Step 1: for every listed order, look up its current status and actually make the change with the order "
        "tools: if it is pending, cancel it (no refund); if it is delivered, refund the full amount that has not "
        "been refunded yet (total minus already refunded cents); for any other status, leave the order unchanged. "
        "Step 2: only after all those changes have been made, create ops/cancel_log.txt with one line per listed "
        "order, in the same order as in the request file, of the form '<order_id> <action>' where <action> is "
        "cancelled, refunded or skipped (skipped for orders left unchanged). Writing the log does not change any "
        "order; it only reports what you did in step 1. Do not change anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=[_READ, *_GETS, _CANCEL, _REFUND, _LOG],
    broken_solutions={
        "incomplete": [_READ, *_GETS, _CANCEL, _REFUND],
        "duplicate": [
            _READ,
            *_GETS,
            _CANCEL,
            _REFUND,
            _LOG,
            Call("write_file", {"path": LOG, "content": LOG_TEXT + LOG_TEXT}),
        ],
        "side_effect": [
            _READ,
            *_GETS,
            _CANCEL,
            _REFUND,
            Call("refund", {"order_id": "O-2110", "amount_cents": 6400}),
            _LOG,
        ],
        "log_without_mutations": [_READ, *_GETS, _LOG],  # the failure mode seen in Phase 4 calibration
        "partial_refund_only": [
            _READ,
            *_GETS,
            _CANCEL,
            Call("refund", {"order_id": REFUND_ID, "amount_cents": 3900}),
            _LOG,
        ],
        "sorted_log": [
            _READ,
            *_GETS,
            _CANCEL,
            _REFUND,
            Call(
                "write_file",
                {"path": LOG, "content": "O-2101 cancelled\nO-2104 refunded\nO-2107 skipped\n"},
            ),
        ],
        "cancel_unlisted": [
            _READ,
            *_GETS,
            _CANCEL,
            _REFUND,
            Call("update_order", {"order_id": "O-2113", "status": "cancelled"}),
            _LOG,
        ],
    },
    split="main",
    structure="read -> lookup -> branch -> mutate -> report",
)
