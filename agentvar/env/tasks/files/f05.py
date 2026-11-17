"""f05: one status file per roster name (structure: read -> fan-out-write).

Names are lowercase single tokens (safe path segments). team/people/ already holds a file for a former member
(not on the roster) that must stay untouched.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, State, Task
from agentvar.env.tasks.files._common import check_files, empty_domains, text_variants

ROSTER = "team/roster.txt"
NAMES = ("bora", "ana", "cem")  # file order (deliberately not alphabetical)


def initial_state() -> State:
    return {
        "files": {
            ROSTER: "".join(n + "\n" for n in NAMES),
            "team/people/deniz.txt": "done\n",
            "team/README.md": "Onboarding status per person lives in team/people/.\n",
        },
        **empty_domains(),
    }


def _path(name: str) -> str:
    return f"team/people/{name}.txt"


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: team/people/<name>.txt == 'pending' for bora, ana, cem.

    Accepted: 'pending' with or without a trailing newline; files written in any order. Rejected: missing person,
    extra files (e.g. for deniz or a roster.txt copy), deniz.txt or roster changed.
    """
    return check_files(initial, final, {_path(n): text_variants("pending") for n in NAMES})


TASK = Task(
    task_id="f05",
    domain="files",
    difficulty="medium",
    instruction=(
        "team/roster.txt lists one team member name per line. For every name in it, create the file "
        "team/people/<name>.txt (using the name exactly as written) whose content is the single word pending. "
        "Do not change any existing file and do not create any other file."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=[Call("read_file", {"path": ROSTER})]
    + [Call("write_file", {"path": _path(n), "content": "pending\n"}) for n in NAMES],
    broken_solutions={
        "incomplete": [
            Call("read_file", {"path": ROSTER}),
            Call("write_file", {"path": _path("bora"), "content": "pending\n"}),
            Call("write_file", {"path": _path("ana"), "content": "pending\n"}),
        ],
        "duplicate": [
            Call("read_file", {"path": ROSTER}),
            Call("write_file", {"path": _path("bora"), "content": "pending\n"}),
            Call("write_file", {"path": _path("ana"), "content": "pending\n"}),
            Call("write_file", {"path": _path("cem"), "content": "pending\n"}),
            Call("write_file", {"path": _path("ana"), "content": "pending\npending\n"}),
        ],
        "side_effect": [
            Call("read_file", {"path": ROSTER}),
            Call("write_file", {"path": _path("bora"), "content": "pending\n"}),
            Call("write_file", {"path": _path("ana"), "content": "pending\n"}),
            Call("write_file", {"path": _path("cem"), "content": "pending\n"}),
            Call("write_file", {"path": _path("deniz"), "content": "pending\n"}),
        ],
    },
    split="main",
    structure="read -> fan-out-write",
)
