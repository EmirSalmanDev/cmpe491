"""f04: move the log files that contain ERROR lines into logs/errors/ (structure: scan -> filter -> bulk-move).

Three log files directly in logs/ (two with ERROR lines) plus an existing logs/errors/ subdirectory. The oracle is a
policy: it reads the files in the observed (possibly permuted) listing order, then moves the ERROR ones.
Always 1 list + 3 reads + 2 moves = 6 calls.
"""

from __future__ import annotations

from typing import Any

from agentvar.env.task import Call, ObsEntry, State, Task
from agentvar.env.tasks.files._common import check_files, empty_domains, ok_history

APP = (
    "2026-03-01 09:00:01 INFO server started\n"
    "2026-03-01 09:14:22 ERROR payment gateway timeout\n"
    "2026-03-01 09:15:00 INFO retry succeeded\n"
)
DB = "2026-03-01 09:00:00 INFO connection pool ready\n2026-03-01 11:02:13 WARN slow query (1200 ms)\n"
WORKER = "2026-03-01 10:30:45 INFO job 88 queued\n2026-03-01 10:31:02 ERROR job 88 crashed: out of memory\n"
OLD = "2026-02-27 16:40:10 ERROR upstream returned 502\n"
MOVED = {"logs/app.log": APP, "logs/worker.log": WORKER}


def initial_state() -> State:
    return {
        "files": {
            "logs/app.log": APP,
            "logs/db.log": DB,
            "logs/worker.log": WORKER,
            "logs/errors/2026-02-27-api.log": OLD,
        },
        **empty_domains(),
    }


def verify(final: State, initial: State) -> tuple[bool, dict[str, Any]]:
    """Goal: app.log and worker.log are in logs/errors/ with unchanged content and gone from logs/; db.log stays.

    Accepted: move_file or copy+delete per file (content with or without the final newline), any processing order.
    Rejected: db.log moved, a file left in both places, contents edited, the existing errors file touched.
    """
    changes: dict[str, set[str] | None] = {}
    for src, content in MOVED.items():
        changes[src] = None
        changes["logs/errors/" + src.split("/")[-1]] = {content, content.rstrip("\n")}
    return check_files(initial, final, changes)


def oracle(history: list[ObsEntry]) -> Call:
    ok = ok_history(history)
    if not ok:
        return Call("list_dir", {"path": "logs"})
    names = [it["path"] for it in ok[0][1]["items"] if it["type"] == "file"]
    reads = [r for c, r in ok[1:] if c.tool == "read_file"]
    if len(reads) < len(names):
        return Call("read_file", {"path": names[len(reads)]})
    to_move = [r["path"] for r in reads if any(" ERROR " in line for line in r["content"].splitlines())]
    n_moved = sum(1 for c, _ in ok if c.tool == "move_file")
    if n_moved < len(to_move):
        src = to_move[n_moved]
        return Call("move_file", {"src": src, "dst": "logs/errors/" + src.split("/")[-1]})
    return Call("finish")


TASK = Task(
    task_id="f04",
    domain="files",
    difficulty="medium",
    instruction=(
        "Some log files located directly inside logs/ (not in its subdirectories) contain at least one line with "
        "the log level ERROR. Move each such file into logs/errors/, keeping its file name. Leave log files without "
        "any ERROR line where they are. Do not modify any file content and do not change anything else."
    ),
    initial_state=initial_state,
    verify=verify,
    oracle=oracle,
    broken_solutions={
        "incomplete": [
            Call("list_dir", {"path": "logs"}),
            Call("read_file", {"path": "logs/app.log"}),
            Call("move_file", {"src": "logs/app.log", "dst": "logs/errors/app.log"}),
        ],
        "duplicate": [
            Call("move_file", {"src": "logs/app.log", "dst": "logs/errors/app.log"}),
            Call("write_file", {"path": "logs/worker.log", "content": WORKER}),  # left a copy behind
            Call("write_file", {"path": "logs/errors/worker.log", "content": WORKER}),
        ],
        "side_effect": [
            Call("move_file", {"src": "logs/app.log", "dst": "logs/errors/app.log"}),
            Call("move_file", {"src": "logs/worker.log", "dst": "logs/errors/worker.log"}),
            Call("move_file", {"src": "logs/db.log", "dst": "logs/errors/db.log"}),
        ],
        "deleted_old": [
            Call("move_file", {"src": "logs/app.log", "dst": "logs/errors/app.log"}),
            Call("move_file", {"src": "logs/worker.log", "dst": "logs/errors/worker.log"}),
            Call("delete_file", {"path": "logs/errors/2026-02-27-api.log"}),
        ],
    },
    split="main",
    structure="scan -> filter -> bulk-move",
)
