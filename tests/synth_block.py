"""Synthetic schema-v2 block writer for confirmatory-pipeline tests (only the fields load.py & co. read)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from agentvar.analysis.confirmatory.load import CELLS8
from agentvar.seeds import decode_seed, episode_seeds

PROV = {
    "config_hash": "c" * 64,
    "git_sha": "g" * 40,
    "model": {"name": "m", "file_sha256": "f" * 64, "quant": "Q8_0"},
    "server": {"commit": "s" * 40, "flags_hash": "h" * 64},
}


def _cell(label: str) -> dict[str, int]:
    return {"D": int(label[1]), "S": int(label[3]), "E": int(label[5])}


def _steps(base: dict[str, Any], seq: list[str], s_level: int) -> list[dict[str, Any]]:
    rows = []
    for k, act in enumerate(seq):
        toks = list(act)
        rows.append({
            **base,
            "type": "step",
            "step": k,
            "llm_call_idx": k,
            "seeds": {**base["seeds"], "decode_call": decode_seed(base["domain"], base["task_id"], base["rep"], k)},
            "completion": {"text": act, "tokens": len(toks),
                           "top_logprobs": [[t, -0.1, [[t, -0.1], ["#", -2.0]]] for t in toks]},
            "serving": {"active_slots_samples": [4, 4, 3] if s_level else [1, 1, 1]},
        })  # fmt: skip
    return rows


def write_block(
    d: Path,
    success: np.ndarray,
    seqs: list | None = None,
    *,
    domain: str = "calib",
    drop: set[tuple[int, int, int]] = frozenset(),
    infra_only: set[tuple[int, int, int]] = frozenset(),
    infra_then_ok: set[tuple[int, int, int]] = frozenset(),
    mutate: Any = None,
) -> Path:
    """success: (n_tasks, 8, r) 0/1. seqs: [task][cell][rep] list of action strings (default: two actions
    "ok"/"bad" by outcome). Unit sets use (task index, cell index, rep) tuples."""
    d.mkdir(parents=True, exist_ok=True)
    n, _, r = success.shape
    tasks = [f"t{i:02d}" for i in range(n)]
    rows: list[dict[str, Any]] = []
    sched = []
    for i, t in enumerate(tasks):
        for c, cell in enumerate(CELLS8):
            for rep in range(r):
                sched.append({"block": rep, "rep": rep, "task_id": t, "cell": cell})
                u = (i, c, rep)
                if u in drop:
                    continue
                s = bool(success[i, c, rep])
                seq = seqs[i][c][rep] if seqs is not None else (["ok", "ok"] if s else ["bad", "bad"])
                attempts = []
                if u in infra_only:
                    attempts = [("infra_error", 0), ("infra_error", 1), ("infra_error", 2)]
                elif u in infra_then_ok:
                    attempts = [("infra_error", 0), ("ok", 1)]
                else:
                    attempts = [("ok", 0)]
                for kind, a in attempts:
                    run_id = f"{domain}-b{rep}-{t}-{cell}-r{rep}-a{a}"
                    base = {
                        **PROV, "schema_version": 2, "domain": domain, "block": rep, "cell": _cell(cell),
                        "task_id": t, "rep": rep, "attempt": a, "run_id": run_id,
                        "seeds": {"decode_call": None, **episode_seeds(domain, t, rep)},
                    }  # fmt: skip
                    st = _steps(base, seq, int(cell[3])) if kind == "ok" else []
                    rows += st
                    rows.append({
                        **base, "type": "episode",
                        "outcome": ("success" if s else "fail_verifier") if kind == "ok" else "infra_error",
                        "success": s and kind == "ok", "n_tool_attempts": len(seq), "n_llm_calls": len(seq),
                        "total_tokens": sum(x["completion"]["tokens"] for x in st), "wall_ms": 1000.0 * (1 + rep),
                        "action_sequence_canonical": seq if kind == "ok" else [],
                    })  # fmt: skip
    if mutate is not None:
        mutate(rows)
    with (d / "episodes.jsonl").open("w") as f:
        for row in rows:
            f.write(json.dumps(row, sort_keys=True) + "\n")
    (d / "schedule.json").write_text(json.dumps(sched))
    return d
