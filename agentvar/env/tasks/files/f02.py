"""f02: count the files directly inside inbox/ and write the number to a new file (structure: count -> write).

inbox/ contains a subdirectory with two files as a trap (the instruction says to count only direct files).
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, State, Task
from agentvar.env.tasks.files._common import check_files, empty_domains

OUT = "notes/inbox_count.txt"
COUNT = 4  # direct files in inbox/ (inbox/spam/ and its 2 files are excluded)


def initial_state() -> State:
    return {
        "files": {
            "inbox/invoice_0412.pdf": "%PDF invoice 0412\n",
            "inbox/meeting.ics": "BEGIN:VCALENDAR\nEND:VCALENDAR\n",
            "inbox/newsletter.html": "<p>March newsletter</p>\n",
            "inbox/receipt.txt": "Paid 42.00\n",
            "inbox/spam/offer.eml": "You won!\n",
            "inbox/spam/lottery.eml": "Claim now\n",
            "notes/ideas.txt": "- automate the inbox count\n",
        },
        **empty_domains(),
    }


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: notes/inbox_count.txt == '4' (with or without one trailing newline).

    Accepted: any way of counting (list_dir, or reading files), any order. Rejected: 5 (dir counted), 6 (recursive),
    extra text, any other file touched.
    """
    return check_files(initial, final, {OUT: {str(COUNT), f"{COUNT}\n"}})


TASK = Task(
    task_id="f02",
    domain="files",
    difficulty="easy",
    instruction=(
        "Count the files located directly inside the inbox/ directory (do not count subdirectories or the files "
        "inside them) and write that number as a single line, digits only, to the new file notes/inbox_count.txt. "
        "Do not change anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=[
        Call("list_dir", {"path": "inbox"}),
        Call("write_file", {"path": OUT, "content": f"{COUNT}\n"}),
    ],
    broken_solutions={
        "incomplete": [Call("list_dir", {"path": "inbox"})],
        "duplicate": [
            Call("list_dir", {"path": "inbox"}),
            Call("write_file", {"path": OUT, "content": f"{COUNT}\n"}),
            Call("write_file", {"path": OUT, "content": f"{COUNT}\n{COUNT}\n"}),
        ],
        "side_effect": [
            Call("list_dir", {"path": "inbox"}),
            Call("write_file", {"path": OUT, "content": f"{COUNT}\n"}),
            Call("delete_file", {"path": "inbox/spam/offer.eml"}),
        ],
        "counts_dir": [
            Call("list_dir", {"path": "inbox"}),
            Call("write_file", {"path": OUT, "content": "5\n"}),
        ],
        "recursive": [Call("write_file", {"path": OUT, "content": "6\n"})],
    },
    split="main",
    structure="count -> write",
)
