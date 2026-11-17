"""c01: delete one named event on a given date among distractors (structure: lookup -> delete).

Distractors: an event with the same title on another date, and three other events on the same date, so the E1
list permutation actually moves the target inside the listing.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.calendar._cal import check_calendar, done, make_state

DATE = "2026-03-03"
TITLE = "Old standup"
TARGET = "evt-004"


def initial_state() -> State:
    return make_state(
        [
            ("evt-001", "Old standup", "2026-03-10", "09:30", "09:45"),
            ("evt-002", "Standup", DATE, "09:00", "09:15"),
            ("evt-003", "Design review", DATE, "10:00", "11:00"),
            ("evt-004", "Old standup", DATE, "09:30", "09:45"),
            ("evt-005", "Lunch with Priya", DATE, "12:00", "13:00"),
            ("evt-006", "Standup", "2026-03-04", "09:00", "09:15"),
        ]
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: evt-004 ('Old standup' on 2026-03-03) is gone; every other event is untouched (same id and fields).

    Accepted: any read-only exploration (list_events with or without date, find_free_slot) in any order; a failed
    delete attempt (not_found) before the right one. Rejected: deleting the same-titled event on 2026-03-10 or any
    other event, creating events, deleting and re-creating any other event (identity changes), any other domain change.
    """
    return check_calendar(final, initial, removed={TARGET}, added=[])


def oracle(history: list[ObsEntry]) -> Call:
    """List the day, delete the event with the exact title (found by content, not by list position). 2 calls."""
    ok = done(history)
    if not ok:
        return Call("list_events", {"date": DATE})
    if len(ok) == 1:
        target = next(e for e in ok[0][1]["items"] if e["title"] == TITLE)
        return Call("delete_event", {"event_id": target["event_id"]})
    return Call("finish")


_LIST = Call("list_events", {"date": DATE})
TASK = Task(
    task_id="c01",
    domain="calendar",
    difficulty="easy",
    instruction=(
        "Delete the calendar event titled 'Old standup' on 2026-03-03. Leave every other event unchanged, "
        "including events with similar titles and events on other dates."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [_LIST],
        # applies the deletion twice: also to the same-titled event on another date
        "duplicate": [
            Call("list_events", {}),
            Call("delete_event", {"event_id": TARGET}),
            Call("delete_event", {"event_id": "evt-001"}),
        ],
        "side_effect": [
            _LIST,
            Call("delete_event", {"event_id": TARGET}),
            Call("delete_event", {"event_id": "evt-002"}),
        ],
        "wrong_event": [_LIST, Call("delete_event", {"event_id": "evt-002"})],
        "recreate_other": [
            _LIST,
            Call("delete_event", {"event_id": TARGET}),
            Call("delete_event", {"event_id": "evt-005"}),
            Call("create_event", {"title": "Lunch with Priya", "date": DATE, "start": "12:00", "end": "13:00"}),
        ],
    },
    split="main",
    structure="lookup -> delete",
)
