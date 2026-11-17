"""c05: per-day aggregation over three days, then rank events by duration and trim each day to 3 events.

Structure: aggregate-per-day -> rank -> bulk-delete. 2026-03-10 has 5 events (delete the 15- and 30-minute ones),
2026-03-11 has exactly 3 (untouched), 2026-03-12 has 4 (delete the 10-minute one). Durations within each day are
all distinct (no ties). Traps: on 2026-03-10 the two earliest-starting events are not the two shortest;
2026-03-09 (outside the range) also has more than 3 events and short ones.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.calendar._cal import check_calendar, done, make_state, minutes

DAYS = ("2026-03-10", "2026-03-11", "2026-03-12")
KEEP = 3
TO_DELETE = {"evt-041", "evt-045", "evt-046"}


def initial_state() -> State:
    return make_state(
        [
            ("evt-041", "Standup", "2026-03-10", "09:00", "09:15"),
            ("evt-042", "Sprint review", "2026-03-12", "09:30", "11:00"),
            ("evt-043", "Design review", "2026-03-10", "10:00", "11:30"),
            ("evt-044", "Standup", "2026-03-11", "09:00", "09:15"),
            ("evt-045", "Coffee chat", "2026-03-10", "11:30", "12:00"),
            ("evt-046", "Quick sync", "2026-03-12", "11:00", "11:10"),
            ("evt-047", "Client call", "2026-03-10", "13:00", "13:45"),
            ("evt-048", "Workshop", "2026-03-11", "10:00", "12:00"),
            ("evt-049", "Lunch & learn", "2026-03-12", "12:00", "13:00"),
            ("evt-050", "Planning", "2026-03-10", "14:00", "16:00"),
            ("evt-051", "1:1 with Lee", "2026-03-11", "15:00", "15:30"),
            ("evt-052", "Retro", "2026-03-12", "16:00", "16:45"),
            ("evt-053", "Standup", "2026-03-09", "09:00", "09:15"),
            ("evt-054", "Sync", "2026-03-09", "10:00", "10:20"),
            ("evt-055", "Review", "2026-03-09", "11:00", "12:00"),
            ("evt-056", "Lunch", "2026-03-09", "12:00", "13:00"),
            ("evt-057", "Standup", "2026-03-13", "09:00", "09:15"),
        ]
    )


def to_delete(events: list[dict[str, Any]]) -> list[str]:
    """Ids the rule removes: on each day in DAYS with > KEEP events, the (n - KEEP) shortest."""
    out: list[str] = []
    for day in DAYS:
        evs = [e for e in events if e["date"] == day]
        evs.sort(key=lambda e: (minutes(e["end"]) - minutes(e["start"]), e["event_id"]))
        out += [e["event_id"] for e in evs[: max(0, len(evs) - KEEP)]]
    return out


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: exactly evt-041, evt-045 and evt-046 deleted; nothing created; nothing else changed.

    Accepted: one global list_events or one listing per day; deletions in any order; read-only exploration.
    Rejected: deleting by start order, touching 2026-03-11 (already 3 events) or days outside the range,
    deleting too many/too few, deleting and re-creating any event.
    """
    return check_calendar(final, initial, removed=TO_DELETE, added=[])


def oracle(history: list[ObsEntry]) -> Call:
    """list_events() -> delete the rule's ids (in observed list order). 4 calls."""
    ok = done(history)
    if not ok:
        return Call("list_events", {})
    targets = set(to_delete(ok[0][1]["items"]))
    ordered = [e["event_id"] for e in ok[0][1]["items"] if e["event_id"] in targets]
    deleted = [c.args["event_id"] for c, _ in ok if c.tool == "delete_event"]
    if len(deleted) < len(ordered):
        return Call("delete_event", {"event_id": ordered[len(deleted)]})
    return Call("finish")


def _dels(*ids: str) -> list[Call]:
    return [Call("delete_event", {"event_id": i}) for i in ids]


_LIST = Call("list_events", {})
TASK = Task(
    task_id="c05",
    domain="calendar",
    difficulty="medium",
    instruction=(
        "Look at the days 2026-03-10, 2026-03-11 and 2026-03-12. On each of these days that has more than 3 "
        "events, delete that day's shortest events (by duration) until exactly 3 events remain on that day. "
        "On each day all event durations are different. Do not change any other event, and do not touch other days."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [_LIST, *_dels("evt-041", "evt-045")],  # 2026-03-12 not trimmed
        "duplicate": [_LIST, *_dels("evt-041", "evt-045", "evt-047", "evt-046")],  # one deletion too many
        "side_effect": [_LIST, *_dels("evt-041", "evt-045", "evt-046", "evt-054")],  # 2026-03-09 trimmed as well
        "by_start_order": [_LIST, *_dels("evt-041", "evt-043", "evt-042")],
        "trim_every_day": [_LIST, *_dels("evt-041", "evt-045", "evt-046", "evt-044")],
    },
    split="main",
    structure="aggregate-per-day -> rank -> bulk-delete",
)
