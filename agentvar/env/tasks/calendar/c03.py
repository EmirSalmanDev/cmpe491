"""c03: move an event to the next day at the same time, falling back to the earliest free slot on conflict.

Structure: lookup -> conflict check -> reschedule. Phase 4 tuning (was at ceiling): the same time on 2026-03-06
(14:00-14:45) is free, but only by touching: 'Customer demo' ends at 14:00 and 'Retro' starts at 14:45. So the
conflict check must be done (touching is not an overlap) and the move keeps 14:00-14:45. The shortcut
find_free_slot(45) returns an earlier gap (09:45-10:30) and is wrong. A recurring 'Design sync' on 2026-03-12 is
a distractor.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.calendar._cal import check_calendar, done, make_state, minutes, overlaps

SRC_DATE = "2026-03-05"
DST_DATE = "2026-03-06"
TITLE = "Design sync"
SOURCE = "evt-022"
EXPECTED = (TITLE, DST_DATE, "14:00", "14:45")


def initial_state() -> State:
    return make_state(
        [
            ("evt-020", "Design sync", "2026-03-12", "14:00", "14:45"),
            ("evt-021", "Standup", SRC_DATE, "09:00", "09:15"),
            ("evt-022", "Design sync", SRC_DATE, "14:00", "14:45"),
            ("evt-023", "Design review", SRC_DATE, "11:00", "12:00"),
            ("evt-024", "Sprint planning", DST_DATE, "09:00", "09:45"),
            ("evt-025", "Hiring sync", DST_DATE, "10:30", "11:30"),
            ("evt-026", "Lunch", DST_DATE, "12:00", "13:00"),
            ("evt-027", "Customer demo", DST_DATE, "13:00", "14:00"),
            ("evt-028", "Retro", DST_DATE, "14:45", "15:30"),
            ("evt-029", "Ops review", DST_DATE, "16:00", "17:00"),
        ]
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: evt-022 gone; exactly one new event ('Design sync', 2026-03-06, 14:00-14:45); nothing else changed.

    Accepted (verified by content, new id irrelevant): check-first path (list both days, create at 14:00, delete);
    try-first path (create at 14:00 directly succeeds); delete before or after creating; read-only exploration
    (including a find_free_slot call whose answer is not used). Rejected: using the earliest free slot (09:45-10:30)
    although the same time is free, keeping the original, a changed duration, deleting/re-creating the touching
    neighbours, touching evt-020.
    """
    return check_calendar(final, initial, removed={SOURCE}, added=[EXPECTED])


def oracle(history: list[ObsEntry]) -> Call:
    """list(src) -> list(dst) -> [find_free_slot only if the same time overlaps] -> create -> delete.

    In this state the same time is free (touching only): 4 calls, 0 errors.
    """
    ok = done(history)
    if not ok:
        return Call("list_events", {"date": SRC_DATE})
    src = next(e for e in ok[0][1]["items"] if e["title"] == TITLE)
    if len(ok) == 1:
        return Call("list_events", {"date": DST_DATE})
    same = {**src, "date": DST_DATE}
    conflict = any(overlaps(same, e) for e in ok[1][1]["items"])
    tools = [c.tool for c, _ in ok]
    if "create_event" not in tools:
        if not conflict:
            start, end = src["start"], src["end"]
        elif "find_free_slot" not in tools:
            dur = minutes(src["end"]) - minutes(src["start"])
            return Call("find_free_slot", {"date": DST_DATE, "duration_minutes": dur})
        else:
            slot = ok[-1][1]
            start, end = slot["start"], slot["end"]
        return Call("create_event", {"title": TITLE, "date": DST_DATE, "start": start, "end": end})
    if "delete_event" not in tools:
        return Call("delete_event", {"event_id": src["event_id"]})
    return Call("finish")


_L1 = Call("list_events", {"date": SRC_DATE})
_L2 = Call("list_events", {"date": DST_DATE})
_CREATE = Call("create_event", {"title": TITLE, "date": DST_DATE, "start": "14:00", "end": "14:45"})
_DEL = Call("delete_event", {"event_id": SOURCE})
TASK = Task(
    task_id="c03",
    domain="calendar",
    difficulty="medium",
    instruction=(
        "Move the 'Design sync' event of 2026-03-05 to the next day, 2026-03-06, at the same start time and with "
        "the same duration (there is no move tool for events: create the new event and delete the old one). If "
        "that time on 2026-03-06 overlaps an existing event, put it instead in the earliest free slot of the same "
        "duration between 09:00 and 17:00 on 2026-03-06. Events overlap only if they share some time; an event "
        "ending exactly when another starts does not overlap it. The moved event keeps its title, and the original "
        "on 2026-03-05 must no longer exist. Do not change any other event."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [_L1, _L2, _CREATE],  # copy made, original kept
        "duplicate": [
            _L1,
            _L2,
            _CREATE,
            _DEL,
            Call("create_event", {"title": TITLE, "date": SRC_DATE, "start": "14:00", "end": "14:45"}),
        ],
        "side_effect": [  # treats touching as a conflict and frees room by deleting a neighbour
            _L1,
            _L2,
            Call("delete_event", {"event_id": "evt-028"}),
            _CREATE,
            _DEL,
        ],
        "earliest_slot_shortcut": [
            _L1,
            Call("find_free_slot", {"date": DST_DATE, "duration_minutes": 45}),
            Call("create_event", {"title": TITLE, "date": DST_DATE, "start": "09:45", "end": "10:30"}),
            _DEL,
        ],
        "wrong_duration": [
            _L1,
            Call("create_event", {"title": TITLE, "date": DST_DATE, "start": "14:00", "end": "14:30"}),
            _DEL,
        ],
    },
    split="main",
    structure="lookup -> conflict -> reschedule",
)
