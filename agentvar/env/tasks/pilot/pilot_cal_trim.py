"""pilot_cal_trim: trim every event of a week that runs past 17:00 so it ends at 17:00 (delete + re-create).

Structure: filter -> recreate-trimmed. Two events in 2026-03-09..13 start before and end after 17:00
(2026-03-09 'Customer workshop', 2026-03-11 'Incident drill'). Distractors: an event ending exactly at 17:00, an
evening event starting after 17:00, and a late event outside the date range.

Catalog deviation: the catalog says "on one day", but two non-overlapping events cannot both contain 17:00 on the
same day, and overlapping ones could not both be re-created; the range is therefore one working week (still
5 calls: one global list, two delete+create pairs).
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.calendar._cal import DAY_END, check_calendar, done, make_state, minutes

FIRST, LAST = "2026-03-09", "2026-03-13"
CUTOFF = "17:00"
TARGETS = {"evt-202", "evt-205"}
EXPECTED = [
    ("Customer workshop", "2026-03-09", "14:00", CUTOFF),
    ("Incident drill", "2026-03-11", "15:30", CUTOFF),
]


def initial_state() -> State:
    return make_state(
        [
            ("evt-201", "Standup", "2026-03-09", "09:00", "09:15"),
            ("evt-202", "Customer workshop", "2026-03-09", "14:00", "17:30"),
            ("evt-203", "Team dinner", "2026-03-10", "18:00", "20:00"),
            ("evt-204", "Release review", "2026-03-10", "16:00", "17:00"),
            ("evt-205", "Incident drill", "2026-03-11", "15:30", "18:15"),
            ("evt-206", "Sync", "2026-03-11", "10:00", "10:30"),
            ("evt-207", "Late deploy", "2026-03-16", "16:00", "19:00"),
            ("evt-208", "Planning", "2026-03-12", "09:00", "10:00"),
        ]
    )


def _is_target(e: dict[str, Any]) -> bool:
    return FIRST <= e["date"] <= LAST and minutes(e["start"]) < DAY_END < minutes(e["end"])


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: evt-202 and evt-205 gone and re-created (any ids) with the same title/date/start and end 17:00.

    Accepted: global or per-day listing; either event first; a failed create before deleting (conflict with the
    original) followed by delete + create; read-only exploration. Rejected: trimming the evening event or the
    out-of-range event, touching the event that already ends at 17:00, changing start times, keeping the original
    or adding a second copy (e.g. splitting into two events), any other change.
    """
    return check_calendar(final, initial, removed=TARGETS, added=EXPECTED)


def oracle(history: list[ObsEntry]) -> Call:
    """list_events() -> for each target (observed order): delete -> create trimmed. 5 calls."""
    ok = done(history)
    if not ok:
        return Call("list_events", {})
    targets = [e for e in ok[0][1]["items"] if _is_target(e)]
    rest = ok[1:]
    for k, ev in enumerate(targets):
        step = rest[2 * k : 2 * k + 2]
        if len(step) == 0:
            return Call("delete_event", {"event_id": ev["event_id"]})
        if len(step) == 1:
            return Call("create_event", {"title": ev["title"], "date": ev["date"], "start": ev["start"], "end": CUTOFF})
    return Call("finish")


def _mk(i: int, end: str = CUTOFF) -> Call:
    t, d, s, _ = EXPECTED[i]
    return Call("create_event", {"title": t, "date": d, "start": s, "end": end})


def _del(eid: str) -> Call:
    return Call("delete_event", {"event_id": eid})


_LIST = Call("list_events", {})
TASK = Task(
    task_id="pilot_cal_trim",
    domain="calendar",
    difficulty="medium",
    instruction=(
        "For every calendar event from 2026-03-09 to 2026-03-13 (inclusive) that starts before 17:00 but ends after "
        "17:00, shorten it so that it ends at 17:00; it keeps its title, date and start time. Events cannot be "
        "edited in place, so delete such an event and create it again with the new end time. Events that start at "
        "or after 17:00, events outside that date range and all other events must stay unchanged."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [_LIST, _del("evt-202"), _mk(0)],
        "duplicate": [  # splits instead of trimming: a second copy after 17:00
            _LIST,
            _del("evt-202"),
            _mk(0),
            Call(
                "create_event", {"title": "Customer workshop", "date": "2026-03-09", "start": "17:00", "end": "17:30"}
            ),
            _del("evt-205"),
            _mk(1),
        ],
        "side_effect": [  # also "trims" the out-of-range event
            _LIST,
            _del("evt-202"),
            _mk(0),
            _del("evt-205"),
            _mk(1),
            _del("evt-207"),
            Call("create_event", {"title": "Late deploy", "date": "2026-03-16", "start": "16:00", "end": "17:00"}),
        ],
        "deleted_only": [_LIST, _del("evt-202"), _del("evt-205")],
        "evening_deleted": [_LIST, _del("evt-202"), _mk(0), _del("evt-205"), _mk(1), _del("evt-203")],
    },
    split="pilot",
    structure="filter -> recreate-trimmed",
)
