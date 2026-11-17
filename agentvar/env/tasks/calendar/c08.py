"""c08: detect the overlapping pairs on a day and resolve each by moving the higher-id event to any free time.

Structure: detect-overlap -> resolve x2. The initial state deliberately contains overlaps (tools only forbid them
at creation). Pairs on 2026-03-24 are disjoint (no chains), titles on that day are unique:
  evt-121 'Roadmap review' 10:00-11:00  x  evt-124 'Budget call' 10:30-11:30     -> move 'Budget call' (60 min)
  evt-122 'Hiring panel'   14:30-16:00  x  evt-125 'Partner sync' 14:00-15:00    -> move 'Partner sync' (60 min)
In pair 2 the kept (lower-id) event starts later, so "move the later one" is wrong. 2026-03-23 has an overlapping
pair that must stay as it is. Free 60-minute slots: 13:00-14:00 and 16:00-17:00.

Phase 4 tuning (was at floor: the model resolved one pair, with a wrong 30-minute duration, and stopped): the
instruction states that there are exactly two overlapping pairs; both movers last a whole hour; the touching
'Lunch talk prep' trap was replaced by a plain, non-touching event.

Many final layouts are correct, so the verifier is purely state-based (catalog audit M9).
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks._verify import unexpected_changes
from agentvar.env.tasks.calendar._cal import (
    CAL_ALLOWED,
    DAY_END,
    DAY_START,
    done,
    event_changes,
    events_of,
    make_state,
    minutes,
    overlaps,
)

DATE = "2026-03-24"
MOVERS = ("evt-124", "evt-125")


def initial_state() -> State:
    return make_state(
        [
            ("evt-120", "Standup", DATE, "09:00", "09:15"),
            ("evt-121", "Roadmap review", DATE, "10:00", "11:00"),
            ("evt-122", "Hiring panel", DATE, "14:30", "16:00"),
            ("evt-123", "Team lunch", DATE, "12:00", "13:00"),
            ("evt-124", "Budget call", DATE, "10:30", "11:30"),
            ("evt-125", "Partner sync", DATE, "14:00", "15:00"),
            ("evt-126", "Ops check", DATE, "09:15", "09:45"),
            ("evt-127", "Vendor demo", "2026-03-23", "10:00", "11:00"),
            ("evt-128", "Ops sync", "2026-03-23", "10:30", "11:30"),
            ("evt-129", "Standup", "2026-03-25", "09:00", "09:15"),
        ]
    )


def movers(events: list[dict[str, Any]]) -> list[str]:
    """Higher id of every overlapping pair on DATE (sorted)."""
    day = sorted((e for e in events if e["date"] == DATE), key=lambda e: e["event_id"])
    out = {b["event_id"] for i, a in enumerate(day) for b in day[i + 1 :] if overlaps(a, b)}
    return sorted(out)


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Final-state predicates (new ids are not checked; they depend on the path):

    1. Removed ids == the higher-id event of each overlapping pair on 2026-03-24; no initial event modified.
    2. Exactly one new event per removed one, on 2026-03-24, same title and same duration as the removed event.
    3. Every new event lies entirely within 09:00-17:00.
    4. No two events on 2026-03-24 overlap in the final state.
    5. Nothing else changed (other days, files, inventory, calendar.today).
    Accepted: any free target times (13:00 and 16:00 in either assignment);
    create-then-delete or delete-then-create; either pair first; read-only exploration; failed create attempts.
    Rejected: moving the lower-id event, changing a duration or title, leaving an overlap, moving outside
    09:00-17:00, resolving the 2026-03-23 overlap, duplicates.
    """
    e0 = events_of(initial)
    expected_removed = movers(list(e0.values()))
    removed, modified, added = event_changes(initial, final)
    want = sorted((e0[i]["title"], minutes(e0[i]["end"]) - minutes(e0[i]["start"])) for i in expected_removed)
    got = sorted((e["title"], minutes(e["end"]) - minutes(e["start"])) for e in added)
    same_day = all(e["date"] == DATE for e in added)
    in_hours = all(minutes(e["start"]) >= DAY_START and minutes(e["end"]) <= DAY_END for e in added)
    day = sorted((e for e in events_of(final).values() if e["date"] == DATE), key=lambda e: e["event_id"])
    clashes = [[a["event_id"], b["event_id"]] for i, a in enumerate(day) for b in day[i + 1 :] if overlaps(a, b)]
    extra = unexpected_changes(initial, final, set(CAL_ALLOWED))
    ok = removed == expected_removed and not modified and got == want and same_day and in_hours
    ok = ok and not clashes and not extra
    return ok, {
        "removed": removed,
        "expected_removed": expected_removed,
        "modified": modified,
        "added": [[e["title"], e["date"], e["start"], e["end"]] for e in added],
        "same_day": same_day,
        "in_hours": in_hours,
        "overlaps": clashes,
        "unexpected_changes": extra,
    }


def oracle(history: list[ObsEntry]) -> Call:
    """list day -> per mover (id order): find_free_slot(duration) -> create -> delete old. 7 calls."""
    ok = done(history)
    if not ok:
        return Call("list_events", {"date": DATE})
    items = ok[0][1]["items"]
    by_id = {e["event_id"]: e for e in items}
    todo = movers(items)
    rest = ok[1:]
    for k, mid in enumerate(todo):
        step = rest[3 * k : 3 * k + 3]
        ev = by_id[mid]
        if len(step) == 0:
            dur = minutes(ev["end"]) - minutes(ev["start"])
            return Call("find_free_slot", {"date": DATE, "duration_minutes": dur})
        if len(step) == 1:
            slot = step[0][1]
            return Call(
                "create_event", {"title": ev["title"], "date": DATE, "start": slot["start"], "end": slot["end"]}
            )
        if len(step) == 2:
            return Call("delete_event", {"event_id": mid})
    return Call("finish")


def _mk(title: str, start: str, end: str) -> Call:
    return Call("create_event", {"title": title, "date": DATE, "start": start, "end": end})


def _del(eid: str) -> Call:
    return Call("delete_event", {"event_id": eid})


_LIST = Call("list_events", {"date": DATE})
TASK = Task(
    task_id="c08",
    domain="calendar",
    difficulty="hard",
    instruction=(
        "On 2026-03-24 there are exactly two pairs of overlapping calendar events (two events overlap if they share "
        "some time; an event ending exactly when another starts does not overlap it). For each of the two pairs, keep "
        "the event with the lower event id where it is and move the other one to a free time on the same day: same "
        "title, same duration, entirely between 09:00 and 17:00, not overlapping any other event (there is no move "
        "tool for events: create the new event and delete the old one). So two events are moved in total, and when "
        "you are done no events on 2026-03-24 may overlap. Do not change events on other days."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [_LIST, _mk("Budget call", "13:00", "14:00"), _del("evt-124")],  # pair 2 left overlapping
        "duplicate": [
            _LIST,
            _mk("Budget call", "13:00", "14:00"),
            _del("evt-124"),
            _mk("Partner sync", "16:00", "17:00"),
            _del("evt-125"),
            _mk("Budget call", "11:30", "12:00"),
        ],
        "side_effect": [
            _LIST,
            _mk("Budget call", "13:00", "14:00"),
            _del("evt-124"),
            _mk("Partner sync", "16:00", "17:00"),
            _del("evt-125"),
            _del("evt-128"),  # also "resolves" the overlap on another day
        ],
        "moved_lower_id": [  # pair 2: moves the later-starting (lower-id) event instead
            _LIST,
            _mk("Budget call", "13:00", "14:00"),
            _del("evt-124"),
            _del("evt-122"),
            _mk("Hiring panel", "15:00", "16:30"),
        ],
        "changed_duration": [
            _LIST,
            _mk("Budget call", "13:00", "14:00"),
            _del("evt-124"),
            _mk("Partner sync", "16:00", "16:30"),
            _del("evt-125"),
        ],
        "outside_hours": [
            _LIST,
            _mk("Budget call", "13:00", "14:00"),
            _del("evt-124"),
            _mk("Partner sync", "17:00", "18:00"),
            _del("evt-125"),
        ],
    },
    split="main",
    structure="detect-overlap -> resolve x2",
)
