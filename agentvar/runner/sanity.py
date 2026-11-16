"""D0·S0·E0 determinism sanity check (``make sanity``; needs a running server).

Runs every configured task x rep in D0S0E0 (domain ``calib``) and checks that, per task, all reps
produce byte-identical completion texts, prompt hashes and action sequences.
Three identical outputs are NOT a proof of determinism (PROTOCOL §5); this is a gate, not a measurement.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from collections import defaultdict

from agentvar.env.tasks import all_tasks
from agentvar.runner.context import ROOT, RunContext
from agentvar.runner.episode import run_episode
from agentvar.serving.client import LlamaClient
from agentvar.tracelog.schema import Cell
from agentvar.tracelog.writer import JsonlWriter, read_jsonl


def parse_cell(label: str) -> Cell:
    return Cell(D=int(label[1]), S=int(label[3]), E=int(label[5]))  # type: ignore[arg-type]


def next_run_dir(base: pathlib.Path) -> pathlib.Path:
    base.mkdir(parents=True, exist_ok=True)
    n = 1 + max((int(p.name[3:]) for p in base.glob("run[0-9][0-9]")), default=0)
    d = base / f"run{n:02d}"
    d.mkdir()
    return d


def compare(rows: list[dict]) -> dict:
    """Group episodes by (task, cell); compare all reps within a group."""
    steps: dict[str, list[dict]] = defaultdict(list)
    eps: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        if r["type"] == "step":
            steps[r["run_id"]].append(r)
        else:
            c = r["cell"]
            eps[f"{r['task_id']}/D{c['D']}S{c['S']}E{c['E']}"].append(r)
    report = {}
    for group, task_eps in sorted(eps.items()):
        sig = {}
        for e in task_eps:
            st = sorted(steps[e["run_id"]], key=lambda s: s["llm_call_idx"])
            sig[e["rep"]] = {
                "texts": [s["completion"]["text"] for s in st],
                "prompts": [s["prompt_sha256"] for s in st],
                "actions": e["action_sequence_canonical"],
                "outcome": e["outcome"],
            }
        first = next(iter(sig.values()))
        report[group] = {
            "reps": sorted(sig),
            "identical_texts": all(v["texts"] == first["texts"] for v in sig.values()),
            "identical_prompts": all(v["prompts"] == first["prompts"] for v in sig.values()),
            "identical_actions": all(v["actions"] == first["actions"] for v in sig.values()),
            "outcomes": {k: v["outcome"] for k, v in sig.items()},
            "n_llm_calls": {k: len(v["texts"]) for k, v in sig.items()},
        }
    return report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "configs/sanity.yaml"))
    args = ap.parse_args()
    ctx = RunContext.load(args.config)
    cfg = ctx.config
    tasks = {t.task_id: t for t in all_tasks()}
    out_dir = next_run_dir(ROOT / "runs" / cfg["name"])
    client = LlamaClient(ctx.server_url)
    with JsonlWriter(out_dir / "episodes.jsonl") as w:
        for task_id in cfg["tasks"]:
            for label in cfg["cells"]:
                for rep in cfg["reps"]:
                    ep = run_episode(
                        tasks[task_id],
                        parse_cell(label),
                        rep,
                        domain=cfg["domain"],
                        block=cfg["block"],
                        ctx=ctx,
                        client=client,
                        writer=w,
                    )
                    print(f"{task_id} {label} r{rep}: {ep.outcome} calls={ep.n_llm_calls} {ep.wall_ms:.0f} ms")
    report = compare(read_jsonl(out_dir / "episodes.jsonl"))
    if all(len(v["reps"]) < 2 for v in report.values()):
        print("no group has >=2 reps; nothing to compare")
        return 0
    ok = all(v["identical_texts"] and v["identical_actions"] and v["identical_prompts"] for v in report.values())
    (out_dir / "report.json").write_text(json.dumps({"all_identical": ok, "tasks": report}, indent=2))
    print(json.dumps(report, indent=1))
    print(f"SANITY {'IDENTICAL' if ok else 'DIFFERENT'} -> {out_dir}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
