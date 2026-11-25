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
import signal
import subprocess
import sys
import threading
import time
from collections import Counter
from typing import Any

from agentvar.env.tasks import all_tasks
from agentvar.runner.context import ROOT, RunContext
from agentvar.runner.episode import EpisodeRunner, run_id_for
from agentvar.runner.sanity import parse_cell
from agentvar.seeds import H
from agentvar.tracelog.writer import read_jsonl

MAX_ATTEMPTS = 3
PAUSED = 75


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


def _row_key(row: dict[str, Any]) -> str:
    cell = row["cell"]
    return f"{row['block']}|{row['task_id']}|{cell['D']}{cell['S']}{cell['E']}|{row['rep']}"


def _resume_state(ep_path: pathlib.Path) -> tuple[set[str], Counter[str], Counter[str]]:
    done: set[str] = set()
    infra: Counter[str] = Counter()
    next_attempt: Counter[str] = Counter()
    if ep_path.exists():
        for row in read_jsonl(ep_path):
            key = _row_key(row)
            next_attempt[key] = max(next_attempt[key], row["attempt"] + 1)
            if row["type"] == "episode":
                if row["outcome"] == "infra_error":
                    infra[key] += 1
                else:
                    done.add(key)
    return done, infra, next_attempt


def _write_json(path: pathlib.Path, value: Any) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=1), encoding="utf-8")
    temporary.replace(path)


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
        self._t.join()
        self.path.write_text(f"{_now()} stopped\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--name", default=None, help="run directory name (default: config 'name')")
    ap.add_argument("--pause-at", type=float, help="monotonic deadline for starting new episodes")
    a = ap.parse_args()
    pause_requested = threading.Event()
    if a.pause_at is not None:
        signal.signal(signal.SIGINT, lambda *_: pause_requested.set())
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
        if a.pause_at is not None and schedule != build_schedule(domain, task_ids, cfg["cells"], cfg["reps"]):
            raise RuntimeError(f"saved schedule does not match {a.config}: {sched_path}")
    else:
        schedule = build_schedule(domain, task_ids, cfg["cells"], cfg["reps"])
        _write_json(sched_path, schedule)
    (out / "server_cmd.txt").write_text((ROOT / "runs/server/server_cmd.txt").read_text())
    _write_json(
        out / "config_used.json",
        {"config_path": str(a.config), "config_hash": ctx.config_hash, "git_sha": ctx.git_sha, "config": cfg},
    )
    done, infra, next_attempt = _resume_state(out / "episodes.jsonl")

    def key_of(u: dict[str, Any]) -> str:
        c = parse_cell(u["cell"])
        return f"{u['block']}|{u['task_id']}|{c.D}{c.S}{c.E}|{u['rep']}"

    runner = EpisodeRunner(ctx, out, cfg.get("load"))
    t_start = time.monotonic()
    n_new = 0

    def write_progress() -> None:
        remaining = sum(1 for unit in schedule if key_of(unit) not in done and infra[key_of(unit)] < MAX_ATTEMPTS)
        per_cell = Counter(unit["cell"] for unit in schedule if key_of(unit) in done)
        elapsed = time.monotonic() - t_start
        _write_json(
            out / "progress.json",
            {
                "time": _now(),
                "done": len(done),
                "total": len(schedule),
                "remaining": remaining,
                "per_cell_done": dict(sorted(per_cell.items())),
                "infra_error_final": sorted(x for x, n in infra.items() if n >= MAX_ATTEMPTS),
                "eta_min": round(elapsed / n_new * remaining / 60, 1) if n_new else None,
            },
        )

    try:
        with Heartbeat(out / "HEARTBEAT") as hb:
            for i, u in enumerate(schedule):
                k = key_of(u)
                if k in done:
                    continue
                if infra[k] >= MAX_ATTEMPTS:
                    continue
                if pause_requested.is_set() or (a.pause_at is not None and time.monotonic() >= a.pause_at):
                    write_progress()
                    print(f"PAUSED {len(done)}/{len(schedule)} units; resume with the same config and run name")
                    return PAUSED
                cell = parse_cell(u["cell"])
                hb.current = f"{i + 1}/{len(schedule)} {k}"
                if not server_healthy(ctx.server_url):
                    restart_server(out, ctx.server.flags_hash)
                attempt = next_attempt[k]
                # S1 can write its schedule before the first step is logged.
                while cell.S:
                    run_id = run_id_for(domain, u["block"], u["task_id"], cell, u["rep"], attempt)
                    if not (out / "bg_schedule" / f"{run_id}.json").exists():
                        break
                    attempt += 1
                ep = runner.run(tasks[u["task_id"]], cell, u["rep"], domain=domain, block=u["block"], attempt=attempt)
                if ep.outcome == "infra_error":
                    infra[k] += 1
                else:
                    done.add(k)
                n_new += 1
                print(
                    f"[{_now()}] {i + 1}/{len(schedule)} {ep.run_id}: {ep.outcome} calls={ep.n_llm_calls} "
                    f"{ep.wall_ms / 1000:.1f}s",
                    flush=True,
                )
                write_progress()
    finally:
        runner.close()
    if not n_new:
        write_progress()
    print(f"FINISHED {len(done)}/{len(schedule)} units; infra_error_final={sum(1 for n in infra.values() if n >= 3)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
