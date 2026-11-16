#!/usr/bin/env python3
"""PreToolUse guard: after the protocol freeze (FROZEN marker in repo root),
block edits to preregistered files. Exit code 2 blocks the tool call and
shows stderr to Claude."""

import json
import os
import sys

FROZEN_PATHS = (
    "docs/PROTOCOL.md",
    "docs/PREREGISTRATION.md",
    "agentvar/analysis/confirmatory/",
    "configs/main.yaml",
    "agentvar/seeds.py",
    "agentvar/env/tasks/",
    "agentvar/env/faults.py",
)


def main() -> int:
    root = os.environ.get("CLAUDE_PROJECT_DIR", os.getcwd())
    if not os.path.exists(os.path.join(root, "FROZEN")):
        return 0
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    ti = data.get("tool_input", {}) or {}
    path = ti.get("file_path") or ti.get("notebook_path") or ""
    if not path:
        return 0
    rel = os.path.relpath(os.path.abspath(path), root).replace(os.sep, "/")
    for p in FROZEN_PATHS:
        if rel == p.rstrip("/") or rel.startswith(p):
            sys.stderr.write(
                f"BLOCKED: '{rel}' is frozen (FROZEN marker, tag protocol-v3). "
                "Put new analyses under agentvar/analysis/exploratory/ and label them exploratory. "
                "If the frozen protocol truly must change, STOP and ask the user (human gate); "
                "the user removes FROZEN, the change is logged in docs/DECISIONS.md and re-tagged protocol-v3.x.\n"
            )
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
