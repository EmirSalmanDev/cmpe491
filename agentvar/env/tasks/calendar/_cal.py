"""Shared helpers for the calendar tasks (c01-c08, pilot_cal_trim). Private module: never registered as a task.

Verification is by event *content* for created events (new ids come from ``calendar.next_seq`` and depend on the
path, e.g. on how many events were created before) and by *id* for events that must stay untouched.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import ObsEntry, State
from agentvar.env.tasks._verify import Path, unexpected_changes

TODAY = "2026-03-02"
DAY_START = 9 * 60
DAY_END = 17 * 60
CAL_ALLOWED: frozenset[Path] = frozenset({("calendar", "events"), ("calendar", "next_seq")})

EventSpec = tuple[str, str, str, str, str]  # (event_id, title, date, start, end)
Content = tuple[str, str, str, str]  # (title, date, start, end)


def make_state(events: list[EventSpec], files: dict[str, str] | None = None) -> State:
    """Fresh state with explicit event ids; ``next_seq`` continues after the highest id."""
    evs = {eid: {"event_id": eid, "title": t, "date": d, "start": s, "end": e} for eid, t, d, s, e in events}
    seq = max(int(eid.split("-")[1]) for eid in evs) + 1
    return {
        "files": dict(files or {}),
        "inventory": {"orders": {}, "stock": {}},
        "calendar": {"today": TODAY, "next_seq": seq, "events": evs},
    }


def minutes(t: str) -> int:
    return int(t[:2]) * 60 + int(t[3:])


def hhmm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def overlaps(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Same date and sharing time (touching end-to-start is not an overlap)."""
    return (
        a["date"] == b["date"] and minutes(a["start"]) < minutes(b["end"]) and minutes(b["start"]) < minutes(a["end"])
    )


def earliest_gap(events: list[dict[str, Any]], date: str, dur: int) -> tuple[str, str] | None:
    """Earliest free [start, start+dur) on ``date`` inside 09:00-17:00 (manual gap computation from a listing).

    The earliest feasible start is always 09:00 or the end of some event, so only those candidates are checked.
    Independent of ``tools._find_free_slot`` on purpose (tests assert both agree).
    """
    busy = [(minutes(e["start"]), minutes(e["end"])) for e in events if e["date"] == date]
    for s in sorted({DAY_START} | {b for _, b in busy if b >= DAY_START}):
        if s + dur > DAY_END:
            break
        if all(not (s < be and bs < s + dur) for bs, be in busy):
            return hhmm(s), hhmm(s + dur)
    return None


def done(history: list[ObsEntry]) -> list[ObsEntry]:
    """History without transient faults (the oracle retries the same call after a fault)."""
    return [(c, r) for c, r in history if r.get("error") != "transient"]


def events_of(state: State) -> dict[str, dict[str, Any]]:
    return state.get("calendar", {}).get("events", {})


def content(e: dict[str, Any]) -> Content:
    return (e["title"], e["date"], e["start"], e["end"])


def event_changes(initial: State, final: State) -> tuple[list[str], list[str], list[dict[str, Any]]]:
    """(removed ids, modified ids, added events) of final relative to initial."""
    e0, e1 = events_of(initial), events_of(final)
    removed = sorted(k for k in e0 if k not in e1)
    modified = sorted(k for k in e0 if k in e1 and e0[k] != e1[k])
    added = [e1[k] for k in sorted(e1) if k not in e0]
    return removed, modified, added


def check_calendar(
    final: State,
    initial: State,
    *,
    removed: set[str],
    added: list[Content],
    extra_allowed: frozenset[Path] = frozenset(),
) -> tuple[bool, dict[str, Any]]:
    """Exactly the ``removed`` ids gone, every other initial event untouched (same id, same fields), and the new
    events (any ids) equal to ``added`` as a multiset of contents; nothing outside the calendar events/next_seq
    (plus ``extra_allowed``) changed."""
    rem, mod, add = event_changes(initial, final)
    got = sorted(content(e) for e in add)
    want = sorted(added)
    extra = unexpected_changes(initial, final, set(CAL_ALLOWED | extra_allowed))
    details: dict[str, Any] = {
        "removed": rem,
        "expected_removed": sorted(removed),
        "modified": mod,
        "added": [list(c) for c in got],
        "expected_added": [list(c) for c in want],
        "unexpected_changes": extra,
    }
    ok = set(rem) == removed and not mod and got == want and not extra
    return ok, details
