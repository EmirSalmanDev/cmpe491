"""c07: read booking requests from a file, book each one, and write a report in file order (files + calendar).

Structure: read -> loop(search -> create) -> report. The three requests have distinct dates (catalog audit M6),
so booking order cannot change any slot; the file is not in date order, so the report must follow the file.
Traps: an event starting before 09:00 on 2026-03-26, short gaps (15-30 min) before the first fitting one.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.calendar._cal import check_calendar, done, make_state

REQUESTS = "schedule/requests.txt"
BOOKED = "schedule/booked.txt"
REQ_TEXT = "Vendor onboarding;2026-03-26;45\nSecurity review;2026-03-25;90\nTeam photo;2026-03-27;30\n"
EXPECTED = [
    ("Vendor onboarding", "2026-03-26", "12:30", "13:15"),
    ("Security review", "2026-03-25", "13:00", "14:30"),
    ("Team photo", "2026-03-27", "13:10", "13:40"),
]
REPORT_LINES = [f"{t};{d};{s}-{e}" for t, d, s, e in EXPECTED]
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
        ],
        files={
            REQUESTS: REQ_TEXT,
            "schedule/README.txt": "Requests are collected weekly. Format: title;date;minutes\n",
        },
    )


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: the 3 events exist (by content; ids irrelevant), no event removed/changed, and schedule/booked.txt is
    exactly the 3 report lines in file order.

    Accepted: booking in any order (dates are distinct, slots independent); slots via find_free_slot or manual
    computation; report with or without a trailing newline; writing the report more than once if the final
    content is right; read-only exploration. Rejected: report in date order or another format, missing/extra
    events, changed or deleted requests.txt, any other file or event change.
    """
    ok_cal, details = check_calendar(
        final, initial, removed=set(), added=EXPECTED, extra_allowed=frozenset({("files", BOOKED)})
    )
    report = final.get("files", {}).get(BOOKED)
    ok_report = report in {REPORT, REPORT.rstrip("\n")}
    details["report_ok"] = ok_report
    return ok_cal and ok_report, details


def oracle(history: list[ObsEntry]) -> Call:
    """read -> per request: find_free_slot -> create (file order) -> write report. 8 calls."""
    ok = done(history)
    if not ok:
        return Call("read_file", {"path": REQUESTS})
    reqs = [ln.split(";") for ln in ok[0][1]["content"].splitlines() if ln.strip()]
    finds = [r for c, r in ok if c.tool == "find_free_slot"]
    creates = [c for c, _ in ok if c.tool == "create_event"]
    if len(creates) < len(finds):
        title, date, _ = reqs[len(creates)]
        slot = finds[-1]
        return Call("create_event", {"title": title, "date": date, "start": slot["start"], "end": slot["end"]})
    if len(finds) < len(reqs):
        _, date, mins = reqs[len(finds)]
        return Call("find_free_slot", {"date": date, "duration_minutes": int(mins)})
    if not any(c.tool == "write_file" for c, _ in ok):
        lines = [f"{c.args['title']};{c.args['date']};{c.args['start']}-{c.args['end']}" for c in creates]
        return Call("write_file", {"path": BOOKED, "content": "\n".join(lines) + "\n"})
    return Call("finish")


def _create(i: int) -> Call:
    t, d, s, e = EXPECTED[i]
    return Call("create_event", {"title": t, "date": d, "start": s, "end": e})


_READ = Call("read_file", {"path": REQUESTS})
_WRITE = Call("write_file", {"path": BOOKED, "content": REPORT})
TASK = Task(
    task_id="c07",
    domain="mixed",
    difficulty="hard",
    instruction=(
        "The file schedule/requests.txt lists meeting requests, one per line, in the form 'title;date;minutes'. "
        "For each request, create a calendar event with that title on that date, lasting that many minutes, in the "
        "earliest free slot of that length between 09:00 and 17:00 on that day. Then write the file "
        "schedule/booked.txt with one line per request, in the same order as in requests.txt, in the form "
        "'title;date;HH:MM-HH:MM' (start and end of the booked event). Do not change requests.txt, any other file "
        "or any existing event."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [_READ, _create(0), _create(1), _create(2)],  # no report
        "duplicate": [
            _READ,
            _create(0),
            _create(1),
            _create(2),
            Call("create_event", {"title": "Security review", "date": "2026-03-25", "start": "14:30", "end": "16:00"}),
            _WRITE,
        ],
        "side_effect": [_READ, _create(0), _create(1), _create(2), _WRITE, Call("delete_file", {"path": REQUESTS})],
        "date_order_report": [
            _READ,
            _create(0),
            _create(1),
            _create(2),
            Call("write_file", {"path": BOOKED, "content": "\n".join([REPORT_LINES[i] for i in (1, 0, 2)]) + "\n"}),
        ],
        "not_earliest": [  # consistent report, but a later free slot than the earliest one
            _READ,
            Call(
                "create_event", {"title": "Vendor onboarding", "date": "2026-03-26", "start": "14:00", "end": "14:45"}
            ),
            _create(1),
            _create(2),
            Call(
                "write_file",
                {"path": BOOKED, "content": "Vendor onboarding;2026-03-26;14:00-14:45\n" + "\n".join(REPORT_LINES[1:])},
            ),
        ],
    },
    split="main",
    structure="read -> loop(search -> create) -> report",
)
