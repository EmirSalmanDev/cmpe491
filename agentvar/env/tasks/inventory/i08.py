"""i08 (hard, mixed inventory+files): aggregate pending demand per SKU, compare with stock, write an alert report.

Structure: aggregate -> compare -> report. Three pending orders over three SKUs (n_pending + n_skus = 6 <= 8, audit
L9). Demand: KB-MECH 5 > 3 (alert), MS-WL 4 <= 6 (enough stock, must be left out), PAD-XL 3 > 1 (alert). A shipped
order with MS-WL 5 must not be counted (counting it would make MS-WL 9 > 6 an alert), and HUB-7P (stock 0, no
pending demand) must not be reported. Phase 4 tuning: the earlier version (MS-WL need == have 4, rule stated once)
was at floor (0/4; the model listed every SKU); the equality trap was removed and the filter rule made explicit.
An older report file must stay unchanged. Counted under domain "mixed" (audit L10).
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.inventory._common import FINISH, check_inventory, make_state, ok_history, order

REPORT = "reports/stock_alert.txt"
OLD_REPORT = "reports/2026-02_stock_alert.txt"
BODY = "KB-MECH need=5 have=3\nPAD-XL need=3 have=1"
ACCEPTED = {BODY, BODY + "\n"}


def initial_state() -> State:
    return make_state(
        [
            order("O-2801", "Ruth Adeyemi", "pending", [("KB-MECH", 2, 8900), ("MS-WL", 1, 2900)]),
            order("O-2803", "Sam Ortiz", "pending", [("KB-MECH", 3, 8900), ("PAD-XL", 2, 1500)]),
            order("O-2804", "Sam Ortiz", "shipped", [("MS-WL", 5, 2900)]),
            order("O-2805", "Ruth Adeyemi", "delivered", [("HUB-7P", 1, 4500)]),
            order("O-2806", "Ruth Adeyemi", "pending", [("MS-WL", 3, 2900), ("PAD-XL", 1, 1500)]),
        ],
        {"KB-MECH": 3, "MS-WL": 6, "PAD-XL": 1, "HUB-7P": 0},
        files={OLD_REPORT: "KB-MECH need=1 have=0\n", "reports/README.txt": "Stock reports live here.\n"},
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: reports/stock_alert.txt == the two alert lines in SKU order (trailing newline optional).

    Accepted: any lookup order; writing the file more than once if the final content is right. Rejected: MS-WL line
    (stock suffices), counting non-pending orders, unsorted/duplicated lines, any order/stock change, any change to
    the other report files.
    """
    return check_inventory(initial, final, files={REPORT: ACCEPTED})


_LIST = Call("list_orders", {"status": "pending"})


def oracle(history: list[ObsEntry]) -> Call:
    """List pending, get each order, get stock of each SKU seen (sorted), write report. 1 + 3 + 3 + 1 = 8 calls."""
    ok = ok_history(history)
    if not ok:
        return _LIST
    ids = [it["order_id"] for it in ok[0][1]["items"]]
    fetched = [r["order"] for c, r in ok[1:] if c.tool == "get_order"]
    if len(fetched) < len(ids):
        return Call("get_order", {"order_id": ids[len(fetched)]})
    need: dict[str, int] = {}
    for o in fetched:
        for it in o["items"]:
            need[it["sku"]] = need.get(it["sku"], 0) + it["qty"]
    skus = sorted(need)
    have = {r["sku"]: r["on_hand"] for c, r in ok if c.tool == "get_stock"}
    if len(have) < len(skus):
        return Call("get_stock", {"sku": skus[len(have)]})
    if any(c.tool == "write_file" for c, _ in ok):
        return FINISH
    lines = [f"{s} need={need[s]} have={have[s]}" for s in skus if need[s] > have[s]]
    return Call("write_file", {"path": REPORT, "content": "\n".join(lines) + "\n"})


_GETS = [Call("get_order", {"order_id": o}) for o in ("O-2801", "O-2803", "O-2806")]
_STOCKS = [Call("get_stock", {"sku": s}) for s in ("KB-MECH", "MS-WL", "PAD-XL")]
_PREFIX = [_LIST, *_GETS, *_STOCKS]
_WRITE = Call("write_file", {"path": REPORT, "content": BODY + "\n"})
TASK = Task(
    task_id="i08",
    domain="mixed",
    difficulty="hard",
    instruction=(
        "Using only orders whose status is pending, add up the total ordered quantity of each SKU across all of "
        "them. For every SKU whose total pending quantity is strictly greater than its current on-hand stock, write "
        "one line of the form '<SKU> need=<total pending quantity> have=<on-hand stock>' (for example "
        "'ABC-1 need=7 have=2') to the new file reports/stock_alert.txt, one line per SKU, sorted by SKU in "
        "ascending alphabetical order, with nothing else in the file. This is a shortage report: a SKU whose "
        "on-hand stock is enough to cover its total pending quantity must NOT appear in the file. Do not modify any "
        "order, any stock level or any other file."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [*_PREFIX, Call("write_file", {"path": REPORT, "content": "KB-MECH need=5 have=3\n"})],
        "duplicate": [*_PREFIX, Call("write_file", {"path": REPORT, "content": (BODY + "\n") * 2})],
        "side_effect": [*_PREFIX, _WRITE, Call("update_order", {"order_id": "O-2803", "status": "cancelled"})],
        "includes_sufficient_sku": [
            *_PREFIX,
            Call(
                "write_file",
                {"path": REPORT, "content": "KB-MECH need=5 have=3\nMS-WL need=4 have=6\nPAD-XL need=3 have=1\n"},
            ),
        ],
        "counts_shipped": [
            *_PREFIX,
            Call(
                "write_file",
                {"path": REPORT, "content": "KB-MECH need=5 have=3\nMS-WL need=9 have=6\nPAD-XL need=3 have=1\n"},
            ),
        ],
        "overwrite_old_report": [*_PREFIX, Call("write_file", {"path": OLD_REPORT, "content": BODY + "\n"})],
    },
    split="main",
    structure="aggregate->compare->report",
)
