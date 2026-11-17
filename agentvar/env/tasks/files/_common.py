"""Shared helpers for the files-domain tasks (f01-f08, pilot_files_bak, pilot_mixed_summary). Not a task module."""

from __future__ import annotations

from typing import Any

from agentvar.env.task import ObsEntry, State
from agentvar.env.tasks._verify import unexpected_changes

TODAY = "2026-03-02"


def empty_domains() -> dict[str, Any]:
    """Empty inventory and calendar parts of a state (fresh objects on every call)."""
    return {
        "inventory": {"orders": {}, "stock": {}},
        "calendar": {"today": TODAY, "next_seq": 1, "events": {}},
    }


def text_variants(expected: str) -> set[str]:
    """Accepted contents for a text file: the expected text with or without a single trailing newline."""
    base = expected.rstrip("\n")
    return {base, base + "\n"}


def check_files(
    initial: State,
    final: State,
    changes: dict[str, set[str] | None],
    extra_allowed: set[tuple[str, ...]] | None = None,
) -> tuple[bool, dict[str, Any]]:
    """Goal = every path in ``changes`` has an accepted content (``None`` = path must be absent).

    Side effects = any change outside the ``changes`` paths and ``extra_allowed`` (state-based; any call sequence that
    reaches an accepted end state passes).
    """
    files = final.get("files", {})
    bad_paths = []
    for path, accepted in sorted(changes.items()):
        if accepted is None:
            if path in files:
                bad_paths.append(path)
        elif files.get(path) not in accepted:
            bad_paths.append(path)
    allowed = {("files", p) for p in changes} | (extra_allowed or set())
    extra = unexpected_changes(initial, final, allowed)
    goal = not bad_paths
    return goal and not extra, {"goal": goal, "wrong_paths": bad_paths, "unexpected_changes": extra}


def ok_history(history: list[ObsEntry]) -> list[ObsEntry]:
    """History without transient (faulted) attempts."""
    return [(c, r) for c, r in history if r.get("error") != "transient"]
