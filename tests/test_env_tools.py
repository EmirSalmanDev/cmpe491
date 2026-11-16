"""Unit tests for the pure tools: happy path, error path and purity for each of the 14 tools."""

from __future__ import annotations

import copy
import json

import pytest

from agentvar.env.task import Call
from agentvar.env.tools import TOOL_NAMES, TOOL_SPECS, call_tool, validate_call

EXPECTED = (
    "list_dir", "read_file", "write_file", "move_file", "delete_file",
    "list_orders", "get_order", "get_stock", "update_order", "refund",
    "list_events", "create_event", "find_free_slot", "delete_event",
)  # fmt: skip


def base_state() -> dict:
    return {
        "files": {"a/x.txt": "hello", "a/b/y.txt": "yy", "root.md": "r"},
        "inventory": {
            "orders": {
                "O-1": {"order_id": "O-1", "customer": "Ann", "status": "pending",
                        "items": [{"sku": "S1", "qty": 2, "unit_price_cents": 500}],
                        "total_cents": 1000, "refunded_cents": 0, "refunds": []},
                "O-2": {"order_id": "O-2", "customer": "Bob", "status": "delivered",
                        "items": [{"sku": "S2", "qty": 1, "unit_price_cents": 750}],
                        "total_cents": 750, "refunded_cents": 0, "refunds": []},
                "O-3": {"order_id": "O-3", "customer": "Ann", "status": "pending",
                        "items": [{"sku": "S2", "qty": 5, "unit_price_cents": 750}],
                        "total_cents": 3750, "refunded_cents": 0, "refunds": []},
            },
            "stock": {"S1": 3, "S2": 1},
        },
        "calendar": {
            "today": "2026-03-02",
            "next_seq": 3,
            "events": {
                "evt-001": {"event_id": "evt-001", "title": "Standup", "date": "2026-03-02",
                            "start": "09:00", "end": "09:30"},
                "evt-002": {"event_id": "evt-002", "title": "Review", "date": "2026-03-02",
                            "start": "10:00", "end": "12:00"},
            },
        },
    }  # fmt: skip


def run(call: Call, state: dict | None = None):
    s = base_state() if state is None else state
    before = copy.deepcopy(s)
    new, resp = call_tool(s, call)
    assert s == before, "input state mutated"
    json.dumps(resp, sort_keys=True)
    json.dumps(new, sort_keys=True)
    return new, resp


def test_tool_order_and_specs():
    assert TOOL_NAMES == EXPECTED
    for spec in TOOL_SPECS:
        assert spec.parameters["type"] == "object"
        assert set(spec.parameters["required"]) <= set(spec.parameters["properties"])
        assert spec.returns_list == (spec.identity_key is not None)
        assert "\n" not in spec.description


# (call, expected response subset or check, expected state change?)
HAPPY = [
    (Call("list_dir", {"path": ""}), lambda r: [i["path"] for i in r["items"]] == ["a", "root.md"], False),
    (Call("list_dir", {"path": "a"}), lambda r: [(i["name"], i["type"]) for i in r["items"]]
     == [("b", "dir"), ("x.txt", "file")], False),
    (Call("read_file", {"path": "a/x.txt"}), lambda r: r["content"] == "hello", False),
    (Call("write_file", {"path": "a/new.txt", "content": "n"}), lambda r: r["created"] is True, True),
    (Call("move_file", {"src": "a/x.txt", "dst": "c/x.txt"}), lambda r: r["ok"], True),
    (Call("delete_file", {"path": "root.md"}), lambda r: r["ok"], True),
    (Call("list_orders", {}), lambda r: [i["order_id"] for i in r["items"]] == ["O-1", "O-2", "O-3"], False),
    (Call("list_orders", {"customer": "Ann", "status": "pending"}),
     lambda r: [i["order_id"] for i in r["items"]] == ["O-1", "O-3"], False),
    (Call("get_order", {"order_id": "O-1"}), lambda r: r["order"]["total_cents"] == 1000, False),
    (Call("get_stock", {"sku": "S1"}), lambda r: r == {"sku": "S1", "on_hand": 3}, False),
    (Call("update_order", {"order_id": "O-1", "status": "shipped"}), lambda r: r["status"] == "shipped", True),
    (Call("refund", {"order_id": "O-2", "amount_cents": 250}), lambda r: r["refunded_cents"] == 250, True),
    (Call("list_events", {"date": "2026-03-02"}), lambda r: [i["event_id"] for i in r["items"]]
     == ["evt-001", "evt-002"], False),
    (Call("create_event", {"title": "Sync", "date": "2026-03-02", "start": "12:00", "end": "13:00"}),
     lambda r: r["event"]["event_id"] == "evt-003", True),
    (Call("find_free_slot", {"date": "2026-03-02", "duration_minutes": 30}),
     lambda r: r == {"date": "2026-03-02", "start": "09:30", "end": "10:00"}, False),
    (Call("delete_event", {"event_id": "evt-001"}), lambda r: r["ok"], True),
]  # fmt: skip


@pytest.mark.parametrize("call,check,changes", HAPPY, ids=[c.tool + str(i) for i, (c, _, _) in enumerate(HAPPY)])
def test_happy(call, check, changes):
    assert validate_call(call) is None
    s = base_state()
    new, resp = run(call, s)
    assert "error" not in resp, resp
    assert check(resp), resp
    assert (new != s) == changes


ERRORS = [
    (Call("list_dir", {"path": "nope"}), "not_found"),
    (Call("list_dir", {"path": "root.md"}), "not_a_directory"),
    (Call("read_file", {"path": "a/../x"}), "invalid_value"),
    (Call("read_file", {"path": "a/missing"}), "not_found"),
    (Call("write_file", {"path": "a", "content": "x"}), "conflict"),
    (Call("write_file", {"path": "root.md/z", "content": "x"}), "conflict"),
    (Call("move_file", {"src": "a/x.txt", "dst": "root.md"}), "conflict"),
    (Call("move_file", {"src": "zz", "dst": "yy"}), "not_found"),
    (Call("delete_file", {"path": "a/zz"}), "not_found"),
    (Call("list_orders", {"status": "lost"}), "invalid_value"),
    (Call("get_order", {"order_id": "O-9"}), "not_found"),
    (Call("get_stock", {"sku": "S9"}), "not_found"),
    (Call("update_order", {"order_id": "O-2", "status": "pending"}), "invalid_transition"),
    (Call("update_order", {"order_id": "O-3", "status": "shipped"}), "insufficient_stock"),
    (Call("refund", {"order_id": "O-1", "amount_cents": 100}), "invalid_state"),
    (Call("refund", {"order_id": "O-2", "amount_cents": 751}), "exceeds_total"),
    (Call("refund", {"order_id": "O-2", "amount_cents": 0}), "invalid_value"),
    (Call("list_events", {"date": "2026-02-30"}), "invalid_value"),
    (Call("create_event", {"title": "X", "date": "2026-03-02", "start": "11:00", "end": "11:30"}), "conflict"),
    (Call("create_event", {"title": "X", "date": "2026-03-02", "start": "14:00", "end": "13:00"}), "invalid_value"),
    (Call("create_event", {"title": "X", "date": "2026-03-02", "start": "9:00", "end": "13:00"}), "invalid_value"),
    (Call("find_free_slot", {"date": "2026-03-02", "duration_minutes": 0}), "invalid_value"),
    (Call("delete_event", {"event_id": "evt-999"}), "not_found"),
    # schema-level
    (Call("teleport", {}), "unknown_tool"),
    (Call("read_file", {}), "invalid_args"),
    (Call("read_file", {"path": "a/x.txt", "mode": "r"}), "invalid_args"),
    (Call("refund", {"order_id": "O-2", "amount_cents": "100"}), "invalid_args"),
    (Call("refund", {"order_id": "O-2", "amount_cents": True}), "invalid_args"),
    (Call("refund", {"order_id": "O-2", "amount_cents": 1.5}), "invalid_args"),
]


@pytest.mark.parametrize("call,code", ERRORS, ids=[f"{c.tool}-{code}" for c, code in ERRORS])
def test_errors_leave_state_unchanged(call, code):
    s = base_state()
    new, resp = run(call, s)
    assert resp["error"] == code, resp
    assert new == s
    assert (validate_call(call) is None) == (code not in ("unknown_tool", "invalid_args"))


def test_every_tool_has_happy_and_error_case():
    assert {c.tool for c, _, _ in HAPPY} == set(TOOL_NAMES)
    assert set(TOOL_NAMES) <= {c.tool for c, _ in ERRORS}


def test_response_does_not_alias_state():
    s = base_state()
    new, resp = call_tool(s, Call("get_order", {"order_id": "O-1"}))
    resp["order"]["items"].append("junk")
    assert s == base_state() and new == base_state()


def test_ship_decrements_stock_cancel_does_not():
    new, _ = run(Call("update_order", {"order_id": "O-1", "status": "shipped"}))
    assert new["inventory"]["stock"]["S1"] == 1
    new, _ = run(Call("update_order", {"order_id": "O-3", "status": "cancelled"}))
    assert new["inventory"]["stock"] == base_state()["inventory"]["stock"]


def test_refund_accumulates_up_to_total():
    s, _ = run(Call("refund", {"order_id": "O-2", "amount_cents": 500}))
    s, r = run(Call("refund", {"order_id": "O-2", "amount_cents": 250}), s)
    assert r["refunded_cents"] == 750 and s["inventory"]["orders"]["O-2"]["refunds"] == [500, 250]
    s2, r = run(Call("refund", {"order_id": "O-2", "amount_cents": 1}), s)
    assert r["error"] == "exceeds_total" and s2 == s


def test_find_free_slot_edges():
    s = base_state()
    _, r = run(Call("find_free_slot", {"date": "2026-03-02", "duration_minutes": 60}), s)
    assert (r["start"], r["end"]) == ("12:00", "13:00")
    _, r = run(Call("find_free_slot", {"date": "2026-03-03", "duration_minutes": 480}), s)
    assert (r["start"], r["end"]) == ("09:00", "17:00")
    _, r = run(Call("find_free_slot", {"date": "2026-03-02", "duration_minutes": 480}), s)
    assert r["error"] == "no_slot"


def test_create_event_touching_is_allowed_and_ids_increment():
    s, r = run(Call("create_event", {"title": "A", "date": "2026-03-02", "start": "09:30", "end": "10:00"}))
    assert r["event"]["event_id"] == "evt-003"
    s, r = run(Call("create_event", {"title": "B", "date": "2026-03-02", "start": "12:00", "end": "12:30"}), s)
    assert r["event"]["event_id"] == "evt-004" and s["calendar"]["next_seq"] == 5


def test_deterministic():
    for call, _, _ in HAPPY:
        a = call_tool(base_state(), call)
        b = call_tool(base_state(), call)
        assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
