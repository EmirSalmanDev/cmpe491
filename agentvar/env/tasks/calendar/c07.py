"""c07: read booking requests from a file, book each one unless already booked, and write a report in file order.

Structure: read -> loop(lookup -> branch -> search -> create) -> report (files + calendar). The three requests have
distinct dates (catalog audit M6), so booking order cannot change any slot; the file is not in date order, so the
report must follow the file. Traps: an event starting before 09:00 on 2026-03-26, short gaps (15-30 min) before
the first fitting one, a 'Security review' on 2026-03-24 (same title, other date: not a booking of the request).

Phase 4 tuning (was at ceiling: find_free_slot alone always gave the answer): 'Team photo' already exists on its
requested date (2026-03-27 16:00-16:30). It must not be booked again (the earliest free 30 minutes, 13:10-13:40,
is a trap) and its report line gives the existing time, so each request date has to be looked up.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.calendar._cal import check_calendar, done, make_state

REQUESTS = "schedule/requests.txt"
BOOKED = "schedule/booked.txt"
REQ_TEXT = "Vendor onboarding;2026-03-26;45\nSecurity review;2026-03-25;90\nTeam photo;2026-03-27;30\n"
NEW_EVENTS = [
    ("Vendor onboarding", "2026-03-26", "12:30", "13:15"),
    ("Security review", "2026-03-25", "13:00", "14:30"),
]
EXISTING = ("Team photo", "2026-03-27", "16:00", "16:30")
REPORT_LINES = [f"{t};{d};{s}-{e}" for t, d, s, e in [*NEW_EVENTS, EXISTING]]
REPORT = "\n".join(REPORT_LINES) + "\n"


def initial_state() -> State:
    return make_state(
        [
            ("evt-100", "Security review", "2026-03-24", "13:00", "14:30"),
            ("evt-101", "Standup", "2026-03-25", "09:00", "09:15"),
            ("evt-102", "Design review", "2026-03-25", "09:30", "11:00"),
            ("evt-103", "Lunch", "2026-03-25", "12:00", "13:00"),
            ("evt-104", "Early call", "2026-03-26", "08:00", "09:30"),
            ("evt-105", "Planning", "2026-03-26", "10:00", "11:00"),
            ("evt-106", "Interview", "2026-03-26", "11:30", "12:30"),
            ("evt-107", "Standup", "2026-03-27", "09:00", "09:15"),
            ("evt-108", "Offsite", "2026-03-27", "09:15", "12:00"),
            ("evt-109", "Lunch", "2026-03-27", "12:20", "13:10"),
            ("evt-110", "Customer visit", "2026-03-27", "13:40", "16:00"),
            ("evt-111", "Team photo", "2026-03-27", "16:00", "16:30"),
        ],
        files={
            REQUESTS: REQ_TEXT,
            "schedule/README.txt": "Requests are collected weekly. Format: title;date;minutes\n",
        },
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: the 2 missing events exist (by content; ids irrelevant), 'Team photo' is not booked again, no event
    removed/changed, and schedule/booked.txt is exactly the 3 report lines in file order (existing time for the
    already-booked request).

    Accepted: booking in any order (dates are distinct, slots independent); per-date or global list_events;
    slots via find_free_slot or manual computation; report with or without a trailing newline; writing the report
    more than once if the final content is right; read-only exploration. Rejected: a second 'Team photo', report in
    date order or another format, missing/extra events, changed or deleted requests.txt, any other change.
    """
    ok_cal, details = check_calendar(
        final, initial, removed=set(), added=NEW_EVENTS, extra_allowed=frozenset({("files", BOOKED)})
    )
    report = final.get("files", {}).get(BOOKED)
    ok_report = report in {REPORT, REPORT.rstrip("\n")}
    details["report_ok"] = ok_report
    return ok_cal and ok_report, details


def oracle(history: list[ObsEntry]) -> Call:
    """read -> per request (file order): list that date -> [already there: note its time | find_free_slot -> create]
    -> write report. 9 calls (read, 3 lists, 2 searches, 2 creates, write)."""
    ok = done(history)
    if not ok:
        return Call("read_file", {"path": REQUESTS})
    reqs = [ln.split(";") for ln in ok[0][1]["content"].splitlines() if ln.strip()]
    lines: list[str] = []
    rest = ok[1:]
    for title, date, mins in reqs:
        if not rest:
            return Call("list_events", {"date": date})
        items = rest[0][1]["items"]
        rest = rest[1:]
        existing = next((e for e in items if e["title"] == title and e["date"] == date), None)
        if existing is not None:
            lines.append(f"{title};{date};{existing['start']}-{existing['end']}")
            continue
        if not rest:
            return Call("find_free_slot", {"date": date, "duration_minutes": int(mins)})
        slot = rest[0][1]
        if len(rest) < 2:
            return Call("create_event", {"title": title, "date": date, "start": slot["start"], "end": slot["end"]})
        rest = rest[2:]
        lines.append(f"{title};{date};{slot['start']}-{slot['end']}")
    if not rest:
        return Call("write_file", {"path": BOOKED, "content": "\n".join(lines) + "\n"})
    return Call("finish")


def _create(i: int) -> Call:
    t, d, s, e = NEW_EVENTS[i]
    return Call("create_event", {"title": t, "date": d, "start": s, "end": e})


_READ = Call("read_file", {"path": REQUESTS})
_WRITE = Call("write_file", {"path": BOOKED, "content": REPORT})
_PHOTO_AGAIN = Call("create_event", {"title": "Team photo", "date": "2026-03-27", "start": "13:10", "end": "13:40"})
TASK = Task(
    task_id="c07",
    domain="mixed",
    difficulty="hard",
    instruction=(
        "The file schedule/requests.txt lists meeting requests, one per line, in the form 'title;date;minutes'. "
        "For each request, first check the calendar for that date: if an event with exactly that title already "
        "exists on that date, do not book it again. Otherwise create a calendar event with that title on that date, "
        "lasting that many minutes, in the earliest free slot of that length between 09:00 and 17:00 on that day. "
        "Then write the file schedule/booked.txt with one line per request, in the same order as in requests.txt, "
        "in the form 'title;date;HH:MM-HH:MM' (start and end of the event that now holds the request, whether you "
        "created it or it already existed). Do not change requests.txt, any other file or any existing event."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [_READ, _create(0), _create(1)],  # no report
        "duplicate": [  # books the already-booked request again and reports the new slot
            _READ,
            _create(0),
            _create(1),
            _PHOTO_AGAIN,
            Call(
                "write_file",
                {"path": BOOKED, "content": "\n".join([*REPORT_LINES[:2], "Team photo;2026-03-27;13:10-13:40"])},
            ),
        ],
        "side_effect": [_READ, _create(0), _create(1), _WRITE, Call("delete_file", {"path": REQUESTS})],
        "date_order_report": [
            _READ,
            _create(0),
            _create(1),
            Call("write_file", {"path": BOOKED, "content": "\n".join([REPORT_LINES[i] for i in (1, 0, 2)]) + "\n"}),
        ],
        "duplicate_with_right_report": [_READ, _create(0), _create(1), _PHOTO_AGAIN, _WRITE],
        "not_earliest": [  # consistent report, but a later free slot than the earliest one
            _READ,
            Call(
                "create_event", {"title": "Vendor onboarding", "date": "2026-03-26", "start": "14:00", "end": "14:45"}
            ),
            _create(1),
            Call(
                "write_file",
                {"path": BOOKED, "content": "Vendor onboarding;2026-03-26;14:00-14:45\n" + "\n".join(REPORT_LINES[1:])},
            ),
        ],
    },
    split="main",
    structure="read -> loop(lookup -> branch -> search -> create) -> report",
)
