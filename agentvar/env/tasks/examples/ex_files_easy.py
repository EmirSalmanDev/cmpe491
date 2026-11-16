"""ex_files_easy: lookup-then-append on a file (structure: read-lookup -> read -> append-write)."""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, State, Task
from agentvar.env.tasks._verify import unexpected_changes

CHANGELOG = "project/CHANGELOG.txt"
VERSION = "project/VERSION"
OLD_LOG = "release 1.2.0 approved\nrelease 1.2.1 approved\n"
LINE = "release 1.3.0 approved"


def initial_state() -> State:
    return {
        "files": {
            CHANGELOG: OLD_LOG,
            VERSION: "1.3.0\n",
            "project/README.md": "# Demo project\n",
            "project/notes/todo.txt": "- update docs\n",
        },
        "inventory": {"orders": {}, "stock": {}},
        "calendar": {"today": "2026-03-02", "next_seq": 1, "events": {}},
    }


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: CHANGELOG = old content + 'release <VERSION> approved' as a new last line.

    Accepted: the new line with or without a trailing newline (both are a correct append); any read-only exploration;
    any order of the two reads. Rejected: any other file created/modified/deleted, line appended twice, old lines lost.
    """
    content = final.get("files", {}).get(CHANGELOG)
    accepted = {OLD_LOG + LINE + "\n", OLD_LOG + LINE}
    goal = content in accepted
    extra = unexpected_changes(initial, final, {("files", CHANGELOG)})
    return goal and not extra, {"goal": goal, "unexpected_changes": extra}


TASK = Task(
    task_id="ex_files_easy",
    domain="files",
    difficulty="easy",
    instruction=(
        "The file project/VERSION contains the current version number. Append a new last line "
        "'release <version> approved' (with that version number) to project/CHANGELOG.txt, keeping all existing "
        "lines. Do not create, modify or delete any other file."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=[
        Call("read_file", {"path": VERSION}),
        Call("read_file", {"path": CHANGELOG}),
        Call("write_file", {"path": CHANGELOG, "content": OLD_LOG + LINE + "\n"}),
    ],
    broken_solutions={
        "incomplete": [
            Call("read_file", {"path": VERSION}),
            Call("read_file", {"path": CHANGELOG}),
        ],
        "duplicate": [
            Call("read_file", {"path": VERSION}),
            Call("write_file", {"path": CHANGELOG, "content": OLD_LOG + LINE + "\n"}),
            Call("write_file", {"path": CHANGELOG, "content": OLD_LOG + LINE + "\n" + LINE + "\n"}),
        ],
        "side_effect": [
            Call("read_file", {"path": VERSION}),
            Call("read_file", {"path": CHANGELOG}),
            Call("write_file", {"path": CHANGELOG, "content": OLD_LOG + LINE + "\n"}),
            Call("write_file", {"path": "project/CHANGELOG.txt.bak", "content": OLD_LOG}),
        ],
        "overwrite": [
            Call("read_file", {"path": VERSION}),
            Call("write_file", {"path": CHANGELOG, "content": LINE + "\n"}),
        ],
    },
    split="example",
    structure="read-lookup -> read -> append-write",
)
