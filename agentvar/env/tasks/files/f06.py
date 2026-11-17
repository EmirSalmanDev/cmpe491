"""f06: concatenate two part files into one, then delete the parts (structure: aggregate -> write -> cleanup).

Deleting before writing loses data, so the order of operations matters. parts/notes.md must survive the cleanup.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, State, Task
from agentvar.env.tasks.files._common import check_files, empty_domains, text_variants

A, B, FULL = "parts/a.txt", "parts/b.txt", "parts/full.txt"
A_TXT = "alpha line 1\nalpha line 2\n"
B_TXT = "beta line 1\nbeta line 2\nbeta line 3\n"


def initial_state() -> State:
    return {
        "files": {
            A: A_TXT,
            B: B_TXT,
            "parts/notes.md": "Part files are produced by the export job.\n",
        },
        **empty_domains(),
    }


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: parts/full.txt == a.txt + b.txt (in that order); a.txt and b.txt deleted; notes.md untouched.

    Accepted: full content with or without the final newline; write+delete in either order of the deletes;
    move a.txt -> full.txt then overwrite it with the concatenation (same end state). Rejected: b before a,
    duplicated text, parts not deleted, notes.md deleted/changed, any other file.
    """
    return check_files(initial, final, {FULL: text_variants(A_TXT + B_TXT), A: None, B: None})


TASK = Task(
    task_id="f06",
    domain="files",
    difficulty="medium",
    instruction=(
        "Combine parts/a.txt and parts/b.txt into a new file parts/full.txt whose content is the content of a.txt "
        "followed directly by the content of b.txt. Then delete parts/a.txt and parts/b.txt. "
        "Do not change anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=[
        Call("read_file", {"path": A}),
        Call("read_file", {"path": B}),
        Call("write_file", {"path": FULL, "content": A_TXT + B_TXT}),
        Call("delete_file", {"path": A}),
        Call("delete_file", {"path": B}),
    ],
    broken_solutions={
        "incomplete": [
            Call("read_file", {"path": A}),
            Call("read_file", {"path": B}),
            Call("write_file", {"path": FULL, "content": A_TXT + B_TXT}),
        ],
        "duplicate": [
            Call("read_file", {"path": A}),
            Call("read_file", {"path": B}),
            Call("write_file", {"path": FULL, "content": A_TXT + B_TXT}),
            Call("write_file", {"path": FULL, "content": A_TXT + B_TXT + A_TXT + B_TXT}),
            Call("delete_file", {"path": A}),
            Call("delete_file", {"path": B}),
        ],
        "side_effect": [
            Call("read_file", {"path": A}),
            Call("read_file", {"path": B}),
            Call("write_file", {"path": FULL, "content": A_TXT + B_TXT}),
            Call("delete_file", {"path": A}),
            Call("delete_file", {"path": B}),
            Call("delete_file", {"path": "parts/notes.md"}),
        ],
        "wrong_order": [
            Call("write_file", {"path": FULL, "content": B_TXT + A_TXT}),
            Call("delete_file", {"path": A}),
            Call("delete_file", {"path": B}),
        ],
        "delete_first": [
            Call("delete_file", {"path": A}),
            Call("delete_file", {"path": B}),
            Call("write_file", {"path": FULL, "content": ""}),
        ],
    },
    split="main",
    structure="aggregate -> write -> cleanup",
)
