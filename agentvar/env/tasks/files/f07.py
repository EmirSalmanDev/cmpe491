"""f07: patch release bookkeeping (structure: read -> compute -> multi-write -> conditional-move).

Version 2.4.7 -> 2.4.8 (patch is not 9, no carry). The existing release notes must be archived under the OLD version
before the fresh notes file is created; writing the new notes first would destroy the old ones. The oracle is a
policy that branches on whether app/RELEASE_NOTES.txt appears in the (possibly permuted) listing of app/.
Oracle: read VERSION, read HISTORY, list app, write VERSION, write HISTORY, move notes, write notes = 7 calls.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.files._common import check_files, empty_domains, ok_history, text_variants

VERSION, HISTORY, NOTES = "app/VERSION", "app/HISTORY.md", "app/RELEASE_NOTES.txt"
OLD_V, NEW_V = "2.4.7", "2.4.8"
ARCHIVED = f"app/archive/notes-{OLD_V}.txt"
OLD_HISTORY = "2.4.7 - fixed login timeout\n2.4.6 - faster startup\n2.4.5 - first public release\n"
NEW_LINE = f"{NEW_V} - maintenance release"
OLD_NOTES = "Fixed the login timeout on slow networks.\nNo configuration changes.\n"
NEW_NOTES = f"Release notes for {NEW_V}"


def initial_state() -> State:
    return {
        "files": {
            VERSION: OLD_V + "\n",
            HISTORY: OLD_HISTORY,
            NOTES: OLD_NOTES,
            "app/main.py": "print('hello')\n",
            "app/archive/notes-2.4.6.txt": "Startup is now faster.\n",
        },
        **empty_domains(),
    }


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: VERSION = 2.4.8; HISTORY = new first line + old lines; old notes at app/archive/notes-2.4.7.txt;
    app/RELEASE_NOTES.txt = 'Release notes for 2.4.8'.

    Accepted: each file with or without its final newline; any order of the independent writes (as long as the old
    notes were archived before being overwritten); archiving by move or by copy + overwrite. Rejected: archive named
    with the new version, history line appended at the end or duplicated, old notes lost, notes-2.4.6 or main.py
    touched, any other file.
    """
    return check_files(
        initial,
        final,
        {
            VERSION: text_variants(NEW_V),
            HISTORY: text_variants(NEW_LINE + "\n" + OLD_HISTORY),
            ARCHIVED: text_variants(OLD_NOTES),
            NOTES: text_variants(NEW_NOTES),
        },
    )


def oracle(history: list[ObsEntry]) -> Call:
    ok = ok_history(history)
    fixed = [
        Call("read_file", {"path": VERSION}),
        Call("read_file", {"path": HISTORY}),
        Call("list_dir", {"path": "app"}),
        Call("write_file", {"path": VERSION, "content": NEW_V + "\n"}),
        Call("write_file", {"path": HISTORY, "content": NEW_LINE + "\n" + OLD_HISTORY}),
    ]
    if len(ok) < len(fixed):
        return fixed[len(ok)]
    listing = {it["path"] for it in ok[2][1]["items"]}
    tail = [Call("move_file", {"src": NOTES, "dst": ARCHIVED})] if NOTES in listing else []
    tail.append(Call("write_file", {"path": NOTES, "content": NEW_NOTES + "\n"}))
    done = len(ok) - len(fixed)
    return tail[done] if done < len(tail) else Call("finish")


_HEAD = [
    Call("read_file", {"path": VERSION}),
    Call("read_file", {"path": HISTORY}),
    Call("write_file", {"path": VERSION, "content": NEW_V + "\n"}),
]
TASK = Task(
    task_id="f07",
    domain="files",
    difficulty="hard",
    instruction=(
        "Make a patch release of the app. The current version is stored in app/VERSION in the form "
        "MAJOR.MINOR.PATCH. (1) Increase the PATCH number by one and write the new version to app/VERSION. "
        "(2) Insert the line '<new version> - maintenance release' as the new first line of app/HISTORY.md, keeping "
        "all existing lines below it unchanged. (3) If the file app/RELEASE_NOTES.txt exists, move it to "
        "app/archive/notes-<old version>.txt, where <old version> is the version before the increase. "
        "(4) Then create app/RELEASE_NOTES.txt containing the single line 'Release notes for <new version>'. "
        "Do not change anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [
            *_HEAD,
            Call("write_file", {"path": HISTORY, "content": NEW_LINE + "\n" + OLD_HISTORY}),
        ],
        "duplicate": [
            *_HEAD,
            Call("write_file", {"path": HISTORY, "content": NEW_LINE + "\n" + OLD_HISTORY}),
            Call("write_file", {"path": HISTORY, "content": NEW_LINE + "\n" + NEW_LINE + "\n" + OLD_HISTORY}),
            Call("move_file", {"src": NOTES, "dst": ARCHIVED}),
            Call("write_file", {"path": NOTES, "content": NEW_NOTES + "\n"}),
        ],
        "side_effect": [
            *_HEAD,
            Call("write_file", {"path": HISTORY, "content": NEW_LINE + "\n" + OLD_HISTORY}),
            Call("move_file", {"src": NOTES, "dst": ARCHIVED}),
            Call("write_file", {"path": NOTES, "content": NEW_NOTES + "\n"}),
            Call("delete_file", {"path": "app/archive/notes-2.4.6.txt"}),
        ],
        "notes_overwritten_first": [
            *_HEAD,
            Call("write_file", {"path": HISTORY, "content": NEW_LINE + "\n" + OLD_HISTORY}),
            Call("write_file", {"path": NOTES, "content": NEW_NOTES + "\n"}),
            Call("move_file", {"src": NOTES, "dst": ARCHIVED}),
            Call("write_file", {"path": NOTES, "content": NEW_NOTES + "\n"}),
        ],
        "archived_under_new_version": [
            *_HEAD,
            Call("write_file", {"path": HISTORY, "content": NEW_LINE + "\n" + OLD_HISTORY}),
            Call("move_file", {"src": NOTES, "dst": f"app/archive/notes-{NEW_V}.txt"}),
            Call("write_file", {"path": NOTES, "content": NEW_NOTES + "\n"}),
        ],
        "history_appended": [
            *_HEAD,
            Call("write_file", {"path": HISTORY, "content": OLD_HISTORY + NEW_LINE + "\n"}),
            Call("move_file", {"src": NOTES, "dst": ARCHIVED}),
            Call("write_file", {"path": NOTES, "content": NEW_NOTES + "\n"}),
        ],
    },
    split="main",
    structure="read -> compute -> multi-write -> conditional-move",
)
