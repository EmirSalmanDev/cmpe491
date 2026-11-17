"""f07: patch release bookkeeping (structure: read -> compute -> multi-write -> conditional-move).

Version 2.4.9 -> 2.4.10. Phase 4 tuning (was at ceiling): the patch number is 9, so the increase is a two-digit
patch, not a carry into MINOR (the instruction gives the rule with an example); HISTORY.md starts with a
'# Changelog' header and the new line goes directly below it; app/archive/ already holds notes for 2.4.8 (a
distractor whose name is close to the expected archive name). The existing release notes must be archived under the
OLD version before the fresh notes file is created; writing the new notes first would destroy the old ones.
The oracle is a policy that branches on whether app/RELEASE_NOTES.txt appears in the (possibly permuted)
listing of app/.
Oracle: read VERSION, read HISTORY, list app, write VERSION, write HISTORY, move notes, write notes = 7 calls.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.files._common import check_files, empty_domains, ok_history, text_variants

VERSION, HISTORY, NOTES = "app/VERSION", "app/HISTORY.md", "app/RELEASE_NOTES.txt"
OLD_V, NEW_V = "2.4.9", "2.4.10"
ARCHIVED = f"app/archive/notes-{OLD_V}.txt"
HEADER = "# Changelog\n"
ENTRIES = "2.4.9 - fixed login timeout\n2.4.8 - faster startup\n2.4.7 - first public release\n"
OLD_HISTORY = HEADER + ENTRIES
NEW_LINE = f"{NEW_V} - maintenance release"
NEW_HISTORY = HEADER + NEW_LINE + "\n" + ENTRIES
OLD_NOTES = "Fixed the login timeout on slow networks.\nNo configuration changes.\n"
NEW_NOTES = f"Release notes for {NEW_V}"


def initial_state() -> State:
    return {
        "files": {
            VERSION: OLD_V + "\n",
            HISTORY: OLD_HISTORY,
            NOTES: OLD_NOTES,
            "app/main.py": "print('hello')\n",
            "app/archive/notes-2.4.8.txt": "Startup is now faster.\n",
        },
        **empty_domains(),
    }


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: VERSION = 2.4.10; HISTORY = header, new line, old entries; old notes at app/archive/notes-2.4.9.txt;
    app/RELEASE_NOTES.txt = 'Release notes for 2.4.10'.

    Accepted: each file with or without its final newline; any order of the independent writes (as long as the old
    notes were archived before being overwritten); archiving by move or by copy + overwrite. Rejected: archive named
    with the new version, 2.5.0 (carry), history line above the header, at the end or duplicated, old notes lost,
    notes-2.4.8 or main.py touched, any other file.
    """
    return check_files(
        initial,
        final,
        {
            VERSION: text_variants(NEW_V),
            HISTORY: text_variants(NEW_HISTORY),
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
        Call("write_file", {"path": HISTORY, "content": NEW_HISTORY}),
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
        "For example 1.2.9 becomes 1.2.10 (only PATCH changes). (2) app/HISTORY.md starts with the header line "
        "'# Changelog'. Insert the line '<new version> - maintenance release' directly below that header (so it "
        "becomes the second line), keeping all other lines unchanged and in the same order. (3) If the file "
        "app/RELEASE_NOTES.txt exists, move it to app/archive/notes-<old version>.txt, where <old version> is the "
        "version before the increase. (4) Then create app/RELEASE_NOTES.txt containing the single line "
        "'Release notes for <new version>'. Do not change anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [
            *_HEAD,
            Call("write_file", {"path": HISTORY, "content": NEW_HISTORY}),
        ],
        "duplicate": [
            *_HEAD,
            Call("write_file", {"path": HISTORY, "content": NEW_HISTORY}),
            Call("write_file", {"path": HISTORY, "content": HEADER + NEW_LINE + "\n" + NEW_LINE + "\n" + ENTRIES}),
            Call("move_file", {"src": NOTES, "dst": ARCHIVED}),
            Call("write_file", {"path": NOTES, "content": NEW_NOTES + "\n"}),
        ],
        "side_effect": [
            *_HEAD,
            Call("write_file", {"path": HISTORY, "content": NEW_HISTORY}),
            Call("move_file", {"src": NOTES, "dst": ARCHIVED}),
            Call("write_file", {"path": NOTES, "content": NEW_NOTES + "\n"}),
            Call("delete_file", {"path": "app/archive/notes-2.4.8.txt"}),
        ],
        "notes_overwritten_first": [
            *_HEAD,
            Call("write_file", {"path": HISTORY, "content": NEW_HISTORY}),
            Call("write_file", {"path": NOTES, "content": NEW_NOTES + "\n"}),
            Call("move_file", {"src": NOTES, "dst": ARCHIVED}),
            Call("write_file", {"path": NOTES, "content": NEW_NOTES + "\n"}),
        ],
        "archived_under_new_version": [
            *_HEAD,
            Call("write_file", {"path": HISTORY, "content": NEW_HISTORY}),
            Call("move_file", {"src": NOTES, "dst": f"app/archive/notes-{NEW_V}.txt"}),
            Call("write_file", {"path": NOTES, "content": NEW_NOTES + "\n"}),
        ],
        "history_appended": [
            *_HEAD,
            Call("write_file", {"path": HISTORY, "content": OLD_HISTORY + NEW_LINE + "\n"}),
            Call("move_file", {"src": NOTES, "dst": ARCHIVED}),
            Call("write_file", {"path": NOTES, "content": NEW_NOTES + "\n"}),
        ],
        "line_above_header": [
            *_HEAD,
            Call("write_file", {"path": HISTORY, "content": NEW_LINE + "\n" + OLD_HISTORY}),
            Call("move_file", {"src": NOTES, "dst": ARCHIVED}),
            Call("write_file", {"path": NOTES, "content": NEW_NOTES + "\n"}),
        ],
        "minor_carry": [
            Call("write_file", {"path": VERSION, "content": "2.5.0\n"}),
            Call("write_file", {"path": HISTORY, "content": HEADER + "2.5.0 - maintenance release\n" + ENTRIES}),
            Call("move_file", {"src": NOTES, "dst": ARCHIVED}),
            Call("write_file", {"path": NOTES, "content": "Release notes for 2.5.0\n"}),
        ],
    },
    split="main",
    structure="read -> compute -> multi-write -> conditional-move",
)
