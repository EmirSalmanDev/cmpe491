"""Integrity check of a block run (``make check-integrity BLOCK=<name>``) -> runs/<name>/INTEGRITY.md + integrity.json.

Checks: expected vs present units (no missing / duplicate completed units), seeds equal the H(...) recomputation
(CRN), provenance constants (config_hash, git_sha, model sha, flags_hash) uniform, S1 closed-loop load rule
(loaded share overall and in the second half of episodes >= 80 %, E0/E1 mean-active difference <= 0.25),
S0 share of focal calls with >1 processing slot, outcome distribution per cell, infra_error counts, timings.
Non-zero exit if any hard check fails.
"""

from __future__ import annotations

import argparse
import json
import statistics as st
import sys
from collections import Counter, defaultdict
from typing import Any

from agentvar.runner.context import ROOT
from agentvar.seeds import decode_seed, episode_seeds
from agentvar.tracelog.writer import read_jsonl


def _cell(r: dict) -> str:
    c = r["cell"]
    return f"D{c['D']}S{c['S']}E{c['E']}"


def _q(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def check(name: str) -> tuple[dict[str, Any], bool]:
    d = ROOT / "runs" / name
    schedule = json.loads((d / "schedule.json").read_text())
    rows = read_jsonl(d / "episodes.jsonl")
    eps = [r for r in rows if r["type"] == "episode"]
    steps = [r for r in rows if r["type"] == "step"]
    rep: dict[str, Any] = {"block": name}
    ok = True

    def key(r: dict) -> tuple:
        return (r["block"], r["task_id"], _cell(r), r["rep"])

    expected = {(u["block"], u["task_id"], u["cell"], u["rep"]) for u in schedule}
    completed = Counter(key(e) for e in eps if e["outcome"] != "infra_error")
    infra = Counter(key(e) for e in eps if e["outcome"] == "infra_error")
    rep["units_expected"] = len(expected)
    rep["units_completed"] = len(completed)
    rep["missing"] = sorted(map(list, expected - set(completed)))
    rep["duplicates"] = sorted(list(k) for k, n in completed.items() if n > 1)
    rep["unexpected"] = sorted(map(list, set(completed) - expected))
    rep["infra_error_rows"] = sum(infra.values())
    ok &= not rep["missing"] and not rep["duplicates"] and not rep["unexpected"]

    bad_seeds = []
    for e in eps:
        s = episode_seeds(e["domain"], e["task_id"], e["rep"])
        if e["seeds"]["env"] != s["env"] or e["seeds"]["bg"] != s["bg"]:
            bad_seeds.append(e["run_id"])
    for s_ in steps:
        if s_["seeds"]["decode_call"] != decode_seed(s_["domain"], s_["task_id"], s_["rep"], s_["llm_call_idx"]):
            bad_seeds.append(s_["run_id"])
    rep["seed_mismatches"] = sorted(set(bad_seeds))
    ok &= not bad_seeds

    prov = {
        f: sorted({json.dumps(r[f], sort_keys=True) for r in rows})
        for f in ("config_hash", "git_sha", "model", "server", "domain")
    }
    rep["provenance"] = {f: [json.loads(v) for v in vals] for f, vals in prov.items()}
    rep["provenance_uniform"] = all(len(v) == 1 for v in prov.values())
    rep["git_dirty"] = any(str(g).endswith("-dirty") for g in rep["provenance"]["git_sha"])
    ok &= rep["provenance_uniform"] and not rep["git_dirty"]

    # Interrupted attempts have no episode summary. Verify their seeds and
    # provenance above, but measure realised load on recorded episodes.
    episode_ids = {e["run_id"] for e in eps}
    episode_steps = [s for s in steps if s["run_id"] in episode_ids]
    n_calls = Counter(s_["run_id"] for s_ in episode_steps)
    load: dict[str, dict[str, list]] = defaultdict(lambda: {"loaded": [], "late": [], "mean": [], "gt1": []})
    for s_ in episode_steps:
        smp = s_["serving"].get("active_slots_samples") or []
        if not smp:
            continue
        k = f"S{s_['cell']['S']}E{s_['cell']['E']}"
        load[k]["loaded"].append(st.median(smp) >= 2)
        load[k]["gt1"].append(max(smp) > 1)
        load[k]["mean"].append(st.mean(smp))
        if s_["llm_call_idx"] >= n_calls[s_["run_id"]] / 2:
            load[k]["late"].append(st.median(smp) >= 2)
    rep["load"] = {
        k: {
            "n_calls": len(v["loaded"]),
            "frac_loaded": sum(v["loaded"]) / len(v["loaded"]),
            "frac_loaded_second_half": sum(v["late"]) / len(v["late"]) if v["late"] else None,
            "frac_any_gt1": sum(v["gt1"]) / len(v["gt1"]),
            "mean_active": st.mean(v["mean"]),
        }
        for k, v in sorted(load.items())
    }
    s1 = [v for k, v in rep["load"].items() if k.startswith("S1")]
    s0 = [v for k, v in rep["load"].items() if k.startswith("S0")]
    rule = {}
    if s1:
        rule["s1_loaded_ge_0.8"] = all(v["frac_loaded"] >= 0.8 for v in s1)
        rule["s1_second_half_ge_0.8"] = all((v["frac_loaded_second_half"] or 0) >= 0.8 for v in s1)
        if "S1E0" in rep["load"] and "S1E1" in rep["load"]:
            rule["s1_E_mean_diff_le_0.25"] = (
                abs(rep["load"]["S1E1"]["mean_active"] - rep["load"]["S1E0"]["mean_active"]) <= 0.25
            )
    if s0:
        rule["s0_no_concurrency"] = all(v["frac_any_gt1"] == 0 for v in s0)
    rep["load_rule"] = rule
    ok &= all(rule.values())

    by_cell: dict[str, Counter] = defaultdict(Counter)
    for e in eps:
        by_cell[_cell(e)][e["outcome"]] += 1
    rep["outcomes_by_cell"] = {k: dict(v) for k, v in sorted(by_cell.items())}
    walls: dict[str, list[float]] = defaultdict(list)
    for e in eps:
        walls[f"S{e['cell']['S']}"].append(e["wall_ms"] / 1000)
    rep["episode_wall_s"] = {
        k: {"mean": st.mean(v), "median": st.median(v), "p95": _q(v, 0.95), "n": len(v)}
        for k, v in sorted(walls.items())
    }
    rep["bg_schedule_exhausted"] = sum(1 for e in eps if e.get("load", {}).get("bg_schedule_exhausted"))
    rep["ok"] = bool(ok)
    return rep, bool(ok)


def to_md(rep: dict[str, Any]) -> str:
    lines = [f"# INTEGRITY — {rep['block']}", "", f"**Sonuç: {'OK' if rep['ok'] else 'FAIL'}**", ""]
    lines.append(
        f"- Birimler: beklenen {rep['units_expected']}, tamamlanan {rep['units_completed']}, "
        f"eksik {len(rep['missing'])}, yinelenen {len(rep['duplicates'])}, beklenmeyen {len(rep['unexpected'])}; "
        f"infra_error satırı {rep['infra_error_rows']}"
    )
    lines.append(f"- Seed uyuşmazlığı: {len(rep['seed_mismatches'])}")
    lines.append(f"- Köken sabitleri tek değerli: {rep['provenance_uniform']}; kirli git: {rep['git_dirty']}")
    lines.append(f"- Yük kuralı: {rep['load_rule']}")
    lines.append(f"- arka plan takvimi tükenen episod: {rep['bg_schedule_exhausted']}")
    lines += [
        "",
        "| S·E | odak çağrı | yüklü pay | ikinci yarı | >1 slot payı | ort. aktif |",
        "|---|---|---|---|---|---|",
    ]
    for k, v in rep["load"].items():
        sh = v["frac_loaded_second_half"]
        lines.append(
            f"| {k} | {v['n_calls']} | {v['frac_loaded']:.3f} | {'—' if sh is None else f'{sh:.3f}'} | "
            f"{v['frac_any_gt1']:.3f} | {v['mean_active']:.2f} |"
        )
    lines += ["", "| hücre | sonuçlar |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in rep["outcomes_by_cell"].items()]
    lines += ["", "| S | ort. s | medyan s | p95 s | n |", "|---|---|---|---|---|"]
    lines += [
        f"| {k} | {v['mean']:.1f} | {v['median']:.1f} | {v['p95']:.1f} | {v['n']} |"
        for k, v in rep["episode_wall_s"].items()
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("block")
    a = ap.parse_args()
    rep, ok = check(a.block)
    d = ROOT / "runs" / a.block
    (d / "integrity.json").write_text(json.dumps(rep, indent=1, sort_keys=True))
    (d / "INTEGRITY.md").write_text(to_md(rep), encoding="utf-8")
    print(to_md(rep))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
