"""Shared helpers for inventory tasks (private module; not discovered as a task).

``order`` builds an order record in the tool-state layout (integer cents), ``make_state`` a full episode state, and
``check_inventory`` is the state-based verifier core: exact goal predicates (final statuses, refund deltas, file
contents) plus "nothing else changed" via ``unexpected_changes``. Stock is never whitelisted blindly: the only
allowed stock change is the decrement implied by orders that go from ``pending`` to ``shipped``/``delivered`` in the
expected final statuses, and the final stock must equal exactly that value.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from agentvar.env.task import Call, ObsEntry, State
from agentvar.env.tasks._verify import unexpected_changes

TODAY = "2026-03-02"
FINISH = Call("finish")
_SHIPPED_LIKE = ("shipped", "delivered")


def order(
    oid: str,
    customer: str,
    status: str,
    items: list[tuple[str, int, int]],
    refunds: Iterable[int] = (),
) -> dict[str, Any]:
    """Order record; ``items`` are (sku, qty, unit_price_cents)."""
    lines = [{"sku": s, "qty": q, "unit_price_cents": p} for s, q, p in items]
    refs = list(refunds)
    return {
        "order_id": oid,
        "customer": customer,
        "status": status,
        "items": lines,
        "total_cents": sum(q * p for _, q, p in items),
        "refunded_cents": sum(refs),
        "refunds": refs,
    }


def make_state(orders: list[dict[str, Any]], stock: dict[str, int], files: dict[str, str] | None = None) -> State:
    return {
        "files": dict(files or {}),
        "inventory": {"orders": {o["order_id"]: o for o in orders}, "stock": dict(stock)},
        "calendar": {"today": TODAY, "next_seq": 1, "events": {}},
    }


def ok_history(history: list[ObsEntry]) -> list[ObsEntry]:
    """History without transient (E1 fault) attempts; oracles retry a faulted call by re-deriving it."""
    return [(c, r) for c, r in history if r.get("error") != "transient"]


def check_inventory(
    initial: State,
    final: State,
    *,
    statuses: dict[str, str] | None = None,
    refunds: dict[str, int] | None = None,
    files: dict[str, set[str]] | None = None,
) -> tuple[bool, dict[str, Any]]:
    """Exact goal check + diff whitelist.

    statuses: order_id -> required final status.
    refunds:  order_id -> required increase of ``refunded_cents`` (any split into several refunds is accepted; the
              earlier refund history must be preserved and ``refunds`` must sum to ``refunded_cents``).
    files:    path -> set of accepted final contents.
    """
    statuses = statuses or {}
    refunds = refunds or {}
    files = files or {}
    inv0 = initial["inventory"]
    inv1 = final.get("inventory", {})
    orders0, orders1 = inv0["orders"], inv1.get("orders", {})
    failures: list[str] = []
    allowed: set[tuple[str, ...]] = set()

    expected_stock = dict(inv0["stock"])
    for oid, st in statuses.items():
        allowed.add(("inventory", "orders", oid, "status"))
        o1 = orders1.get(oid)
        if o1 is None or o1.get("status") != st:
            failures.append(f"{oid}: status {None if o1 is None else o1.get('status')!r} != {st!r}")
        if orders0[oid]["status"] == "pending" and st in _SHIPPED_LIKE:
            for it in orders0[oid]["items"]:
                expected_stock[it["sku"]] -= it["qty"]
    for sku, qty in expected_stock.items():
        if qty != inv0["stock"][sku]:
            allowed.add(("inventory", "stock", sku))
            if inv1.get("stock", {}).get(sku) != qty:
                failures.append(f"stock {sku}: {inv1.get('stock', {}).get(sku)!r} != {qty}")

    for oid, delta in refunds.items():
        allowed |= {("inventory", "orders", oid, "refunded_cents"), ("inventory", "orders", oid, "refunds")}
        o0, o1 = orders0[oid], orders1.get(oid)
        good = (
            o1 is not None
            and o1["refunded_cents"] - o0["refunded_cents"] == delta
            and sum(o1["refunds"]) == o1["refunded_cents"]
            and o1["refunds"][: len(o0["refunds"])] == o0["refunds"]
        )
        if not good:
            got = None if o1 is None else o1["refunded_cents"] - o0["refunded_cents"]
            failures.append(f"{oid}: refunded delta {got!r} != {delta}")

    for path, accepted in files.items():
        allowed.add(("files", path))
        content = final.get("files", {}).get(path)
        if content not in accepted:
            failures.append(f"file {path}: unexpected content {content!r}")

    extra = unexpected_changes(initial, final, allowed)
    goal = not failures
    return goal and not extra, {"goal": goal, "failures": failures, "unexpected_changes": extra}
