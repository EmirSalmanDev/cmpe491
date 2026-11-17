"""Load a block's ``episodes.jsonl`` into an analysis table with integrity assertions (PROTOCOL §6).

Unit = (task_id, cell, rep). Rules (preregistered):

* Per unit the **last non-infra_error attempt** is kept (highest ``attempt``). infra_error rows are never deleted
  from the log; they are counted (``n.infra_error_rows``).
* Expected units come from ``schedule.json`` when present, else ``config_used.json`` (tasks seen × cells × reps),
  else the observed task × cell × rep grid. A unit with no kept attempt is **missing** and is reported in
  ``missing_units`` / ``n.units_missing`` (``infra_error_final`` = only infra_error rows; ``not_run`` = no rows).
  Missing units are never silently dropped: downstream code sees NaN for them and counts what it cannot use.
* Integrity assertions (raise :class:`IntegrityError`): one domain; ``schema_version == 2`` on every row;
  ``config_hash``, ``model``, ``server`` uniform; ``git_sha``: any ``-dirty`` sha fails; several shas are accepted
  only if ``git diff --quiet <a> <b> -- agentvar configs scripts pyproject.toml uv.lock`` holds for every pair
  (recorded as ``provenance.git_shas`` and ``provenance.code_identical``), otherwise the block fails;
  env/bg seeds equal ``episode_seeds`` and every step's
  ``decode_call`` equals ``decode_seed`` (CRN); no unexpected units.
"""

from __future__ import annotations

import json
import subprocess
from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path
from typing import Any

import numpy as np

from agentvar.seeds import decode_seed, episode_seeds

SCHEMA_VERSION = 2
CELLS8: tuple[str, ...] = (
    "D0S0E0",
    "D0S1E0",
    "D0S0E1",
    "D0S1E1",
    "D1S0E0",
    "D1S1E0",
    "D1S0E1",
    "D1S1E1",
)
UNIFORM_FIELDS = ("config_hash", "model", "server")
CODE_PATHS = ("agentvar", "configs", "scripts", "pyproject.toml", "uv.lock", "third_party/llama.cpp")
REPO_ROOT = Path(__file__).resolve().parents[3]


def code_identical(sha_a: str, sha_b: str, repo: Path = REPO_ROOT) -> bool:
    """True iff ``git diff --quiet a b -- agentvar configs scripts pyproject.toml uv.lock`` succeeds (exit 0).
    Unknown commits or any git error count as not identical."""
    try:
        res = subprocess.run(
            ["git", "-C", str(repo), "diff", "--quiet", sha_a, sha_b, "--", *CODE_PATHS],
            capture_output=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return res.returncode == 0


def check_git_shas(shas: set[str], repo: Path = REPO_ROOT) -> tuple[list[str], bool, str | None]:
    """Preregistered git rule: any '-dirty' sha fails; several shas are accepted only if code/config are identical
    between every pair. Returns (sorted shas, code_identical, issue or None)."""
    ordered = sorted(shas)
    dirty = [x for x in ordered if str(x).endswith("-dirty")]
    if dirty:
        return ordered, False, f"dirty git_sha in data: {dirty}"
    if len(ordered) == 1:
        return ordered, True, None
    bad = [(a, b) for a, b in combinations(ordered, 2) if not code_identical(a, b, repo)]
    if bad:
        return ordered, False, f"git_sha not uniform and code/config differ between {bad[0][0][:10]}..{bad[0][1][:10]}"
    return ordered, True, None


class IntegrityError(RuntimeError):
    """A block failed a preregistered integrity assertion."""


def cell_label(row: dict[str, Any]) -> str:
    c = row["cell"]
    return f"D{c['D']}S{c['S']}E{c['E']}"


@dataclass
class Block:
    """Kept episodes (one per unit) plus their steps, provenance and counts."""

    path: Path
    domain: str
    tasks: list[str]
    reps: list[int]
    episodes: dict[tuple[str, str, int], dict[str, Any]]  # (task, cell, rep) -> kept episode row
    steps: dict[str, list[dict[str, Any]]]  # run_id of a kept episode -> its step rows sorted by llm_call_idx
    missing_units: list[dict[str, Any]]
    counts: dict[str, int]
    provenance: dict[str, Any]
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def r(self) -> int:
        return len(self.reps)

    def array(self, key: str = "success") -> np.ndarray:
        """``(n_tasks, 8, r)`` float array of an episode field (CELLS8 order); NaN for missing units."""
        out = np.full((len(self.tasks), len(CELLS8), self.r), np.nan)
        for i, t in enumerate(self.tasks):
            for c, cell in enumerate(CELLS8):
                for j, rep in enumerate(self.reps):
                    e = self.episodes.get((t, cell, rep))
                    if e is not None:
                        out[i, c, j] = float(e[key])
        return out

    def sequences(self) -> list[list[list[list[str] | None]]]:
        """``[task][cell][rep]`` canonical action sequences; ``None`` for missing units."""
        return [
            [
                [
                    list(e["action_sequence_canonical"]) if (e := self.episodes.get((t, cell, rep))) else None
                    for rep in self.reps
                ]
                for cell in CELLS8
            ]
            for t in self.tasks
        ]


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _expected_units(d: Path, eps: list[dict[str, Any]]) -> set[tuple[str, str, int]]:
    sched = d / "schedule.json"
    if sched.exists():
        return {(u["task_id"], u["cell"], int(u["rep"])) for u in json.loads(sched.read_text())}
    tasks = sorted({e["task_id"] for e in eps})
    cfg = d / "config_used.json"
    if cfg.exists():
        c = json.loads(cfg.read_text()).get("config", {})
        cells, reps = c.get("cells", CELLS8), c.get("reps", sorted({e["rep"] for e in eps}))
    else:
        cells, reps = CELLS8, sorted({e["rep"] for e in eps})
    return {(t, cell, int(r)) for t in tasks for cell in cells for r in reps}


def load_block(path: str | Path, *, check_seeds: bool = True) -> Block:
    """Read ``<path>/episodes.jsonl`` and apply the rules in the module docstring."""
    d = Path(path)
    rows = _read_jsonl(d / "episodes.jsonl")
    if not rows:
        raise IntegrityError(f"{d}/episodes.jsonl is empty")
    eps = [r for r in rows if r.get("type") == "episode"]
    steps_all = [r for r in rows if r.get("type") == "step"]
    issues: list[str] = []

    domains = {r["domain"] for r in rows}
    if len(domains) != 1:
        issues.append(f"domain not uniform: {sorted(domains)}")
    versions = {r.get("schema_version") for r in rows}
    if versions != {SCHEMA_VERSION}:
        issues.append(f"schema_version must be {SCHEMA_VERSION}, found {sorted(map(str, versions))}")
    prov: dict[str, Any] = {}
    for f in UNIFORM_FIELDS:
        vals = {json.dumps(r.get(f), sort_keys=True) for r in rows}
        if len(vals) != 1:
            issues.append(f"{f} not uniform ({len(vals)} values)")
        prov[f] = json.loads(sorted(vals)[0])
    shas, same_code, sha_issue = check_git_shas({str(r.get("git_sha")) for r in rows})
    if sha_issue:
        issues.append(sha_issue)
    prov["git_sha"] = shas[0] if len(shas) == 1 else ",".join(shas)
    prov["git_shas"] = shas
    prov["code_identical"] = same_code

    if check_seeds:
        bad = 0
        for e in rows:  # env/bg seeds on every row (episode and step)
            s = episode_seeds(e["domain"], e["task_id"], e["rep"])
            bad += e["seeds"]["env"] != s["env"] or e["seeds"]["bg"] != s["bg"]
        for s_ in steps_all:
            bad += s_["seeds"]["decode_call"] != decode_seed(s_["domain"], s_["task_id"], s_["rep"], s_["llm_call_idx"])
        if bad:
            issues.append(f"{bad} rows have seeds differing from agentvar.seeds recomputation")

    expected = _expected_units(d, eps)
    kept: dict[tuple[str, str, int], dict[str, Any]] = {}
    infra_rows: Counter = Counter()
    seen: set[tuple[str, str, int]] = set()
    n_dup = 0
    for e in sorted(eps, key=lambda r: r.get("attempt", 0)):
        k = (e["task_id"], cell_label(e), int(e["rep"]))
        seen.add(k)
        if e["outcome"] == "infra_error":
            infra_rows[k] += 1
            continue
        n_dup += k in kept
        kept[k] = e  # sorted by attempt: the last non-infra attempt wins
    unexpected = sorted(set(kept) - expected)
    if unexpected:
        issues.append(f"{len(unexpected)} unexpected units, e.g. {unexpected[:3]}")
    if issues:
        raise IntegrityError("; ".join(issues))

    missing = [
        {"task_id": t, "cell": c, "rep": r, "reason": "infra_error_final" if (t, c, r) in seen else "not_run"}
        for (t, c, r) in sorted(expected - set(kept))
    ]
    keep_ids = {e["run_id"] for e in kept.values()}
    steps: dict[str, list[dict[str, Any]]] = {}
    for s_ in steps_all:
        if s_["run_id"] in keep_ids:
            steps.setdefault(s_["run_id"], []).append(s_)
    for v in steps.values():
        v.sort(key=lambda s_: s_["llm_call_idx"])

    counts = {
        "rows": len(rows),
        "episode_rows": len(eps),
        "step_rows": len(steps_all),
        "infra_error_rows": sum(infra_rows.values()),
        "units_expected": len(expected),
        "units_kept": len(kept),
        "units_missing": len(missing),
        "units_missing_infra_error_final": sum(m["reason"] == "infra_error_final" for m in missing),
        "units_missing_not_run": sum(m["reason"] == "not_run" for m in missing),
        "duplicate_completed_attempts": n_dup,
    }
    return Block(
        path=d,
        domain=next(iter(domains)),
        tasks=sorted({t for t, _, _ in expected}),
        reps=sorted({r for _, _, r in expected}),
        episodes=kept,
        steps=steps,
        missing_units=missing,
        counts=counts,
        provenance=prov,
    )
