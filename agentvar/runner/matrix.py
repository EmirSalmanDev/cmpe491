"""Block runner for pilot / main / diag experiments (experiment-ops skill, PROTOCOL §5).

* Unit of work = (domain, block, task_id, cell, rep). Block = repetition index r: within block r the
  (task, cell) pairs are shuffled with ``random.Random(H(domain, "order", r))``. Blocks run in order.
* ``runs/<name>/schedule.json`` is written once and never regenerated (resume uses it).
* Resume: a unit is complete iff an episode row with a non-``infra_error`` outcome exists for it.
  ``infra_error``: the same unit is re-run with the same seeds (attempt += 1, both rows kept); after 3 attempts the
  unit is recorded in ``progress.json`` as ``infra_error_final`` and skipped.
* ``HEARTBEAT`` (ISO time + current unit) every 30 s; ``progress.json`` after every episode.
* The domain comes ONLY from the config file (review N1); pilot/main/diag/c2 require a clean git tree.
Usage: ``uv run python -m agentvar.runner.matrix --config configs/pilot.yaml``
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import random
import subprocess
import sys
import threading
import time
from collections import Counter
from typing import Any

from agentvar.env.tasks import all_tasks
from agentvar.runner.context import ROOT, RunContext
from agentvar.runner.episode import EpisodeRunner
from agentvar.runner.sanity import parse_cell
from agentvar.seeds import H
from agentvar.tracelog.writer import read_jsonl

MAX_ATTEMPTS = 3


def build_schedule(domain: str, task_ids: list[str], cells: list[str], reps: list[int]) -> list[dict[str, Any]]:
    units = []
    for r in reps:
        block = [(t, c) for t in sorted(task_ids) for c in sorted(cells)]
        random.Random(H(domain, "order", r)).shuffle(block)
        units += [{"block": r, "rep": r, "task_id": t, "cell": c} for t, c in block]
    return units


def resolve_tasks(spec: list[str] | str) -> list[str]:
    if isinstance(spec, str):  # a split name
        return [t.task_id for t in all_tasks(spec)]
    return list(spec)


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def server_healthy(url: str) -> bool:
    try:
        import httpx

        return httpx.get(url + "/health", timeout=5).status_code == 200
    except Exception:  # noqa: BLE001
        return False


def restart_server(out: pathlib.Path, expected_flags_hash: str) -> None:
    """Restart llama-server with the fixed flags; log the restart and verify the flags hash is unchanged."""
    subprocess.run([str(ROOT / "scripts/serve.sh"), "stop"], check=False)
    subprocess.run([str(ROOT / "scripts/serve.sh"), "start"], check=True)
    got = (ROOT / "runs/server/flags_hash.txt").read_text().strip()
    with open(out / "server_restarts.log", "a", encoding="utf-8") as f:
        f.write(f"{_now()} restart flags_hash={got} expected={expected_flags_hash}\n")
    if got != expected_flags_hash:
        raise RuntimeError(f"server flags hash changed after restart: {got} != {expected_flags_hash}")


class Heartbeat:
    def __init__(self, path: pathlib.Path) -> None:
        self.path = path
        self.current = "starting"
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self._stop.is_set():
            self.path.write_text(f"{_now()} {self.current}\n")
            self._stop.wait(30)

    def __enter__(self) -> Heartbeat:
        self._t.start()
        return self

    def __exit__(self, *exc: object) -> None:
        self._stop.set()
        self.path.write_text(f"{_now()} stopped\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--name", default=None, help="run directory name (default: config 'name')")
    a = ap.parse_args()
    ctx = RunContext.load(a.config)
    cfg = ctx.config
    domain = cfg["domain"]
    name = a.name or cfg["name"]
    out = ROOT / "runs" / name
    out.mkdir(parents=True, exist_ok=True)
    tasks = {t.task_id: t for t in all_tasks()}
    task_ids = resolve_tasks(cfg["tasks"])
    sched_path = out / "schedule.json"
    if sched_path.exists():
        schedule = json.loads(sched_path.read_text())
    else:
        schedule = build_schedule(domain, task_ids, cfg["cells"], cfg["reps"])
        sched_path.write_text(json.dumps(schedule, indent=1))
    (out / "server_cmd.txt").write_text((ROOT / "runs/server/server_cmd.txt").read_text())
    (out / "config_used.json").write_text(
        json.dumps(
            {"config_path": str(a.config), "config_hash": ctx.config_hash, "git_sha": ctx.git_sha, "config": cfg},
            indent=1,
        )
    )
    ep_path = out / "episodes.jsonl"

    def state() -> tuple[set[str], Counter]:
        done: set[str] = set()
        infra: Counter = Counter()
        if ep_path.exists():
            for r in read_jsonl(ep_path):
                if r["type"] != "episode":
                    continue
                key = f"{r['block']}|{r['task_id']}|{r['cell']['D']}{r['cell']['S']}{r['cell']['E']}|{r['rep']}"
                if r["outcome"] == "infra_error":
                    infra[key] += 1
                else:
                    done.add(key)
        return done, infra

    def key_of(u: dict[str, Any]) -> str:
        c = parse_cell(u["cell"])
        return f"{u['block']}|{u['task_id']}|{c.D}{c.S}{c.E}|{u['rep']}"

    runner = EpisodeRunner(ctx, out, cfg.get("load"))
    t_start = time.time()
    n_new = 0
    try:
        with Heartbeat(out / "HEARTBEAT") as hb:
            for i, u in enumerate(schedule):
                done, infra = state()
                k = key_of(u)
                if k in done:
                    continue
                if infra[k] >= MAX_ATTEMPTS:
                    continue
                cell = parse_cell(u["cell"])
                hb.current = f"{i + 1}/{len(schedule)} {k}"
                if not server_healthy(ctx.server_url):
                    restart_server(out, ctx.server.flags_hash)
                ep = runner.run(tasks[u["task_id"]], cell, u["rep"], domain=domain, block=u["block"], attempt=infra[k])
                n_new += 1
                print(
                    f"[{_now()}] {i + 1}/{len(schedule)} {ep.run_id}: {ep.outcome} calls={ep.n_llm_calls} "
                    f"{ep.wall_ms / 1000:.1f}s",
                    flush=True,
                )
                done, infra = state()
                elapsed = time.time() - t_start
                remaining = sum(1 for x in schedule if key_of(x) not in done and infra[key_of(x)] < MAX_ATTEMPTS)
                per_cell = Counter(x["cell"] for x in schedule if key_of(x) in done)
                (out / "progress.json").write_text(
                    json.dumps(
                        {
                            "time": _now(),
                            "done": len(done),
                            "total": len(schedule),
                            "remaining": remaining,
                            "per_cell_done": dict(sorted(per_cell.items())),
                            "infra_error_final": sorted(x for x, n in infra.items() if n >= MAX_ATTEMPTS),
                            "eta_min": round(elapsed / max(n_new, 1) * remaining / 60, 1),
                        },
                        indent=1,
                    )
                )
    finally:
        runner.close()
    done, infra = state()
    print(f"FINISHED {len(done)}/{len(schedule)} units; infra_error_final={sum(1 for n in infra.values() if n >= 3)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
