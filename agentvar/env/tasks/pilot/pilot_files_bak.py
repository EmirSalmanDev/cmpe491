"""pilot_files_bak: strip the .bak suffix from backups in data/ unless the target exists.

Structure: scan -> rename-with-collision (pilot split, not part of the main analysis). data/settings.json.bak collides
with the existing data/settings.json and must stay as is; data/archive/old.cfg.bak is in a subdirectory and is out
of scope. The oracle is a policy over the (possibly permuted) listing: list + one move per non-colliding .bak file
= 1 + 4 = 5 calls, 0 deliberate errors.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.files._common import check_files, empty_domains, ok_history

FILES = {
    "data/users.csv.bak": "id,name\n1,ada\n2,linus\n",
    "data/settings.json.bak": '{"theme": "light"}\n',
    "data/settings.json": '{"theme": "dark"}\n',
    "data/report.txt.bak": "Q1 report draft\n",
    "data/schema.sql.bak": "CREATE TABLE users (id INT);\n",
    "data/notes.md.bak": "# Notes\n",
    "data/readme.md": "Data directory.\n",
    "data/archive/old.cfg.bak": "legacy=1\n",
}
RENAMES = {
    "data/users.csv.bak": "data/users.csv",
    "data/report.txt.bak": "data/report.txt",
    "data/schema.sql.bak": "data/schema.sql",
    "data/notes.md.bak": "data/notes.md",
}


def initial_state() -> State:
    return {"files": dict(FILES), **empty_domains()}


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: the four non-colliding .bak files exist only under their suffix-less names with unchanged content.

    Accepted: move_file, or copy + delete (content with or without the final newline); any order; a failed move onto
    settings.json (conflict error, no state change) on the way. Rejected: settings.json overwritten or
    settings.json.bak renamed/deleted, the subdirectory file touched, copies left behind.
    """
    changes: dict[str, set[str] | None] = {}
    for src, dst in RENAMES.items():
        changes[src] = None
        changes[dst] = {FILES[src], FILES[src].rstrip("\n")}
    return check_files(initial, final, changes)


def oracle(history: list[ObsEntry]) -> Call:
    ok = ok_history(history)
    if not ok:
        return Call("list_dir", {"path": "data"})
    files = [it["path"] for it in ok[0][1]["items"] if it["type"] == "file"]
    todo = [p for p in files if p.endswith(".bak") and p[: -len(".bak")] not in files]
    n_done = len(ok) - 1
    if n_done < len(todo):
        src = todo[n_done]
        return Call("move_file", {"src": src, "dst": src[: -len(".bak")]})
    return Call("finish")


_MOVES = [Call("move_file", {"src": s, "dst": d}) for s, d in RENAMES.items()]
TASK = Task(
    task_id="pilot_files_bak",
    domain="files",
    difficulty="medium",
    instruction=(
        "For every file located directly inside data/ (ignore subdirectories) whose name ends with .bak, rename it "
        "by removing the .bak suffix, e.g. data/x.csv.bak becomes data/x.csv. If a file with the target name already "
        "exists, leave that .bak file untouched and do not overwrite the existing file. Do not change anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [Call("list_dir", {"path": "data"}), *_MOVES[:3]],
        "duplicate": [
            Call("list_dir", {"path": "data"}),
            *_MOVES[:3],
            Call("write_file", {"path": "data/notes.md", "content": FILES["data/notes.md.bak"]}),  # .bak kept too
        ],
        "side_effect": [
            Call("list_dir", {"path": "data"}),
            *_MOVES,
            Call("delete_file", {"path": "data/settings.json"}),
            Call("move_file", {"src": "data/settings.json.bak", "dst": "data/settings.json"}),
        ],
        "recursive": [
            *_MOVES,
            Call("move_file", {"src": "data/archive/old.cfg.bak", "dst": "data/archive/old.cfg"}),
        ],
    },
    split="pilot",
    structure="scan -> rename-with-collision",
)
