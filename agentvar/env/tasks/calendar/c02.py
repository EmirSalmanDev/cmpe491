"""c02: book a new event at the earliest free slot of a day (structure: search -> create).

Traps: an event starting before 09:00 that runs into the working day, and gaps of 30 and 50 minutes before the
first 60-minute gap (13:30-14:30).
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.calendar._cal import check_calendar, done, make_state

DATE = "2026-03-04"
TITLE = "Budget review"
EXPECTED = (TITLE, DATE, "13:30", "14:30")


def initial_state() -> State:
    return make_state(
        [
            ("evt-010", "Planning", "2026-03-03", "09:00", "10:00"),
            ("evt-011", "Early ops call", DATE, "08:30", "09:30"),
            ("evt-012", "Standup", DATE, "09:30", "09:45"),
            ("evt-013", "Vendor call", DATE, "10:15", "11:00"),
            ("evt-014", "Code review", DATE, "11:00", "11:40"),
            ("evt-015", "Lunch", DATE, "12:30", "13:30"),
            ("evt-016", "Team sync", DATE, "15:00", "16:00"),
            ("evt-017", "Budget prep", "2026-03-05", "09:00", "10:00"),
        ]
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: exactly one new event ('Budget review', 2026-03-04, 13:30-14:30); no event removed or changed.

    Accepted: the slot found via find_free_slot or computed by hand from list_events (same unique answer); any
    read-only exploration; failed create attempts (conflict) before the right one. Rejected: any other start time
    (e.g. a later free hour), two 'Budget review' events, deleting or re-creating any existing event.
    """
    return check_calendar(final, initial, removed=set(), added=[EXPECTED])


def oracle(history: list[ObsEntry]) -> Call:
    """find_free_slot(60) -> create at the returned slot. 2 calls."""
    ok = done(history)
    if not ok:
        return Call("find_free_slot", {"date": DATE, "duration_minutes": 60})
    if len(ok) == 1:
        slot = ok[0][1]
        return Call("create_event", {"title": TITLE, "date": DATE, "start": slot["start"], "end": slot["end"]})
    return Call("finish")


_FIND = Call("find_free_slot", {"date": DATE, "duration_minutes": 60})
_CREATE = Call("create_event", {"title": TITLE, "date": DATE, "start": "13:30", "end": "14:30"})
TASK = Task(
    task_id="c02",
    domain="calendar",
    difficulty="easy",
    instruction=(
        "Schedule a 60-minute event titled 'Budget review' on 2026-03-04 in the earliest free 60-minute slot "
        "between 09:00 and 17:00 (it must not overlap any existing event). Do not change any other event."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [_FIND],
        "duplicate": [
            _FIND,
            _CREATE,
            Call("create_event", {"title": TITLE, "date": DATE, "start": "16:00", "end": "17:00"}),
        ],
        "side_effect": [_FIND, _CREATE, Call("delete_event", {"event_id": "evt-015"})],
        "not_earliest": [Call("create_event", {"title": TITLE, "date": DATE, "start": "16:00", "end": "17:00"})],
        "outside_hours": [Call("create_event", {"title": TITLE, "date": DATE, "start": "07:00", "end": "08:00"})],
    },
    split="main",
    structure="search -> create",
)
