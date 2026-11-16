"""Task registry: deterministic discovery of ``TASK`` objects in the task subpackages.

Every non-underscore module inside a subpackage of ``agentvar.env.tasks`` (``examples``, ``files``, ``inventory``,
``calendar``, ``pilot``, ...) that defines ``TASK`` is registered. Discovery order is sorted by
(subpackage, module) and the result is sorted by ``task_id``.
"""

from __future__ import annotations

import importlib
import pkgutil

from agentvar.env.task import Task


def _discover() -> list[Task]:
    import agentvar.env.tasks as root

    tasks: list[Task] = []
    for sub in sorted(pkgutil.iter_modules(root.__path__), key=lambda m: m.name):
        if not sub.ispkg or sub.name.startswith("_"):
            continue
        pkg = importlib.import_module(f"{root.__name__}.{sub.name}")
        for mod in sorted(pkgutil.iter_modules(pkg.__path__), key=lambda m: m.name):
            if mod.ispkg or mod.name.startswith("_"):
                continue
            module = importlib.import_module(f"{pkg.__name__}.{mod.name}")
            task = getattr(module, "TASK", None)
            if isinstance(task, Task):
                tasks.append(task)
    ids = [t.task_id for t in tasks]
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        raise ValueError(f"duplicate task ids: {dupes}")
    return sorted(tasks, key=lambda t: t.task_id)


def all_tasks(split: str | None = None) -> list[Task]:
    """All registered tasks, optionally filtered by split (``main`` | ``pilot`` | ``example``)."""
    return [t for t in _discover() if split is None or t.split == split]


def get_task(task_id: str) -> Task:
    for t in _discover():
        if t.task_id == task_id:
            return t
    raise KeyError(task_id)
