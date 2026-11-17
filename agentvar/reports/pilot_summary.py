"""Summarise the Phase 4 runs (runs/pilot, runs/difficulty, runs/loadcheck) -> results/pilot/*.json.

Outputs: summary.json (success tables, V per cell (descriptive, pilot tasks), durations, main-run estimate,
ceiling/floor tasks, integrity verdicts) and task_p.json (24 main-task base success probabilities for the
interval-method simulation; (k + 0.5) / (n + 1) over the difficulty-calibration runs).
Pilot-domain data are never used in the confirmatory analysis.
"""

from __future__ import annotations

import json
import statistics as st
from collections import defaultdict
from typing import Any

from agentvar.runner.context import ROOT
from agentvar.tracelog.writer import read_jsonl

OUT = ROOT / "results" / "pilot"
CELLS = ["D0S0E0", "D0S0E1", "D0S1E0", "D0S1E1", "D1S0E0", "D1S0E1", "D1S1E0", "D1S1E1"]


def _cell(r: dict) -> str:
    c = r["cell"]
    return f"D{c['D']}S{c['S']}E{c['E']}"


def _eps(name: str) -> list[dict]:
    p = ROOT / "runs" / name / "episodes.jsonl"
    if not p.exists():
        return []
    return [r for r in read_jsonl(p) if r["type"] == "episode" and r["outcome"] != "infra_error"]


def _v(k: int, r: int) -> float | None:
    return None if r < 2 else 2 * k * (r - k) / (r * (r - 1))


def _q(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def success_table(eps: list[dict]) -> dict[str, dict[str, list[int]]]:
    t: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for e in eps:
        x = t[e["task_id"]][_cell(e)]
        x[0] += int(e["success"])
        x[1] += 1
    return {k: dict(v) for k, v in sorted(t.items())}


def effective_s(e: dict) -> float:
    ld = e.get("load") or {}
    extra = sum(ld.get(k, 0) or 0 for k in ("idle_wait_before_s", "idle_wait_after_s", "drain_s"))
    extra += ld.get("lead_s", 0) or 0 if e["cell"]["S"] == 1 else 0
    return e["wall_ms"] / 1000 + extra


def action_distance_by_cell(eps: list[dict]) -> dict[str, float]:
    from rapidfuzz.distance import Levenshtein

    groups: dict[tuple, list[list[str]]] = defaultdict(list)
    for e in eps:
        groups[(e["task_id"], _cell(e))].append(e["action_sequence_canonical"])
    per_cell: dict[str, list[float]] = defaultdict(list)
    for (_task, cell), seqs in groups.items():
        ds = []
        for i in range(len(seqs)):
            for j in range(i + 1, len(seqs)):
                a, b = seqs[i], seqs[j]
                m = max(len(a), len(b))
                ds.append(0.0 if m == 0 else Levenshtein.distance(a, b) / m)
        if ds:
            per_cell[cell].append(st.mean(ds))
    return {c: st.mean(v) for c, v in sorted(per_cell.items())}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pilot, diff, lc = _eps("pilot"), _eps("difficulty"), _eps("loadcheck")
    s: dict[str, Any] = {}
    pt = success_table(pilot)
    s["pilot_success"] = pt
    vcell: dict[str, list[float]] = defaultdict(list)
    for _task, cells in pt.items():
        for c, (k, n) in cells.items():
            v = _v(k, n)
            if v is not None:
                vcell[c].append(v)
    s["pilot_V_by_cell"] = {c: st.mean(v) for c, v in sorted(vcell.items())}
    s["pilot_success_rate_by_cell"] = {
        c: sum(pt[t][c][0] for t in pt if c in pt[t]) / max(1, sum(pt[t][c][1] for t in pt if c in pt[t]))
        for c in CELLS
    }
    s["pilot_action_distance_by_cell"] = action_distance_by_cell(pilot)
    v = s["pilot_V_by_cell"]
    if all(c in v for c in ("D0S1E1", "D0S0E1", "D0S1E0", "D0S0E0")):
        s["pilot_theta_descriptive"] = (v["D0S1E1"] - v["D0S0E1"]) - (v["D0S1E0"] - v["D0S0E0"])
    s["pilot_outcomes"] = dict(sorted(_count(e["outcome"] for e in pilot).items()))

    dt = success_table(diff)
    s["difficulty_success"] = dt
    per_task = {t: [sum(x[0] for x in c.values()), sum(x[1] for x in c.values())] for t, c in dt.items()}
    s["difficulty_per_task"] = per_task
    tot_k = sum(k for k, _ in per_task.values())
    tot_n = sum(n for _, n in per_task.values())
    s["difficulty_overall_success"] = tot_k / tot_n if tot_n else None
    s["difficulty_by_cell"] = {
        c: sum(dt[t][c][0] for t in dt if c in dt[t]) / max(1, sum(dt[t][c][1] for t in dt if c in dt[t]))
        for c in ("D0S0E0", "D1S0E1")
    }
    s["ceiling_tasks"] = sorted(t for t, (k, n) in per_task.items() if n and k == n)
    s["floor_tasks"] = sorted(t for t, (k, n) in per_task.items() if n and k == 0)
    s["difficulty_outcomes"] = dict(sorted(_count(e["outcome"] for e in diff).items()))
    if per_task:
        (OUT / "task_p.json").write_text(
            json.dumps(
                {
                    "source": "runs/difficulty (domain pilot), (k+0.5)/(n+1) over D0S0E0+D1S0E1 x 2 reps",
                    "task_ids": sorted(per_task),
                    "p": [(per_task[t][0] + 0.5) / (per_task[t][1] + 1) for t in sorted(per_task)],
                },
                indent=1,
            )
        )

    allp = pilot + diff + lc
    eff: dict[str, list[float]] = defaultdict(list)
    for e in allp:
        eff[f"S{e['cell']['S']}"].append(effective_s(e))
    s["episode_effective_s"] = {
        k: {"mean": st.mean(x), "p95": _q(x, 0.95), "n": len(x)} for k, x in sorted(eff.items())
    }
    if "S0" in eff and "S1" in eff:
        per_ep = (st.mean(eff["S0"]) + st.mean(eff["S1"])) / 2
        s["main_estimate_hours"] = {f"r{r}": 24 * 8 * r * per_ep / 3600 for r in (4, 6)}
        s["s1_over_s0_duration"] = st.mean(eff["S1"]) / st.mean(eff["S0"])
    integ = {}
    for name in ("pilot", "difficulty", "loadcheck"):
        p = ROOT / "runs" / name / "integrity.json"
        if p.exists():
            j = json.loads(p.read_text())
            integ[name] = {"ok": j["ok"], "load_rule": j["load_rule"], "load": j["load"]}
    s["integrity"] = integ
    (OUT / "summary.json").write_text(json.dumps(s, indent=1, sort_keys=True))
    print(json.dumps({k: s[k] for k in s if not k.endswith("_success")}, indent=1, sort_keys=True)[:5000])


def _count(xs) -> dict[str, int]:
    d: dict[str, int] = defaultdict(int)
    for x in xs:
        d[x] += 1
    return dict(d)


if __name__ == "__main__":
    main()
