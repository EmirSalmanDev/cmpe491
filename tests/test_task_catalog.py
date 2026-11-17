"""Catalog-level checks: the registered task set matches docs/TASKS.md (counts, difficulty spread, oracle lengths)."""

from __future__ import annotations

import json
import pathlib
import re
from collections import Counter

import pytest

from agentvar.env.faults import EpisodeEnv
from agentvar.env.oracle import run_calls_policy
from agentvar.env.task import as_policy
from agentvar.env.tasks import all_tasks

ROOT = pathlib.Path(__file__).resolve().parents[1]
CATALOG = (ROOT / "docs" / "TASKS.md").read_text(encoding="utf-8")
ROW = re.compile(
    r"^\| (?P<id>[a-z0-9_]+) \| (?P<dom>[^|]+) \| (?P<diff>easy|medium|hard) \| (?P<oracle>[^|]+) \|", re.M
)
CAT = {m["id"]: m for m in ROW.finditer(CATALOG)}
MAIN = all_tasks("main")
PILOT = all_tasks("pilot")


def test_counts_and_difficulty_spread():
    assert len(MAIN) == 24
    assert Counter(t.difficulty for t in MAIN) == {"easy": 8, "medium": 8, "hard": 8}
    assert len(PILOT) == 4 and all(t.task_id.startswith("pilot_") for t in PILOT)
    assert not {t.task_id for t in MAIN} & {t.task_id for t in PILOT}


def test_registered_tasks_match_catalog():
    reg = {t.task_id: t for t in MAIN + PILOT}
    assert set(reg) == set(CAT), set(reg) ^ set(CAT)
    for tid, t in reg.items():
        assert t.difficulty == CAT[tid]["diff"], tid


@pytest.mark.parametrize("task", MAIN + PILOT, ids=[t.task_id for t in MAIN + PILOT])
def test_oracle_length_matches_catalog_and_difficulty(task):
    out = run_calls_policy(as_policy(task.oracle), EpisodeEnv(task.initial_state(), perturb=False, env_seed=0))
    n = out["n_attempts"]
    expected = int(re.match(r"\s*(\d+)", CAT[task.task_id]["oracle"]).group(1))
    assert n == expected, (task.task_id, n, expected)
    lo, hi = {"easy": (2, 3), "medium": (4, 6), "hard": (7, 10)}[task.difficulty]
    assert lo <= n <= hi, (task.task_id, n)


@pytest.mark.parametrize("task", MAIN + PILOT, ids=[t.task_id for t in MAIN + PILOT])
def test_instruction_english_and_state_deterministic(task):
    assert task.instruction.isascii() and len(task.instruction.split()) >= 6
    a, b = task.initial_state(), task.initial_state()
    assert a == b and a is not b
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert task.structure, "structure tag missing"
    assert {"incomplete", "duplicate", "side_effect"} <= set(task.broken_solutions)
