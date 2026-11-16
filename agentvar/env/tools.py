"""Pure tool implementations: ``call_tool(state, call) -> (new_state, response)``.

State layout (plain JSON-serialisable dict; every key is optional for a tool that does not use it)::

    {
      "files": {"<path>": "<content>", ...},
      "inventory": {
        "orders": {"<order_id>": {"order_id", "customer", "status", "items": [{"sku", "qty", "unit_price_cents"}],
                                   "total_cents", "refunded_cents", "refunds": [int, ...]}},
        "stock": {"<sku>": int},
      },
      "calendar": {"today": "YYYY-MM-DD", "next_seq": int,
                   "events": {"<event_id>": {"event_id", "title", "date", "start", "end"}}},
    }

Conventions
-----------
* Purity: the input state is never mutated. Successful mutating calls return a deep copy; error responses and
  read-only calls return the input state object unchanged. Responses never alias state.
* Money is always **integer cents** (``*_cents`` fields), so there are no float representation issues.
* List-returning tools answer ``{"items": [...]}``; every item carries an identity key (``ToolSpec.identity_key``)
  and the canonical (E0) order is ascending by that key.
* Errors are responses, never exceptions, and leave the state unchanged:
  ``unknown_tool``, ``invalid_args`` (missing / extra / wrong-typed argument; schema-level),
  ``invalid_value`` (well-typed but malformed value, e.g. bad date or path, non-positive amount),
  ``not_found``, ``conflict`` (path/slot already taken), ``not_a_directory``,
  ``invalid_transition``, ``insufficient_stock``, ``invalid_state``, ``exceeds_total``, ``no_slot``.

Files: paths are relative, ``/``-separated, no empty / ``.`` / ``..`` segments, no leading or trailing ``/``.
Directories are implicit (a directory exists iff some file lies below it). ``list_dir("")`` lists the root.

Inventory: order statuses ``pending -> shipped -> delivered`` and ``pending -> cancelled``; nothing else.
Shipping requires ``stock[sku] >= qty`` for every item and decrements stock; cancelling does not touch stock.
``refund`` needs status ``delivered`` or ``cancelled``, a positive amount, and
``refunded_cents + amount <= total_cents``; each successful refund is appended to ``refunds``.

Calendar: times are ``HH:MM`` (00:00-23:59), ``start < end``; events on the same date may touch but not overlap.
New event ids are ``evt-NNN`` from ``calendar.next_seq``. ``find_free_slot`` returns the earliest gap of at least
``duration_minutes`` inside the fixed working day 09:00-17:00.
"""

from __future__ import annotations

import copy
import datetime as _dt
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from agentvar.env.task import Call, Response, State

WORKDAY_START = "09:00"
WORKDAY_END = "17:00"
ORDER_STATUSES = ("pending", "shipped", "delivered", "cancelled")
TRANSITIONS = {("pending", "shipped"), ("pending", "cancelled"), ("shipped", "delivered")}


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]
    mutating: bool
    returns_list: bool
    identity_key: str | None = None  # item key used for canonical ordering / permutation identity


def _params(required: dict[str, str], optional: dict[str, str] | None = None) -> dict[str, Any]:
    props = {k: {"type": t} for k, t in {**required, **(optional or {})}.items()}
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}


TOOL_SPECS: tuple[ToolSpec, ...] = (
    # files
    ToolSpec(
        "list_dir",
        "List the files and subdirectories directly inside a directory ('' for the root).",
        _params({"path": "string"}),
        False,
        True,
        "path",
    ),
    ToolSpec("read_file", "Read the full text content of a file.", _params({"path": "string"}), False, False),
    ToolSpec(
        "write_file",
        "Create a file or overwrite it with the given text content.",
        _params({"path": "string", "content": "string"}),
        True,
        False,
    ),
    ToolSpec(
        "move_file",
        "Move or rename a file; fails if the destination already exists.",
        _params({"src": "string", "dst": "string"}),
        True,
        False,
    ),
    ToolSpec("delete_file", "Delete a file.", _params({"path": "string"}), True, False),
    # inventory
    ToolSpec(
        "list_orders",
        "List orders (id, customer, status, total), optionally filtered by status and/or customer.",
        _params({}, {"status": "string", "customer": "string"}),
        False,
        True,
        "order_id",
    ),
    ToolSpec(
        "get_order",
        "Get full details of one order, including items, unit prices and refunds.",
        _params({"order_id": "string"}),
        False,
        False,
    ),
    ToolSpec("get_stock", "Get the on-hand stock quantity for a SKU.", _params({"sku": "string"}), False, False),
    ToolSpec(
        "update_order",
        "Change an order's status (pending->shipped, pending->cancelled, shipped->delivered).",
        _params({"order_id": "string", "status": "string"}),
        True,
        False,
    ),
    ToolSpec(
        "refund",
        "Refund an amount in integer cents on a delivered or cancelled order.",
        _params({"order_id": "string", "amount_cents": "integer"}),
        True,
        False,
    ),
    # calendar
    ToolSpec(
        "list_events",
        "List calendar events, optionally only those on a given date (YYYY-MM-DD).",
        _params({}, {"date": "string"}),
        False,
        True,
        "event_id",
    ),
    ToolSpec(
        "create_event",
        "Create an event on a date with start and end times (HH:MM); must not overlap others.",
        _params({"title": "string", "date": "string", "start": "string", "end": "string"}),
        True,
        False,
    ),
    ToolSpec(
        "find_free_slot",
        "Find the earliest free slot of the given length within working hours 09:00-17:00.",
        _params({"date": "string", "duration_minutes": "integer"}),
        False,
        False,
    ),
    ToolSpec("delete_event", "Delete a calendar event by id.", _params({"event_id": "string"}), True, False),
)
SPECS_BY_NAME: dict[str, ToolSpec] = {s.name: s for s in TOOL_SPECS}
TOOL_NAMES: tuple[str, ...] = tuple(s.name for s in TOOL_SPECS)

_TYPE_CHECKS: dict[str, Callable[[Any], bool]] = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
}


def validate_call(call: Call) -> str | None:
    """Return None if ``call`` names a known tool with schema-valid args, else an error message."""
    spec = SPECS_BY_NAME.get(call.tool)
    if spec is None:
        return f"unknown tool {call.tool!r}"
    if not isinstance(call.args, dict):
        return "args must be an object"
    props = spec.parameters["properties"]
    extra = sorted(k for k in call.args if k not in props)
    if extra:
        return f"unexpected argument(s): {', '.join(map(str, extra))}"
    missing = [k for k in spec.parameters["required"] if k not in call.args]
    if missing:
        return f"missing argument(s): {', '.join(missing)}"
    for k, v in call.args.items():
        t = props[k]["type"]
        if not _TYPE_CHECKS[t](v):
            return f"argument {k!r} must be of type {t}"
    return None


def _err(code: str, message: str, **extra: Any) -> Response:
    return {"error": code, "message": message, **extra}


class _ToolError(Exception):
    def __init__(self, response: Response) -> None:
        super().__init__(response.get("message", ""))
        self.response = response


def _fail(code: str, message: str, **extra: Any) -> _ToolError:
    return _ToolError(_err(code, message, **extra))


# ---------------------------------------------------------------- files
def _check_path(path: str, *, allow_root: bool = False) -> str:
    if path == "" and allow_root:
        return ""
    segs = path.split("/")
    if path == "" or any(s in ("", ".", "..") for s in segs):
        raise _fail("invalid_value", f"invalid path {path!r}: use relative 'dir/name' form without '.', '..' or '//'")
    return path


def _is_dir(files: dict[str, str], path: str) -> bool:
    return path == "" or any(p.startswith(path + "/") for p in files)


def _parent_is_file(files: dict[str, str], path: str) -> str | None:
    segs = path.split("/")
    for i in range(1, len(segs)):
        prefix = "/".join(segs[:i])
        if prefix in files:
            return prefix
    return None


def _list_dir(state: State, a: dict[str, Any]) -> tuple[State, Response]:
    files = state.get("files", {})
    path = _check_path(a["path"], allow_root=True)
    if path in files:
        raise _fail("not_a_directory", f"{path!r} is a file", path=path)
    if not _is_dir(files, path):
        raise _fail("not_found", f"directory {path!r} does not exist", path=path)
    prefix = path + "/" if path else ""
    entries: dict[str, dict[str, Any]] = {}
    for p, content in files.items():
        if not p.startswith(prefix):
            continue
        rest = p[len(prefix) :]
        name, _, below = rest.partition("/")
        full = prefix + name
        if below:
            entries[full] = {"name": name, "path": full, "type": "dir"}
        else:
            entries[full] = {"name": name, "path": full, "type": "file", "size": len(content)}
    return state, {"items": [entries[k] for k in sorted(entries)]}


def _read_file(state: State, a: dict[str, Any]) -> tuple[State, Response]:
    files = state.get("files", {})
    path = _check_path(a["path"])
    if path not in files:
        if _is_dir(files, path):
            raise _fail("invalid_value", f"{path!r} is a directory", path=path)
        raise _fail("not_found", f"file {path!r} does not exist", path=path)
    return state, {"path": path, "content": files[path]}


def _check_writable(files: dict[str, str], path: str) -> None:
    if _is_dir(files, path):
        raise _fail("conflict", f"{path!r} is a directory", path=path)
    parent = _parent_is_file(files, path)
    if parent is not None:
        raise _fail("conflict", f"parent {parent!r} is a file", path=path)


def _write_file(state: State, a: dict[str, Any]) -> tuple[State, Response]:
    files = state.get("files", {})
    path = _check_path(a["path"])
    _check_writable(files, path)
    new = copy.deepcopy(state)
    created = path not in files
    new.setdefault("files", {})[path] = a["content"]
    return new, {"ok": True, "path": path, "created": created, "size": len(a["content"])}


def _move_file(state: State, a: dict[str, Any]) -> tuple[State, Response]:
    files = state.get("files", {})
    src, dst = _check_path(a["src"]), _check_path(a["dst"])
    if src not in files:
        raise _fail("not_found", f"file {src!r} does not exist", path=src)
    if src == dst:
        raise _fail("invalid_value", "source and destination are the same")
    if dst in files:
        raise _fail("conflict", f"destination {dst!r} already exists", path=dst)
    _check_writable(files, dst)
    new = copy.deepcopy(state)
    new["files"][dst] = new["files"].pop(src)
    return new, {"ok": True, "src": src, "dst": dst}


def _delete_file(state: State, a: dict[str, Any]) -> tuple[State, Response]:
    files = state.get("files", {})
    path = _check_path(a["path"])
    if path not in files:
        raise _fail("not_found", f"file {path!r} does not exist", path=path)
    new = copy.deepcopy(state)
    del new["files"][path]
    return new, {"ok": True, "path": path}


# ---------------------------------------------------------------- inventory
def _orders(state: State) -> dict[str, dict[str, Any]]:
    return state.get("inventory", {}).get("orders", {})


def _get_order_or_fail(state: State, order_id: str) -> dict[str, Any]:
    order = _orders(state).get(order_id)
    if order is None:
        raise _fail("not_found", f"order {order_id!r} does not exist", order_id=order_id)
    return order


def _list_orders(state: State, a: dict[str, Any]) -> tuple[State, Response]:
    status = a.get("status")
    if status is not None and status not in ORDER_STATUSES:
        raise _fail("invalid_value", f"status must be one of {list(ORDER_STATUSES)}")
    customer = a.get("customer")
    items = [
        {"order_id": o["order_id"], "customer": o["customer"], "status": o["status"], "total_cents": o["total_cents"]}
        for oid, o in sorted(_orders(state).items())
        if (status is None or o["status"] == status) and (customer is None or o["customer"] == customer)
    ]
    return state, {"items": items}


def _get_order(state: State, a: dict[str, Any]) -> tuple[State, Response]:
    return state, {"order": _get_order_or_fail(state, a["order_id"])}


def _get_stock(state: State, a: dict[str, Any]) -> tuple[State, Response]:
    stock = state.get("inventory", {}).get("stock", {})
    if a["sku"] not in stock:
        raise _fail("not_found", f"sku {a['sku']!r} does not exist", sku=a["sku"])
    return state, {"sku": a["sku"], "on_hand": stock[a["sku"]]}


def _update_order(state: State, a: dict[str, Any]) -> tuple[State, Response]:
    order = _get_order_or_fail(state, a["order_id"])
    target = a["status"]
    if target not in ORDER_STATUSES:
        raise _fail("invalid_value", f"status must be one of {list(ORDER_STATUSES)}")
    if (order["status"], target) not in TRANSITIONS:
        raise _fail(
            "invalid_transition",
            f"cannot change status from {order['status']} to {target}",
            order_id=order["order_id"],
            current=order["status"],
            requested=target,
        )
    stock = state.get("inventory", {}).get("stock", {})
    if target == "shipped":
        short = sorted({it["sku"] for it in order["items"] if stock.get(it["sku"], 0) < it["qty"]})
        if short:
            raise _fail("insufficient_stock", "not enough stock to ship", order_id=order["order_id"], skus=short)
    new = copy.deepcopy(state)
    new_order = new["inventory"]["orders"][order["order_id"]]
    if target == "shipped":
        for it in new_order["items"]:
            new["inventory"]["stock"][it["sku"]] -= it["qty"]
    new_order["status"] = target
    return new, {"ok": True, "order_id": order["order_id"], "status": target}


def _refund(state: State, a: dict[str, Any]) -> tuple[State, Response]:
    order = _get_order_or_fail(state, a["order_id"])
    amount = a["amount_cents"]
    if amount <= 0:
        raise _fail("invalid_value", "amount_cents must be positive")
    if order["status"] not in ("delivered", "cancelled"):
        raise _fail(
            "invalid_state",
            f"cannot refund an order with status {order['status']}",
            order_id=order["order_id"],
            status=order["status"],
        )
    remaining = order["total_cents"] - order["refunded_cents"]
    if amount > remaining:
        raise _fail(
            "exceeds_total",
            f"refund exceeds refundable remainder of {remaining} cents",
            order_id=order["order_id"],
            refundable_cents=remaining,
        )
    new = copy.deepcopy(state)
    new_order = new["inventory"]["orders"][order["order_id"]]
    new_order["refunded_cents"] += amount
    new_order["refunds"].append(amount)
    return new, {"ok": True, "order_id": order["order_id"], "refunded_cents": new_order["refunded_cents"]}


# ---------------------------------------------------------------- calendar
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _check_date(d: str) -> str:
    try:
        ok = bool(_DATE_RE.match(d)) and _dt.date.fromisoformat(d).isoformat() == d
    except ValueError:
        ok = False
    if not ok:
        raise _fail("invalid_value", f"invalid date {d!r}; use YYYY-MM-DD")
    return d


def _minutes(t: str) -> int:
    if not _TIME_RE.match(t):
        raise _fail("invalid_value", f"invalid time {t!r}; use HH:MM (00:00-23:59)")
    return int(t[:2]) * 60 + int(t[3:])


def _hhmm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _events(state: State) -> dict[str, dict[str, Any]]:
    return state.get("calendar", {}).get("events", {})


def _list_events(state: State, a: dict[str, Any]) -> tuple[State, Response]:
    date = a.get("date")
    if date is not None:
        _check_date(date)
    items = [e for eid, e in sorted(_events(state).items()) if date is None or e["date"] == date]
    return state, {"items": items}


def _create_event(state: State, a: dict[str, Any]) -> tuple[State, Response]:
    date = _check_date(a["date"])
    s, e = _minutes(a["start"]), _minutes(a["end"])
    if not a["title"].strip():
        raise _fail("invalid_value", "title must not be empty")
    if s >= e:
        raise _fail("invalid_value", "start must be before end")
    for eid, ev in sorted(_events(state).items()):
        if ev["date"] == date and s < _minutes(ev["end"]) and _minutes(ev["start"]) < e:
            raise _fail("conflict", f"overlaps event {eid}", event_id=eid)
    new = copy.deepcopy(state)
    cal = new.setdefault("calendar", {})
    seq = cal.get("next_seq", 1)
    eid = f"evt-{seq:03d}"
    event = {"event_id": eid, "title": a["title"], "date": date, "start": a["start"], "end": a["end"]}
    cal.setdefault("events", {})[eid] = event
    cal["next_seq"] = seq + 1
    return new, {"ok": True, "event": event}


def _find_free_slot(state: State, a: dict[str, Any]) -> tuple[State, Response]:
    date = _check_date(a["date"])
    dur = a["duration_minutes"]
    day_s, day_e = _minutes(WORKDAY_START), _minutes(WORKDAY_END)
    if dur <= 0 or dur > day_e - day_s:
        raise _fail("invalid_value", f"duration_minutes must be in 1..{day_e - day_s}")
    busy = sorted((_minutes(ev["start"]), _minutes(ev["end"])) for ev in _events(state).values() if ev["date"] == date)
    cursor = day_s
    for bs, be in busy:
        if bs - cursor >= dur and cursor + dur <= day_e:
            break
        cursor = max(cursor, be)
    if cursor + dur > day_e:
        raise _fail("no_slot", f"no free slot of {dur} minutes on {date} between {WORKDAY_START} and {WORKDAY_END}")
    return state, {"date": date, "start": _hhmm(cursor), "end": _hhmm(cursor + dur)}


def _delete_event(state: State, a: dict[str, Any]) -> tuple[State, Response]:
    eid = a["event_id"]
    if eid not in _events(state):
        raise _fail("not_found", f"event {eid!r} does not exist", event_id=eid)
    new = copy.deepcopy(state)
    del new["calendar"]["events"][eid]
    return new, {"ok": True, "event_id": eid}


_IMPLS: dict[str, Callable[[State, dict[str, Any]], tuple[State, Response]]] = {
    "list_dir": _list_dir,
    "read_file": _read_file,
    "write_file": _write_file,
    "move_file": _move_file,
    "delete_file": _delete_file,
    "list_orders": _list_orders,
    "get_order": _get_order,
    "get_stock": _get_stock,
    "update_order": _update_order,
    "refund": _refund,
    "list_events": _list_events,
    "create_event": _create_event,
    "find_free_slot": _find_free_slot,
    "delete_event": _delete_event,
}
assert tuple(_IMPLS) == TOOL_NAMES


def call_tool(state: State, call: Call) -> tuple[State, Response]:
    """Apply one tool call purely. Errors are returned as responses with the state unchanged."""
    if call.tool not in SPECS_BY_NAME:
        return state, _err("unknown_tool", f"unknown tool {call.tool!r}; available: {', '.join(TOOL_NAMES)}")
    msg = validate_call(call)
    if msg is not None:
        return state, _err("invalid_args", msg)
    try:
        new_state, response = _IMPLS[call.tool](state, call.args)
    except _ToolError as exc:
        return state, copy.deepcopy(exc.response)
    return new_state, copy.deepcopy(response)
