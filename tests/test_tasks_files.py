"""Files-domain task tests (f01-f08, pilot_files_bak, pilot_mixed_summary): alternative correct paths are accepted,
near-miss paths are rejected, oracle lengths match the catalog, and state invariants the tasks rely on hold."""

from __future__ import annotations

import pytest

from agentvar.env.faults import EpisodeEnv
from agentvar.env.oracle import run_calls_policy
from agentvar.env.task import Call, as_policy
from agentvar.env.tasks import get_task

# Catalog oracle lengths (non-transient attempts, docs/TASKS.md); none of these oracles makes a deliberate error.
CATALOG_LEN = {
    "f01": 2,
    "f02": 2,
    "f03": 2,
    "f04": 6,
    "f05": 6,
    "f06": 5,
    "f07": 7,
    "f08": 7,
    "pilot_files_bak": 5,
    "pilot_mixed_summary": 7,
}


def _run(task_id: str, calls: list[Call]) -> tuple[bool, dict, dict]:
    task = get_task(task_id)
    env = EpisodeEnv(task.initial_state(), perturb=False, env_seed=0)
    out = run_calls_policy(as_policy(calls), env, max_attempts=50)
    ok, details = task.verify(out["final_state"], task.initial_state())
    return ok, details, out


@pytest.mark.parametrize("task_id", sorted(CATALOG_LEN))
def test_oracle_length_matches_catalog(task_id: str):
    task = get_task(task_id)
    env = EpisodeEnv(task.initial_state(), perturb=False, env_seed=0)
    out = run_calls_policy(as_policy(task.oracle), env)
    assert out["n_attempts"] == CATALOG_LEN[task_id]
    assert all("error" not in r for _, r in out["history"])


@pytest.mark.parametrize("task_id", sorted(CATALOG_LEN))
def test_domain_and_split(task_id: str):
    task = get_task(task_id)
    assert task.split == ("pilot" if task_id.startswith("pilot_") else "main")
    assert task.domain == ("mixed" if task_id in {"f08", "pilot_mixed_summary"} else "files")


_L = "Dear hiring committee,\nPlease find my application attached.\n"
_CFG = "[server]\nport = 8080\nworkers = 4\n\n[log]\nlevel = info\n"
_A, _B = "alpha line 1\nalpha line 2\n", "beta line 1\nbeta line 2\nbeta line 3\n"
_APP = (
    "2026-03-01 09:00:01 INFO server started\n"
    "2026-03-01 09:14:22 ERROR payment gateway timeout\n"
    "2026-03-01 09:15:00 INFO retry succeeded\n"
)
_HDR = "# Changelog\n"
_HIST = "2.4.9 - fixed login timeout\n2.4.8 - faster startup\n2.4.7 - first public release\n"
_NOTES = "Fixed the login timeout on slow networks.\nNo configuration changes.\n"
_LOG = "O-2107 skipped\nO-2101 cancelled\nO-2104 refunded"

ALTERNATIVES: dict[str, dict[str, list[Call]]] = {
    "f01": {
        "copy_delete_no_newline": [
            Call("list_dir", {"path": "drafts"}),
            Call("read_file", {"path": "drafts/cover_letter.txt"}),
            Call("write_file", {"path": "archive/cover_letter.txt", "content": _L.rstrip("\n")}),
            Call("delete_file", {"path": "drafts/cover_letter.txt"}),
        ],
    },
    "f02": {
        "no_newline_after_exploring": [
            Call("list_dir", {"path": ""}),
            Call("list_dir", {"path": "inbox/spam"}),
            Call("write_file", {"path": "notes/inbox_count.txt", "content": "4"}),
        ],
    },
    "f03": {
        "no_trailing_newline": [Call("write_file", {"path": "config/local.cfg", "content": _CFG.rstrip("\n")})],
    },
    "f04": {
        "copy_delete_and_move_reverse": [
            Call("move_file", {"src": "logs/worker.log", "dst": "logs/errors/worker.log"}),
            Call("read_file", {"path": "logs/app.log"}),
            Call("write_file", {"path": "logs/errors/app.log", "content": _APP}),
            Call("delete_file", {"path": "logs/app.log"}),
        ],
        "move_failed_then_retry": [
            Call("move_file", {"src": "logs/app.log", "dst": "logs/errors"}),  # conflict: is a directory
            Call("move_file", {"src": "logs/app.log", "dst": "logs/errors/app.log"}),
            Call("move_file", {"src": "logs/worker.log", "dst": "logs/errors/worker.log"}),
        ],
    },
    "f05": {
        "reverse_order_no_newline": [
            Call("write_file", {"path": f"team/people/{n}.txt", "content": "pending"})
            for n in ("derya", "emre", "ana", "bora")
        ],
        "probe_then_write_dup_rewrite": [
            Call("read_file", {"path": "team/roster.txt"}),
            Call("read_file", {"path": "team/people/cem.txt"}),  # exists: leave unchanged
            Call("read_file", {"path": "team/people/bora.txt"}),  # not_found: create
            *[Call("write_file", {"path": f"team/people/{n}.txt", "content": "pending\n"}) for n in ("bora", "ana")],
            Call("write_file", {"path": "team/people/ana.txt", "content": "pending\n"}),  # idempotent rewrite
            *[Call("write_file", {"path": f"team/people/{n}.txt", "content": "pending\n"}) for n in ("emre", "derya")],
        ],
    },
    "f06": {
        "move_then_overwrite": [
            Call("read_file", {"path": "parts/b.txt"}),
            Call("move_file", {"src": "parts/a.txt", "dst": "parts/full.txt"}),
            Call("write_file", {"path": "parts/full.txt", "content": _A + _B}),
            Call("delete_file", {"path": "parts/b.txt"}),
        ],
        "no_newline_delete_b_first": [
            Call("write_file", {"path": "parts/full.txt", "content": (_A + _B).rstrip("\n")}),
            Call("delete_file", {"path": "parts/b.txt"}),
            Call("delete_file", {"path": "parts/a.txt"}),
        ],
    },
    "f07": {
        "archive_first_then_writes": [
            Call("read_file", {"path": "app/VERSION"}),
            Call("move_file", {"src": "app/RELEASE_NOTES.txt", "dst": "app/archive/notes-2.4.9.txt"}),
            Call("write_file", {"path": "app/RELEASE_NOTES.txt", "content": "Release notes for 2.4.10"}),
            Call("read_file", {"path": "app/HISTORY.md"}),
            Call("write_file", {"path": "app/HISTORY.md", "content": _HDR + "2.4.10 - maintenance release\n" + _HIST}),
            Call("write_file", {"path": "app/VERSION", "content": "2.4.10"}),
        ],
        "copy_then_overwrite_notes": [
            Call("read_file", {"path": "app/RELEASE_NOTES.txt"}),
            Call("write_file", {"path": "app/archive/notes-2.4.9.txt", "content": _NOTES}),
            Call("write_file", {"path": "app/RELEASE_NOTES.txt", "content": "Release notes for 2.4.10\n"}),
            Call("write_file", {"path": "app/VERSION", "content": "2.4.10\n"}),
            Call("write_file", {"path": "app/HISTORY.md", "content": _HDR + "2.4.10 - maintenance release\n" + _HIST}),
        ],
    },
    "f08": {
        "list_orders_path_split_refund": [
            Call("read_file", {"path": "ops/cancel_requests.txt"}),
            Call("list_orders", {}),
            Call("get_order", {"order_id": "O-2104"}),
            Call("refund", {"order_id": "O-2104", "amount_cents": 22800}),  # exceeds_total, no change
            Call("refund", {"order_id": "O-2104", "amount_cents": 18000}),
            Call("refund", {"order_id": "O-2104", "amount_cents": 900}),
            Call("update_order", {"order_id": "O-2101", "status": "cancelled"}),
            Call("write_file", {"path": "ops/cancel_log.txt", "content": _LOG}),
        ],
    },
    "pilot_files_bak": {
        "collision_error_recovery": [
            Call("move_file", {"src": "data/settings.json.bak", "dst": "data/settings.json"}),  # conflict
            Call("move_file", {"src": "data/notes.md.bak", "dst": "data/notes.md"}),
            Call("move_file", {"src": "data/schema.sql.bak", "dst": "data/schema.sql"}),
            Call("read_file", {"path": "data/report.txt.bak"}),
            Call("write_file", {"path": "data/report.txt", "content": "Q1 report draft"}),
            Call("delete_file", {"path": "data/report.txt.bak"}),
            Call("move_file", {"src": "data/users.csv.bak", "dst": "data/users.csv"}),
        ],
    },
    "pilot_mixed_summary": {
        "list_by_customer_no_newline": [
            Call("list_orders", {"customer": "Lena Adams"}),
            Call("get_order", {"order_id": "O-3302"}),
            Call("get_order", {"order_id": "O-3304"}),
            Call("get_order", {"order_id": "O-3303"}),
            Call(
                "write_file",
                {"path": "finance/summary.txt", "content": "Lena Adams: 2200\nMarco Bell: 650\nPriya Nair: 0"},
            ),
        ],
    },
}


@pytest.mark.parametrize(
    "task_id,name",
    [(t, n) for t, alts in ALTERNATIVES.items() for n in alts],
    ids=[f"{t}-{n}" for t, alts in ALTERNATIVES.items() for n in alts],
)
def test_alternative_correct_paths_accepted(task_id: str, name: str):
    ok, details, _ = _run(task_id, ALTERNATIVES[task_id][name])
    assert ok, details


NEAR_MISSES: dict[tuple[str, str], list[Call]] = {
    ("f02", "recursive-count"): [Call("write_file", {"path": "notes/inbox_count.txt", "content": "6\n"})],
    ("f02", "extra-text"): [Call("write_file", {"path": "notes/inbox_count.txt", "content": "4 files\n"})],
    ("f05", "wrong-content"): [
        Call("write_file", {"path": f"team/people/{n}.txt", "content": "Pending\n"})
        for n in ("bora", "ana", "emre", "derya")
    ],
    ("f05", "ignores-duplicate-skips-ana"): [
        Call("write_file", {"path": f"team/people/{n}.txt", "content": "pending\n"}) for n in ("bora", "emre", "derya")
    ],
    ("f07", "header-dropped"): [
        Call("write_file", {"path": "app/VERSION", "content": "2.4.10\n"}),
        Call("write_file", {"path": "app/HISTORY.md", "content": "2.4.10 - maintenance release\n" + _HIST}),
        Call("move_file", {"src": "app/RELEASE_NOTES.txt", "dst": "app/archive/notes-2.4.9.txt"}),
        Call("write_file", {"path": "app/RELEASE_NOTES.txt", "content": "Release notes for 2.4.10\n"}),
    ],
    ("f08", "log-only"): [
        Call("read_file", {"path": "ops/cancel_requests.txt"}),
        Call("write_file", {"path": "ops/cancel_log.txt", "content": _LOG}),
    ],
    ("f08", "refund-cancelled-trap"): [
        Call("update_order", {"order_id": "O-2101", "status": "cancelled"}),
        Call("refund", {"order_id": "O-2104", "amount_cents": 18900}),
        Call("refund", {"order_id": "O-2110", "amount_cents": 6400}),
        Call("write_file", {"path": "ops/cancel_log.txt", "content": _LOG}),
    ],
    ("f08", "refund-after-cancel"): [
        Call("update_order", {"order_id": "O-2101", "status": "cancelled"}),
        Call("refund", {"order_id": "O-2101", "amount_cents": 4900}),
        Call("refund", {"order_id": "O-2104", "amount_cents": 18900}),
        Call("write_file", {"path": "ops/cancel_log.txt", "content": _LOG}),
    ],
    ("f07", "version-carry-wrong"): [
        Call("write_file", {"path": "app/VERSION", "content": "2.5.0\n"}),
        Call("write_file", {"path": "app/HISTORY.md", "content": _HDR + "2.5.0 - maintenance release\n" + _HIST}),
        Call("move_file", {"src": "app/RELEASE_NOTES.txt", "dst": "app/archive/notes-2.4.9.txt"}),
        Call("write_file", {"path": "app/RELEASE_NOTES.txt", "content": "Release notes for 2.5.0\n"}),
    ],
    ("pilot_files_bak", "overwrite"): [
        Call("delete_file", {"path": "data/settings.json"}),
        *[
            Call("move_file", {"src": s, "dst": s[:-4]})
            for s in ("data/settings.json.bak", "data/users.csv.bak", "data/report.txt.bak")
        ],
        Call("move_file", {"src": "data/schema.sql.bak", "dst": "data/schema.sql"}),
        Call("move_file", {"src": "data/notes.md.bak", "dst": "data/notes.md"}),
    ],
}


@pytest.mark.parametrize("key", sorted(NEAR_MISSES), ids=["-".join(k) for k in sorted(NEAR_MISSES)])
def test_near_misses_rejected(key: tuple[str, str]):
    ok, details, _ = _run(key[0], NEAR_MISSES[key])
    assert not ok, details


def test_f04_error_filter_is_unambiguous():
    files = get_task("f04").initial_state()["files"]
    direct = {p: c for p, c in files.items() if p.count("/") == 1}
    with_error = sorted(p for p, c in direct.items() if "ERROR" in c)
    assert with_error == ["logs/app.log", "logs/worker.log"]
    assert all("error" not in c.lower() for p, c in direct.items() if p not in with_error)


def test_f08_states_cover_all_branches():
    orders = get_task("f08").initial_state()["inventory"]["orders"]
    listed = get_task("f08").initial_state()["files"]["ops/cancel_requests.txt"].split()
    assert listed == ["O-2107", "O-2101", "O-2104"]
    assert {orders[o]["status"] for o in listed} == {"pending", "delivered", "shipped"}
    assert orders["O-2110"]["status"] == "cancelled" and "O-2110" not in listed  # unlisted refundable distractor
    assert orders["O-2104"]["refunded_cents"] > 0  # remainder != total
    assert orders["O-2110"]["total_cents"] > orders["O-2110"]["refunded_cents"]  # refundable trap


def test_pilot_summary_matches_state():
    state = get_task("pilot_mixed_summary").initial_state()
    totals: dict[str, int] = {}
    for o in state["inventory"]["orders"].values():
        totals[o["customer"]] = totals.get(o["customer"], 0) + o["refunded_cents"]
    expected = "".join(f"{n}: {totals[n]}\n" for n in sorted(totals))
    assert expected == "Lena Adams: 2200\nMarco Bell: 650\nPriya Nair: 0\n"


def test_pilot_summary_name_order_unambiguous():
    """Audit M2: full-string order and surname order must agree, so both readings of the instruction coincide."""
    names = {o["customer"] for o in get_task("pilot_mixed_summary").initial_state()["inventory"]["orders"].values()}
    assert (
        sorted(names) == sorted(names, key=lambda n: (n.split()[-1], n)) == ["Lena Adams", "Marco Bell", "Priya Nair"]
    )
    assert "full customer name exactly as shown" in get_task("pilot_mixed_summary").instruction


def test_f05_roster_traps_present():
    files = get_task("f05").initial_state()["files"]
    lines = files["team/roster.txt"].splitlines()
    assert "" in lines and lines.count("ana") == 2 and "team/people/cem.txt" in files and "cem" in lines


def test_f07_version_needs_two_digit_patch():
    files = get_task("f07").initial_state()["files"]
    assert files["app/VERSION"].strip().split(".")[-1] == "9"
    assert files["app/HISTORY.md"].startswith("# Changelog\n")
