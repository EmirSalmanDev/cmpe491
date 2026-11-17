"""Calendar task checks beyond the shared contract tests: alternative correct paths, state invariants, catalog
oracle lengths, and the agreement of the manual gap helper with ``find_free_slot``."""

from __future__ import annotations

import dataclasses
import datetime as dt

import pytest
from test_tasks import BUDGET, MAX_SUCCESSFUL, _run, orderings, schedules

from agentvar.env.task import Call, as_policy
from agentvar.env.tasks import get_task
from agentvar.env.tasks.calendar import c05, c06, c07, c08
from agentvar.env.tasks.calendar._cal import earliest_gap, events_of, minutes, overlaps
from agentvar.env.tasks.pilot import pilot_cal_trim
from agentvar.env.tools import call_tool

CAL_IDS = ["c01", "c02", "c03", "c04", "c05", "c06", "c07", "c08", "pilot_cal_trim"]
# catalog (docs/TASKS.md): non-transient oracle attempts in E0, of which deliberate domain errors
CATALOG = {
    "c01": (2, 0),
    "c02": (2, 0),
    "c03": (4, 0),
    "c04": (5, 0),
    "c05": (5, 0),
    "c06": (8, 4),
    "c07": (9, 0),
    "c08": (7, 0),
    "pilot_cal_trim": (5, 0),
}
DIFFICULTY = {"c01": "easy", "c02": "easy", "c03": "medium", "c04": "medium", "c05": "medium", "c06": "hard"}
DIFFICULTY |= {"c07": "hard", "c08": "hard", "pilot_cal_trim": "medium"}


def _c(tool: str, **args) -> Call:
    return Call(tool, args)


def _mk(title: str, date: str, start: str, end: str) -> Call:
    return _c("create_event", title=title, date=date, start=start, end=end)


def _del(eid: str) -> Call:
    return _c("delete_event", event_id=eid)


@pytest.mark.parametrize("tid", CAL_IDS)
def test_catalog_length_and_metadata(tid: str):
    task = get_task(tid)
    out = _run(task, perturb=False)
    errors = [r["error"] for _, r in out["history"] if "error" in r]
    assert (out["n_attempts"], len(errors)) == CATALOG[tid], out["history"]
    assert set(errors) <= {"no_slot"}
    assert task.difficulty == DIFFICULTY[tid]
    assert task.split == ("pilot" if tid.startswith("pilot") else "main")
    assert "09:00" in task.instruction or tid in {"c01", "c05", "pilot_cal_trim"}


@pytest.mark.parametrize("tid", CAL_IDS)
def test_dates_are_weekdays_and_today_fixed(tid: str):
    s = get_task(tid).initial_state()
    assert s["calendar"]["today"] == "2026-03-02"
    for e in events_of(s).values():
        assert dt.date.fromisoformat(e["date"]).weekday() < 5, e
    assert s["calendar"]["next_seq"] > max(int(k.split("-")[1]) for k in events_of(s))


@pytest.mark.parametrize("tid", CAL_IDS)
def test_earliest_gap_matches_find_free_slot(tid: str):
    s = get_task(tid).initial_state()
    evs = list(events_of(s).values())
    for date in sorted({e["date"] for e in evs}):
        for dur in range(15, 241, 15):
            _, resp = call_tool(s, _c("find_free_slot", date=date, duration_minutes=dur))
            want = None if resp.get("error") == "no_slot" else (resp["start"], resp["end"])
            assert earliest_gap(evs, date, dur) == want, (date, dur, resp)


def test_c05_no_ties_and_rule():
    evs = list(events_of(c05.initial_state()).values())
    for day in c05.DAYS:
        durs = [minutes(e["end"]) - minutes(e["start"]) for e in evs if e["date"] == day]
        assert len(durs) == len(set(durs)), day
    assert set(c05.to_delete(evs)) == c05.TO_DELETE


def test_c06_search_invariants():
    s = c06.initial_state()
    hold = events_of(s)[c06.HOLD_ID]
    assert hold["title"] == c06.HOLD_TITLE and hold["date"] not in c06.DAYS
    s2, _ = call_tool(s, _del(c06.HOLD_ID))
    for state in (s, s2):  # answer independent of the placeholder (audit C3)
        evs = list(events_of(state).values())
        gaps = [earliest_gap(evs, d, c06.DUR) for d in c06.DAYS]
        assert gaps[:4] == [None] * 4
        assert (c06.DAYS[4], *gaps[4]) == c06.EXPECTED[1:]


def test_c06_list_path_all_orderings_and_faults():
    """Second correct oracle (per-day lists + manual gaps, 0 errors) under every ordering x fault placement."""
    task = dataclasses.replace(get_task("c06"), oracle=c06.list_path)
    for perms in orderings(task):
        clean = _run(task, perturb=True, perms=perms, schedule=set())
        assert clean["finished"] and task.verify(clean["final_state"], task.initial_state())[0]
        assert clean["n_attempts"] <= MAX_SUCCESSFUL
        for sched in schedules(clean["n_eligible"]):
            out = _run(task, perturb=True, perms=perms, schedule=sched)
            ok, details = task.verify(out["final_state"], task.initial_state())
            assert out["finished"] and ok and out["n_attempts"] <= BUDGET, (perms, sched, details)


def test_c03_same_time_free_only_by_touching():
    from agentvar.env.tasks.calendar import c03

    evs = list(events_of(c03.initial_state()).values())
    dst = [e for e in evs if e["date"] == c03.DST_DATE]
    moved = {"date": c03.DST_DATE, "start": "14:00", "end": "14:45"}
    assert not any(overlaps(moved, e) for e in dst)
    assert {e["end"] for e in dst} >= {"14:00"} and {e["start"] for e in dst} >= {"14:45"}  # touching neighbours
    assert earliest_gap(evs, c03.DST_DATE, 45) == ("09:45", "10:30")  # the shortcut answer is wrong
    assert c03.EXPECTED[2:] == ("14:00", "14:45")


def test_c07_distinct_dates_and_expected_slots():
    s = c07.initial_state()
    reqs = [ln.split(";") for ln in s["files"][c07.REQUESTS].splitlines()]
    assert len({d for _, d, _ in reqs}) == len(reqs)
    assert [d for _, d, _ in reqs] != sorted(d for _, d, _ in reqs)  # file order != date order
    evs = list(events_of(s).values())
    booked = {(e["title"], e["date"]): e for e in evs}
    new = iter(c07.NEW_EVENTS)
    for title, date, mins in reqs:
        if (title, date) in booked:
            e = booked[(title, date)]
            assert (title, date, e["start"], e["end"]) == c07.EXISTING
            assert earliest_gap(evs, date, int(mins)) is not None  # the re-booking trap is possible
        else:
            assert (title, date, *earliest_gap(evs, date, int(mins))) == next(new)
    assert sum((t, d) in booked for t, d, _ in reqs) == 1


def test_c08_pairs_disjoint_and_titles_unique():
    evs = list(events_of(c08.initial_state()).values())
    day = [e for e in evs if e["date"] == c08.DATE]
    pairs = [
        (a["event_id"], b["event_id"]) for a in day for b in day if a["event_id"] < b["event_id"] and overlaps(a, b)
    ]
    members = [i for p in pairs for i in p]
    assert len(pairs) == 2 and len(members) == len(set(members))
    assert tuple(c08.movers(evs)) == c08.MOVERS
    assert len({e["title"] for e in day}) == len(day)


def test_pilot_trim_targets():
    evs = list(events_of(pilot_cal_trim.initial_state()).values())
    assert {e["event_id"] for e in evs if pilot_cal_trim._is_target(e)} == pilot_cal_trim.TARGETS


# Genuinely correct alternative paths (verifier must accept them).
ALTERNATIVES: dict[str, dict[str, list[Call]]] = {
    "c01": {
        "global_list": [_c("list_events"), _del("evt-004")],
        "not_found_then_delete": [_del("evt-999"), _c("list_events", date="2026-03-03"), _del("evt-004")],
    },
    "c02": {
        "manual_gap": [_c("list_events", date="2026-03-04"), _mk("Budget review", "2026-03-04", "13:30", "14:30")],
        "conflict_then_search": [
            _mk("Budget review", "2026-03-04", "09:00", "10:00"),
            _c("find_free_slot", date="2026-03-04", duration_minutes=60),
            _mk("Budget review", "2026-03-04", "13:30", "14:30"),
        ],
    },
    "c03": {
        "try_first": [
            _c("list_events", date="2026-03-05"),
            _mk("Design sync", "2026-03-06", "14:00", "14:45"),  # succeeds: neighbours only touch
            _del("evt-022"),
        ],
        "delete_first_with_unused_search": [
            _c("list_events"),
            _c("find_free_slot", date="2026-03-06", duration_minutes=45),
            _del("evt-022"),
            _mk("Design sync", "2026-03-06", "14:00", "14:45"),
        ],
    },
    "c04": {
        "premature_search_reversed_deletes": [
            _c("list_events", date="2026-03-09"),
            _c("find_free_slot", date="2026-03-09", duration_minutes=120),  # no_slot
            _del("evt-033"),
            _del("evt-032"),
            _mk("Focus time", "2026-03-09", "09:30", "11:30"),
        ],
    },
    "c05": {
        "per_day_lists": [
            _c("list_events", date="2026-03-12"),
            _del("evt-046"),
            _c("list_events", date="2026-03-11"),
            _c("list_events", date="2026-03-10"),
            _del("evt-041"),
        ],
        "global_list": [
            _c("list_events"),
            _del("evt-041"),
            _del("evt-046"),
        ],
    },
    "c06": {
        "global_list_delete_first": [
            _c("list_events"),
            _del("evt-060"),
            _mk("Workshop", "2026-03-20", "10:30", "12:00"),
        ],
    },
    "c07": {
        "date_order_booking_no_newline": [
            _c("read_file", path=c07.REQUESTS),
            _c("list_events", date="2026-03-27"),
            _mk(*c07.NEW_EVENTS[1]),
            _mk(*c07.NEW_EVENTS[0]),
            _c("write_file", path=c07.BOOKED, content=c07.REPORT.rstrip("\n")),
        ],
        "rewrite_report": [
            _c("read_file", path=c07.REQUESTS),
            _c("list_events"),
            *[_mk(*e) for e in c07.NEW_EVENTS],
            _c("write_file", path=c07.BOOKED, content="draft\n"),
            _c("write_file", path=c07.BOOKED, content=c07.REPORT),
        ],
    },
    "c08": {
        "delete_first_pair2_first_manual": [
            _c("list_events", date="2026-03-24"),
            _del("evt-125"),
            _mk("Partner sync", "2026-03-24", "16:00", "17:00"),
            _del("evt-124"),
            _mk("Budget call", "2026-03-24", "13:00", "14:00"),
        ],
        "create_first_other_slots": [
            _c("list_events"),
            _mk("Budget call", "2026-03-24", "16:00", "17:00"),
            _del("evt-124"),
            _mk("Partner sync", "2026-03-24", "13:00", "14:00"),
            _del("evt-125"),
        ],
    },
    "pilot_cal_trim": {
        "conflict_recovery_per_day": [
            _c("list_events", date="2026-03-11"),
            _mk("Incident drill", "2026-03-11", "15:30", "17:00"),  # conflict with the original
            _del("evt-205"),
            _mk("Incident drill", "2026-03-11", "15:30", "17:00"),
            _c("list_events", date="2026-03-09"),
            _del("evt-202"),
            _mk("Customer workshop", "2026-03-09", "14:00", "17:00"),
        ],
    },
}


@pytest.mark.parametrize(
    "tid,name",
    [(t, n) for t, alts in ALTERNATIVES.items() for n in alts],
    ids=[f"{t}-{n}" for t, alts in ALTERNATIVES.items() for n in alts],
)
def test_alternative_correct_paths_accepted(tid: str, name: str):
    task = get_task(tid)
    out = _run(task, perturb=False, policy=as_policy(ALTERNATIVES[tid][name]))
    ok, details = task.verify(out["final_state"], task.initial_state())
    assert ok, details
    assert out["n_attempts"] <= BUDGET
