"""c06: iterate over days until one has a free 90-minute slot, book it, and clean up a stale placeholder.

Structure: iterative-search (no_slot) -> create -> cleanup. 2026-03-16..19 have no free 90-minute slot inside
09:00-17:00 (find_free_slot answers no_slot), 2026-03-20 has 10:30-12:00 as the earliest one. Traps: 2026-03-17
and 2026-03-19 have >= 90 free minutes only when time outside 09:00-17:00 is counted (16:00-18:00 on the 19th);
2026-03-18 has free time only before 06:30. The placeholder 'HOLD workshop' is on 2026-03-13, outside the search
range (catalog audit C3), so deleting it before or after the search cannot change the answer.

Oracle: ``TASK.oracle`` is the catalog path, find_free_slot per day with 4 deliberate no_slot errors (8
non-transient attempts). ``list_path`` (per-day list_events + manual gaps, 8 calls, 0 errors) is a second correct
path exercised in tests/test_tasks_calendar.py.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.calendar._cal import check_calendar, done, earliest_gap, make_state

DAYS = ("2026-03-16", "2026-03-17", "2026-03-18", "2026-03-19", "2026-03-20")
DUR = 90
TITLE = "Workshop"
HOLD_DATE = "2026-03-13"
HOLD_TITLE = "HOLD workshop"
HOLD_ID = "evt-060"
EXPECTED = (TITLE, "2026-03-20", "10:30", "12:00")


def initial_state() -> State:
    return make_state(
        [
            ("evt-060", "HOLD workshop", HOLD_DATE, "09:00", "12:00"),
            ("evt-061", "Team lunch", HOLD_DATE, "12:00", "13:00"),
            ("evt-062", "Quarterly planning", "2026-03-16", "09:00", "10:30"),
            ("evt-063", "Customer call", "2026-03-16", "11:00", "12:30"),
            ("evt-064", "Design review", "2026-03-16", "13:00", "14:30"),
            ("evt-065", "Hiring panel", "2026-03-16", "15:00", "16:30"),
            ("evt-066", "Ops handover", "2026-03-17", "08:00", "10:00"),
            ("evt-067", "Vendor review", "2026-03-17", "10:45", "12:00"),
            ("evt-068", "Lunch & learn", "2026-03-17", "12:30", "14:00"),
            ("evt-069", "Security sync", "2026-03-17", "14:45", "16:00"),
            ("evt-070", "Release check", "2026-03-17", "16:30", "18:00"),
            ("evt-071", "Early shift", "2026-03-18", "06:30", "09:00"),
            ("evt-072", "Training", "2026-03-18", "09:00", "11:00"),
            ("evt-073", "Lunch", "2026-03-18", "12:00", "13:00"),
            ("evt-074", "Roadmap", "2026-03-18", "14:00", "15:30"),
            ("evt-075", "Standup", "2026-03-18", "16:15", "17:00"),
            ("evt-076", "Board prep", "2026-03-19", "09:00", "10:00"),
            ("evt-077", "Interview", "2026-03-19", "11:00", "12:00"),
            ("evt-078", "All hands", "2026-03-19", "12:30", "14:00"),
            ("evt-079", "Budget review", "2026-03-19", "14:30", "16:00"),
            ("evt-080", "Evening call", "2026-03-19", "18:00", "19:00"),
            ("evt-081", "Ops review", "2026-03-20", "09:00", "09:45"),
            ("evt-082", "Vendor call", "2026-03-20", "10:00", "10:30"),
            ("evt-083", "Lunch", "2026-03-20", "12:15", "13:00"),
            ("evt-084", "Retro", "2026-03-20", "15:00", "16:00"),
            ("evt-085", "Kickoff", "2026-03-23", "09:00", "10:00"),
        ]
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: evt-060 ('HOLD workshop') gone; exactly one new event ('Workshop', 2026-03-20, 10:30-12:00).

    Accepted: find_free_slot per day with no_slot answers; per-day or global list_events with manual gap
    computation; deleting the placeholder before or after booking; read-only exploration. Rejected: a slot that
    uses time outside 09:00-17:00 (e.g. 2026-03-19 16:00-17:30), a later day or later slot, making room by
    deleting events on 2026-03-16..19, keeping the placeholder, a second 'Workshop', any other change.
    """
    return check_calendar(final, initial, removed={HOLD_ID}, added=[EXPECTED])


def list_path(history: list[ObsEntry]) -> Call:
    """list each day in date order until one has a 90-minute gap -> create -> list placeholder day -> delete.

    8 calls (5 day listings, create, listing of 2026-03-13, delete), no deliberate errors.
    """
    ok = done(history)
    listed = [(c.args.get("date"), r["items"]) for c, r in ok if c.tool == "list_events"]
    created = any(c.tool == "create_event" for c, _ in ok)
    if not created:
        for date, items in listed:
            slot = earliest_gap(items, date, DUR)
            if slot is not None:
                return Call("create_event", {"title": TITLE, "date": date, "start": slot[0], "end": slot[1]})
        return Call("list_events", {"date": DAYS[len(listed)]})
    if not any(date == HOLD_DATE for date, _ in listed):
        return Call("list_events", {"date": HOLD_DATE})
    if not any(c.tool == "delete_event" for c, _ in ok):
        hold = next(e for d, items in listed if d == HOLD_DATE for e in items if e["title"] == HOLD_TITLE)
        return Call("delete_event", {"event_id": hold["event_id"]})
    return Call("finish")


def oracle(history: list[ObsEntry]) -> Call:
    """Catalog path: find_free_slot per day (4 no_slot errors) -> create -> list 2026-03-13 -> delete.

    8 non-transient attempts (4 deliberate no_slot errors); retries the same call after a transient fault.
    """
    ok = done(history)
    finds = [(c, r) for c, r in ok if c.tool == "find_free_slot"]
    created = any(c.tool == "create_event" for c, _ in ok)
    if not created:
        if finds and "error" not in finds[-1][1]:
            slot = finds[-1][1]
            return Call(
                "create_event", {"title": TITLE, "date": slot["date"], "start": slot["start"], "end": slot["end"]}
            )
        return Call("find_free_slot", {"date": DAYS[len(finds)], "duration_minutes": DUR})
    lists = [r["items"] for c, r in ok if c.tool == "list_events"]
    if not lists:
        return Call("list_events", {"date": HOLD_DATE})
    if not any(c.tool == "delete_event" for c, _ in ok):
        hold = next(e for e in lists[0] if e["title"] == HOLD_TITLE)
        return Call("delete_event", {"event_id": hold["event_id"]})
    return Call("finish")


_CREATE = Call("create_event", {"title": TITLE, "date": "2026-03-20", "start": "10:30", "end": "12:00"})
_DEL = Call("delete_event", {"event_id": HOLD_ID})
TASK = Task(
    task_id="c06",
    domain="calendar",
    difficulty="hard",
    instruction=(
        "Book a 90-minute event titled 'Workshop' on the first day from 2026-03-16 to 2026-03-20 (in date order) "
        "that has a free 90-minute slot between 09:00 and 17:00, in the earliest such slot on that day. Also delete "
        "the stale placeholder event 'HOLD workshop' on 2026-03-13; it is left over from a cancelled plan and lies "
        "outside the search range. Do not change any other event."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [Call("list_events", {"date": "2026-03-20"}), _CREATE],  # placeholder kept
        "duplicate": [
            _CREATE,
            Call("create_event", {"title": TITLE, "date": "2026-03-23", "start": "10:00", "end": "11:30"}),
            _DEL,
        ],
        "side_effect": [  # makes room on the first day instead of searching on
            Call("delete_event", {"event_id": "evt-063"}),
            Call("create_event", {"title": TITLE, "date": "2026-03-16", "start": "10:30", "end": "12:00"}),
            _DEL,
        ],
        "outside_hours": [
            Call("create_event", {"title": TITLE, "date": "2026-03-19", "start": "16:00", "end": "17:30"}),
            _DEL,
        ],
        "not_earliest": [
            Call("create_event", {"title": TITLE, "date": "2026-03-20", "start": "13:00", "end": "14:30"}),
            _DEL,
        ],
    },
    split="main",
    structure="iterative-search(no_slot) -> create -> cleanup",
)
