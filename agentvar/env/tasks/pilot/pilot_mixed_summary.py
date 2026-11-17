"""pilot_mixed_summary (mixed inventory+files): per-customer refunded totals written to a report.

Structure: aggregate -> report (read-only on inventory; pilot split). list_orders does not show refunded amounts, so
every order must be opened. One customer has two orders with refunds, one has two refunds on one order, one has
only unrefunded orders (line with 0 is required). The oracle is a policy that opens the orders in the observed
(possibly permuted) list order: 1 list + 5 get_order + 1 write = 7 calls.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks._verify import unexpected_changes
from agentvar.env.tasks.files._common import TODAY, ok_history, text_variants

OUT = "finance/summary.txt"
SUMMARY = "Lena Adams: 2200\nMarco Bell: 650\nPriya Nair: 0\n"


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
        _order("O-3301", "Priya Nair", "pending", [("BAG-TOTE", 2, 1500)], []),
        _order("O-3302", "Lena Adams", "delivered", [("LAMP-ARC", 1, 8000)], [1500]),
        _order("O-3303", "Marco Bell", "cancelled", [("PEN-SET", 4, 500)], [400, 250]),
        _order("O-3304", "Lena Adams", "delivered", [("MUG-CER", 5, 1000)], [700]),
        _order("O-3305", "Priya Nair", "shipped", [("BAG-TOTE", 1, 1500)], []),
    ]
    return {
        "files": {"finance/budget_2026.txt": "Q1: 120000\nQ2: 135000\n"},
        "inventory": {
            "orders": {o["order_id"]: o for o in orders},
            "stock": {"BAG-TOTE": 7, "LAMP-ARC": 2, "PEN-SET": 30, "MUG-CER": 12},
        },
        "calendar": {"today": TODAY, "next_seq": 1, "events": {}},
    }


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: finance/summary.txt lists every customer (sorted by name) with the sum of refunded cents.

    Accepted: with or without the final newline; any lookup order. Rejected: missing zero line, unsorted lines,
    totals instead of refunds, any inventory change (task is read-only), any other file touched.
    """
    content = final.get("files", {}).get(OUT)
    goal = content in text_variants(SUMMARY)
    extra = unexpected_changes(initial, final, {("files", OUT)})
    return goal and not extra, {"goal": goal, "unexpected_changes": extra}


def _summary(orders: list[dict[str, Any]]) -> str:
    totals: dict[str, int] = {}
    for o in orders:
        totals[o["customer"]] = totals.get(o["customer"], 0) + o["refunded_cents"]
    return "".join(f"{name}: {totals[name]}\n" for name in sorted(totals))


def oracle(history: list[ObsEntry]) -> Call:
    ok = ok_history(history)
    if not ok:
        return Call("list_orders", {})
    ids = [it["order_id"] for it in ok[0][1]["items"]]
    fetched = [r["order"] for c, r in ok[1:] if c.tool == "get_order"]
    if len(fetched) < len(ids):
        return Call("get_order", {"order_id": ids[len(fetched)]})
    if any(c.tool == "write_file" for c, _ in ok):
        return Call("finish")
    return Call("write_file", {"path": OUT, "content": _summary(fetched)})


_LOOKUP = [Call("list_orders", {})] + [Call("get_order", {"order_id": f"O-330{i}"}) for i in range(1, 6)]
TASK = Task(
    task_id="pilot_mixed_summary",
    domain="mixed",
    difficulty="hard",
    instruction=(
        "Create the file finance/summary.txt that reports, for every customer who has at least one order (in any "
        "status), the total amount already refunded to that customer across all of their orders, in cents. Write "
        "one line per customer in the form '<customer name>: <cents>', sorted by the full customer name exactly "
        "as shown (first name first, ascending), and include customers whose total is 0. Do not change any order "
        "or any other file."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [*_LOOKUP, Call("write_file", {"path": OUT, "content": "Lena Adams: 2200\nMarco Bell: 650\n"})],
        "duplicate": [
            *_LOOKUP,
            Call("write_file", {"path": OUT, "content": SUMMARY}),
            Call("write_file", {"path": OUT, "content": SUMMARY + SUMMARY}),
        ],
        "side_effect": [
            *_LOOKUP,
            Call("write_file", {"path": OUT, "content": SUMMARY}),
            Call("refund", {"order_id": "O-3304", "amount_cents": 100}),
        ],
        "totals_not_refunds": [
            *_LOOKUP,
            Call("write_file", {"path": OUT, "content": "Lena Adams: 13000\nMarco Bell: 2000\nPriya Nair: 4500\n"}),
        ],
        "first_refund_only": [
            *_LOOKUP,
            Call("write_file", {"path": OUT, "content": "Lena Adams: 2200\nMarco Bell: 400\nPriya Nair: 0\n"}),
        ],
    },
    split="pilot",
    structure="aggregate -> report (read-only)",
)
