"""Verifier helpers: structural diff of final vs initial state with a whitelist of allowed changes."""

from __future__ import annotations

from typing import Any

Path = tuple[str, ...]


def diff_paths(initial: Any, final: Any, prefix: Path = ()) -> set[Path]:
    """Leaf paths whose values differ. Dicts are recursed (added/removed keys are leaves); other values compared."""
    if isinstance(initial, dict) and isinstance(final, dict):
        out: set[Path] = set()
        for k in set(initial) | set(final):
            if k not in initial or k not in final:
                out.add((*prefix, str(k)))
            else:
                out |= diff_paths(initial[k], final[k], (*prefix, str(k)))
        return out
    return set() if initial == final else {prefix}


def unexpected_changes(initial: Any, final: Any, allowed: set[Path]) -> list[str]:
    """Changed paths not covered by ``allowed`` (a path is covered if an allowed path is a prefix of it)."""
    bad = [p for p in diff_paths(initial, final) if not any(p[: len(a)] == a for a in allowed)]
    return sorted("/".join(p) for p in bad)
