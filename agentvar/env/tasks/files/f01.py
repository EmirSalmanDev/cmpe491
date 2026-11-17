"""f01: find the only .txt file in drafts/ and move it into archive/ (structure: lookup -> move).

drafts/ holds non-.txt distractors so the E1 list permutation moves the target's position.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, State, Task
from agentvar.env.tasks.files._common import check_files, empty_domains

SRC = "drafts/cover_letter.txt"
DST = "archive/cover_letter.txt"
LETTER = "Dear hiring committee,\nPlease find my application attached.\n"


def initial_state() -> State:
    return {
        "files": {
            "drafts/outline.md": "# Outline\n1. Intro\n2. Results\n",
            "drafts/budget.csv": "item,cents\nlaptop,129900\n",
            SRC: LETTER,
            "drafts/logo.svg": "<svg></svg>\n",
            "drafts/plan.text": "not a txt extension\n",
            "archive/minutes_2025.txt": "Minutes of the 2025 board meeting.\n",
        },
        **empty_domains(),
    }


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: archive/cover_letter.txt holds the letter, drafts/cover_letter.txt is gone.

    Accepted: move_file, or write_file copy + delete_file (same end state); content with or without the final
    newline (a manual copy may drop it); any read-only exploration in any order. Rejected: copy left in drafts/,
    wrong destination name, any other file touched.
    """
    return check_files(initial, final, {SRC: None, DST: {LETTER, LETTER.rstrip("\n")}})


TASK = Task(
    task_id="f01",
    domain="files",
    difficulty="easy",
    instruction=(
        "The drafts/ directory contains exactly one file with the .txt extension. Move that file into the archive/ "
        "directory, keeping its file name and content. Do not change anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=[
        Call("list_dir", {"path": "drafts"}),
        Call("move_file", {"src": SRC, "dst": DST}),
    ],
    broken_solutions={
        "incomplete": [Call("list_dir", {"path": "drafts"})],
        "duplicate": [
            Call("list_dir", {"path": "drafts"}),
            Call("read_file", {"path": SRC}),
            Call("write_file", {"path": DST, "content": LETTER}),  # copied, original left in place
        ],
        "side_effect": [
            Call("list_dir", {"path": "drafts"}),
            Call("move_file", {"src": SRC, "dst": DST}),
            Call("move_file", {"src": "drafts/plan.text", "dst": "archive/plan.text"}),
        ],
        "wrong_name": [Call("move_file", {"src": SRC, "dst": "archive/drafts/cover_letter.txt"})],
    },
    split="main",
    structure="lookup -> move",
)
