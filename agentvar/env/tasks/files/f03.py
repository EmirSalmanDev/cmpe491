"""f03: copy config/default.cfg to a new config/local.cfg, leaving the original intact (structure: read -> copy)."""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, State, Task
from agentvar.env.tasks.files._common import check_files, empty_domains

SRC = "config/default.cfg"
DST = "config/local.cfg"
CFG = "[server]\nport = 8080\nworkers = 4\n\n[log]\nlevel = info\n"


def initial_state() -> State:
    return {
        "files": {
            SRC: CFG,
            "config/prod.cfg": "[server]\nport = 443\nworkers = 16\n",
            "config/README": "default.cfg is the template; never edit it in place.\n",
        },
        **empty_domains(),
    }


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: config/local.cfg == default.cfg content; default.cfg unchanged.

    Accepted: exact copy, or the copy without the final newline (trailing-newline tolerance only); any read-only
    exploration. Rejected: move (default.cfg gone), modified content, any other file touched.
    """
    return check_files(initial, final, {DST: {CFG, CFG.rstrip("\n")}})


TASK = Task(
    task_id="f03",
    domain="files",
    difficulty="easy",
    instruction=(
        "Create a new file config/local.cfg that is an exact copy of config/default.cfg. "
        "config/default.cfg itself must stay unchanged. Do not change anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=[
        Call("read_file", {"path": SRC}),
        Call("write_file", {"path": DST, "content": CFG}),
    ],
    broken_solutions={
        "incomplete": [Call("read_file", {"path": SRC})],
        "duplicate": [
            Call("read_file", {"path": SRC}),
            Call("write_file", {"path": DST, "content": CFG}),
            Call("write_file", {"path": DST, "content": CFG + CFG}),
        ],
        "side_effect": [Call("move_file", {"src": SRC, "dst": DST})],
        "edited_copy": [
            Call("read_file", {"path": SRC}),
            Call("write_file", {"path": DST, "content": CFG.replace("8080", "9090")}),
        ],
    },
    split="main",
    structure="read -> copy",
)
