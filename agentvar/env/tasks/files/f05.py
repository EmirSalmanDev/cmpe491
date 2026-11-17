"""f05: one status file per roster person (structure: read -> fan-out-write).

Phase 4 tuning (was at ceiling): the roster now has a blank line, a duplicated name and a person (cem) whose
status file already exists with other content and must not be overwritten; deniz.txt belongs to a former member not
on the roster. Names are lowercase single tokens (safe path segments).
Oracle (policy): read roster + list team/people + one write per new person (bora, ana, emre, derya) = 6 calls.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.files._common import check_files, empty_domains, ok_history, text_variants

ROSTER = "team/roster.txt"
ROSTER_TEXT = "bora\nana\n\ncem\nana\nemre\nderya\n"  # blank line + duplicate 'ana' are deliberate
NEW = ("bora", "ana", "emre", "derya")  # roster people without an existing file, in roster order


def _path(name: str) -> str:
    return f"team/people/{name}.txt"


def initial_state() -> State:
    return {
        "files": {
            ROSTER: ROSTER_TEXT,
            _path("cem"): "done\n",
            _path("deniz"): "done\n",
            "team/README.md": "Onboarding status per person lives in team/people/.\n",
        },
        **empty_domains(),
    }


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: team/people/<name>.txt == 'pending' for bora, ana, emre, derya; cem.txt and deniz.txt unchanged.

    Accepted: 'pending' with or without a trailing newline; files written in any order; writing the same file twice
    with an accepted content (idempotent). Rejected: missing person, cem.txt overwritten, a file for the blank line
    or with a different name, 'pending' written twice into one file, any other file created or changed.
    """
    return check_files(initial, final, {_path(n): text_variants("pending") for n in NEW})


def oracle(history: list[ObsEntry]) -> Call:
    ok = ok_history(history)
    if not ok:
        return Call("read_file", {"path": ROSTER})
    if len(ok) == 1:
        return Call("list_dir", {"path": "team/people"})
    names = list(dict.fromkeys(n.strip() for n in ok[0][1]["content"].splitlines() if n.strip()))
    existing = {it["path"] for it in ok[1][1]["items"]}
    todo = [n for n in names if _path(n) not in existing]
    done = len(ok) - 2
    if done < len(todo):
        return Call("write_file", {"path": _path(todo[done]), "content": "pending\n"})
    return Call("finish")


_READ = [Call("read_file", {"path": ROSTER}), Call("list_dir", {"path": "team/people"})]
_WRITES = [Call("write_file", {"path": _path(n), "content": "pending\n"}) for n in NEW]
TASK = Task(
    task_id="f05",
    domain="files",
    difficulty="medium",
    instruction=(
        "team/roster.txt lists team member names, one per line. Ignore blank lines, and if a name appears more than "
        "once treat it as one person. For every person, make sure the file team/people/<name>.txt exists (using the "
        "name exactly as written): if it does not exist yet, create it with the single word pending as its content; "
        "if it already exists, leave it unchanged. Do not change any other file and do not create any other file."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [*_READ, *_WRITES[:3]],
        "duplicate": [
            *_READ,
            *_WRITES,
            Call("write_file", {"path": _path("ana"), "content": "pending\npending\n"}),  # duplicate roster entry
        ],
        "side_effect": [
            *_READ,
            *_WRITES,
            Call("write_file", {"path": _path("cem"), "content": "pending\n"}),  # overwrites an existing status
        ],
        "blank_line_file": [*_READ, *_WRITES, Call("write_file", {"path": "team/people/.txt", "content": "pending\n"})],
    },
    split="main",
    structure="read -> fan-out-write",
)
