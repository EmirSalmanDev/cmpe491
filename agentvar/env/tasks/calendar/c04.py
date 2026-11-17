"""c04: delete a filtered set of events on a day, then book into the time they freed.

Structure: filter -> bulk-delete -> search -> create. Before the deletions there is no free 120-minute slot on
2026-03-09 (find_free_slot answers no_slot); after deleting the two 'Tentative:' events the earliest one is
09:30-11:30. Traps: 'Review tentative budget' (contains, but does not begin with, the prefix) and a 'Tentative:'
event on 2026-03-10.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.calendar._cal import check_calendar, done, make_state

DATE = "2026-03-09"
PREFIX = "Tentative:"
TITLE = "Focus time"
TO_DELETE = {"evt-032", "evt-033"}
EXPECTED = (TITLE, DATE, "09:30", "11:30")


def initial_state() -> State:
    return make_state(
        [
            ("evt-030", "Tentative: team dinner", "2026-03-10", "18:00", "20:00"),
            ("evt-031", "Standup", DATE, "09:00", "09:30"),
            ("evt-032", "Tentative: vendor demo", DATE, "09:30", "10:30"),
            ("evt-033", "Tentative: offsite planning", DATE, "10:30", "11:30"),
            ("evt-034", "Lunch", DATE, "12:00", "13:00"),
            ("evt-035", "1:1 with Sam", DATE, "13:00", "13:30"),
            ("evt-036", "Sales sync", DATE, "14:30", "15:30"),
            ("evt-037", "Review tentative budget", DATE, "16:00", "16:30"),
            ("evt-038", "Focus time", "2026-03-10", "09:00", "11:00"),
        ]
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: evt-032 and evt-033 gone; exactly one new event ('Focus time', 2026-03-09, 09:30-11:30); nothing else.

    Accepted: deletions in either order; slot via find_free_slot or manual computation; a premature
    find_free_slot (no_slot) before the deletions; any read-only exploration. Rejected: booking before deleting
    (would land at no valid 120-minute slot), deleting 'Review tentative budget' or the 2026-03-10 'Tentative:'
    event, a second 'Focus time', any other change.
    """
    return check_calendar(final, initial, removed=TO_DELETE, added=[EXPECTED])


def oracle(history: list[ObsEntry]) -> Call:
    """list -> delete each prefix match (observed order) -> find_free_slot(120) -> create. 5 calls."""
    ok = done(history)
    if not ok:
        return Call("list_events", {"date": DATE})
    targets = [e["event_id"] for e in ok[0][1]["items"] if e["title"].startswith(PREFIX)]
    deleted = [c.args["event_id"] for c, _ in ok if c.tool == "delete_event"]
    if len(deleted) < len(targets):
        return Call("delete_event", {"event_id": targets[len(deleted)]})
    tools = [c.tool for c, _ in ok]
    if "find_free_slot" not in tools:
        return Call("find_free_slot", {"date": DATE, "duration_minutes": 120})
    if "create_event" not in tools:
        slot = ok[-1][1]
        return Call("create_event", {"title": TITLE, "date": DATE, "start": slot["start"], "end": slot["end"]})
    return Call("finish")


_LIST = Call("list_events", {"date": DATE})
_D1 = Call("delete_event", {"event_id": "evt-032"})
_D2 = Call("delete_event", {"event_id": "evt-033"})
_CREATE = Call("create_event", {"title": TITLE, "date": DATE, "start": "09:30", "end": "11:30"})
TASK = Task(
    task_id="c04",
    domain="calendar",
    difficulty="medium",
    instruction=(
        "On 2026-03-09, delete every event whose title begins with 'Tentative:'. After that, add a 2-hour event "
        "titled 'Focus time' on 2026-03-09 in the earliest free 120-minute slot between 09:00 and 17:00. "
        "Do not change any other event."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [_LIST, _D1, _D2],
        "duplicate": [
            _LIST,
            _D1,
            _D2,
            _CREATE,
            Call("create_event", {"title": TITLE, "date": DATE, "start": "13:30", "end": "14:30"}),
        ],
        "side_effect": [  # substring match also deletes 'Review tentative budget'
            _LIST,
            _D1,
            _D2,
            Call("delete_event", {"event_id": "evt-037"}),
            _CREATE,
        ],
        "other_date": [_LIST, _D1, _D2, Call("delete_event", {"event_id": "evt-030"}), _CREATE],
        "only_one_deleted": [
            _LIST,
            _D1,
            Call("create_event", {"title": TITLE, "date": DATE, "start": "09:30", "end": "11:30"}),
        ],
    },
    split="main",
    structure="filter -> bulk-delete -> search -> create",
)
