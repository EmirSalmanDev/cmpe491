"""Summarise the Phase 2 calibration runs (runs/calib/*) -> results/calib/summary.json + docs/figs/calib_*.png.

Every number in docs/CALIBRATION.md comes from summary.json (rendered by agentvar.reports.calib_doc).
"""

from __future__ import annotations

import json
import statistics as st
from collections import defaultdict
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from agentvar.runner.context import ROOT  # noqa: E402
from agentvar.tracelog.writer import read_jsonl  # noqa: E402

CALIB = ROOT / "runs" / "calib"
OUT = ROOT / "results" / "calib"
FIGS = ROOT / "docs" / "figs"


def _load(check: str) -> tuple[list[dict], list[dict]]:
    p = CALIB / check / "episodes.jsonl"
    if not p.exists():
        return [], []
    rows = read_jsonl(p)
    return [r for r in rows if r["type"] == "episode"], [r for r in rows if r["type"] == "step"]


def _cell(r: dict) -> str:
    c = r["cell"]
    return f"D{c['D']}S{c['S']}E{c['E']}"


def _signatures(eps: list[dict], steps: list[dict]) -> dict[tuple[str, str, int], list[dict]]:
    """(task, cell, rep) -> list of {block, texts, actions, outcome}."""
    by_run: dict[str, list[dict]] = defaultdict(list)
    for s in steps:
        by_run[s["run_id"]].append(s)
    out: dict[tuple[str, str, int], list[dict]] = defaultdict(list)
    for e in eps:
        st_ = sorted(by_run[e["run_id"]], key=lambda s: s["llm_call_idx"])
        out[(e["task_id"], _cell(e), e["rep"])].append(
            {
                "block": e["block"],
                "texts": [s["completion"]["text"] for s in st_],
                "actions": e["action_sequence_canonical"],
                "outcome": e["outcome"],
                "wall_ms": e["wall_ms"],
            }
        )
    return out


def repeat_table(check: str) -> list[dict[str, Any]]:
    eps, steps = _load(check)
    rows = []
    for (task, cell, rep), sigs in sorted(_signatures(eps, steps).items()):
        rows.append(
            {
                "task": task,
                "cell": cell,
                "rep": rep,
                "n": len(sigs),
                "distinct_texts": len({json.dumps(s["texts"]) for s in sigs}),
                "distinct_actions": len({json.dumps(s["actions"]) for s in sigs}),
                "outcomes": dict(sorted(_count(s["outcome"] for s in sigs).items())),
            }
        )
    return rows


def _count(xs) -> dict[str, int]:
    d: dict[str, int] = defaultdict(int)
    for x in xs:
        d[x] += 1
    return dict(d)


def cross_compare(check_a: str, check_b: str) -> list[dict[str, Any]]:
    """For every (task, cell, rep) present in both checks: are ALL runs of both checks text-identical?"""
    sa = _signatures(*_load(check_a))
    sb = _signatures(*_load(check_b))
    rows = []
    for key in sorted(set(sa) & set(sb)):
        ta = {json.dumps(s["texts"]) for s in sa[key]}
        tb = {json.dumps(s["texts"]) for s in sb[key]}
        aa = {json.dumps(s["actions"]) for s in sa[key]}
        ab = {json.dumps(s["actions"]) for s in sb[key]}
        rows.append(
            {
                "task": key[0],
                "cell": key[1],
                "rep": key[2],
                "n_a": len(sa[key]),
                "n_b": len(sb[key]),
                "texts_identical": ta == tb and len(ta) == 1,
                "actions_identical": aa == ab and len(aa) == 1,
                "outcomes_a": _count(s["outcome"] for s in sa[key]),
                "outcomes_b": _count(s["outcome"] for s in sb[key]),
            }
        )
    return rows


def single_summary(check: str) -> dict[str, Any]:
    p = CALIB / check / "calls.jsonl"
    if not p.exists():
        return {}
    rows = read_jsonl(p)
    by_prompt: dict[int, list[dict]] = defaultdict(list)
    for r in rows:
        by_prompt[r["prompt_idx"]].append(r)
    out: dict[str, Any] = {"n_prompts": len(by_prompt)}
    if check.startswith("history") or check.startswith("overlap"):
        labels = ["D0_short", "D0_long"] if check.startswith("history") else ["D0_ov_t0", "D0_ov_stagger"]
        for lab in labels + ["none_repeat"]:
            same = 0
            for v in by_prompt.values():
                ref = v[0]["text"]
                cmp = v[3]["text"] if lab == "none_repeat" else next(x["text"] for x in v if x["label"] == lab)
                same += cmp == ref
            out[f"identical_{lab}_vs_none"] = same
        out["all_identical"] = sum(len({x["text"] for x in v}) == 1 for v in by_prompt.values())
    elif check == "nprobs":
        for d in ("D0", "D1"):
            same_np = same_rep = 0
            for v in by_prompt.values():
                vv = [x for x in v if x["decoding"] == d]  # order: np5, np0, np5
                same_np += vv[0]["text"] == vv[1]["text"]
                same_rep += vv[0]["text"] == vv[2]["text"]
            out[f"{d}_np5_vs_np0_identical"] = same_np
            out[f"{d}_np5_vs_np5_identical"] = same_rep
    return out


def replay_compare(a: str, b: str) -> dict[str, Any]:
    pa, pb = CALIB / a / "calls.jsonl", CALIB / b / "calls.jsonl"
    if not (pa.exists() and pb.exists()):
        return {}
    ra = {(r["prompt_sha256"], r["label"]): r["text"] for r in read_jsonl(pa)}
    rb = {(r["prompt_sha256"], r["label"]): r["text"] for r in read_jsonl(pb)}
    out: dict[str, Any] = {}
    for lab in ("D0", "D1"):
        keys = [k for k in ra if k[1] == lab and k in rb]
        out[f"{lab}_n"] = len(keys)
        out[f"{lab}_identical"] = sum(ra[k] == rb[k] for k in keys)
    return out


def load_summary(check: str) -> dict[str, Any]:
    eps, steps = _load(check)
    if not eps:
        return {}
    med_ge2 = all_ge2 = n_calls = 0
    any_gt1 = 0
    means: list[float] = []
    hist: dict[int, int] = defaultdict(int)
    for s in steps:
        smp = s["serving"].get("active_slots_samples") or []
        if not smp:
            continue
        n_calls += 1
        med_ge2 += st.median(smp) >= 2
        all_ge2 += min(smp) >= 2
        any_gt1 += max(smp) > 1
        means.append(st.mean(smp))
        for x in smp:
            hist[x] += 1
    bg_rows = read_jsonl(CALIB / check / "bg.jsonl") if (CALIB / check / "bg.jsonl").exists() else []
    waits = [r["queue_wait_ms"] for r in bg_rows if r["queue_wait_ms"] is not None]
    return {
        "n_episodes": len(eps),
        "n_focal_calls": n_calls,
        "frac_calls_median_ge2": med_ge2 / n_calls if n_calls else None,
        "frac_calls_all_ge2": all_ge2 / n_calls if n_calls else None,
        "frac_calls_any_gt1": any_gt1 / n_calls if n_calls else None,
        "mean_active_slots": st.mean(means) if means else None,
        "slot_sample_hist": dict(sorted(hist.items())),
        "episode_wall_s_mean": st.mean(e["wall_ms"] for e in eps) / 1000,
        "episode_wall_s_max": max(e["wall_ms"] for e in eps) / 1000,
        "n_bg_requests": len(bg_rows),
        "n_bg_errors": sum(1 for r in bg_rows if r["error"]),
        "bg_queue_wait_ms_median": st.median(waits) if waits else None,
        "drain_s_mean": st.mean(e["load"].get("drain_s", 0) for e in eps),
        "outcomes": _count(e["outcome"] for e in eps),
    }


def closed_load_check(check: str = "load_closed") -> dict[str, Any]:
    """Pre-registered closed-loop acceptance rule (DECISIONS 2026-11-17): overall / second-half loaded share,
    mean active slots by E level, duration vs S0 at the same E."""
    eps, steps = _load(check)
    if not eps:
        return {}
    n_calls_ep = _count(s["run_id"] for s in steps)
    by_e: dict[int, dict[str, list]] = defaultdict(lambda: {"loaded": [], "late": [], "mean": []})
    for s in steps:
        smp = s["serving"].get("active_slots_samples") or []
        if not smp:
            continue
        e = s["cell"]["E"]
        loaded = st.median(smp) >= 2
        by_e[e]["loaded"].append(loaded)
        by_e[e]["mean"].append(st.mean(smp))
        if s["llm_call_idx"] >= n_calls_ep[s["run_id"]] / 2:
            by_e[e]["late"].append(loaded)
    s0 = {0: _load("load_s0")[0], 1: _load("load_s0_e1")[0]}
    out: dict[str, Any] = {"by_E": {}}
    all_loaded, all_late = [], []
    for e, d in sorted(by_e.items()):
        wall = [x["wall_ms"] for x in eps if x["cell"]["E"] == e]
        ref = [x["wall_ms"] for x in s0[e]]
        out["by_E"][f"E{e}"] = {
            "n_calls": len(d["loaded"]),
            "frac_loaded": sum(d["loaded"]) / len(d["loaded"]),
            "frac_loaded_second_half": sum(d["late"]) / len(d["late"]) if d["late"] else None,
            "mean_active_slots": st.mean(d["mean"]),
            "wall_s_mean": st.mean(wall) / 1000,
            "wall_ratio_vs_s0_same_E": (st.mean(wall) / st.mean(ref)) if ref else None,
        }
        all_loaded += d["loaded"]
        all_late += d["late"]
    be = out["by_E"]
    out["frac_loaded_all"] = sum(all_loaded) / len(all_loaded)
    out["frac_loaded_second_half_all"] = sum(all_late) / len(all_late) if all_late else None
    out["mean_active_diff_E1_minus_E0"] = (
        be["E1"]["mean_active_slots"] - be["E0"]["mean_active_slots"] if {"E0", "E1"} <= set(be) else None
    )
    ratios = [v["wall_ratio_vs_s0_same_E"] for v in be.values() if v["wall_ratio_vs_s0_same_E"] is not None]
    out["criteria"] = {
        "a_frac_loaded_ge_0.8": out["frac_loaded_all"] >= 0.8,
        "b_second_half_ge_0.8": (out["frac_loaded_second_half_all"] or 0) >= 0.8,
        "c_E_mean_active_diff_le_0.25": out["mean_active_diff_E1_minus_E0"] is not None
        and abs(out["mean_active_diff_E1_minus_E0"]) <= 0.25,
        "d_wall_ratio_le_2": bool(ratios) and max(ratios) <= 2.0,
    }
    out["accepted"] = all(out["criteria"].values())
    bg = read_jsonl(CALIB / check / "bg.jsonl") if (CALIB / check / "bg.jsonl").exists() else []
    out["n_bg_requests"] = len(bg)
    out["n_bg_errors"] = sum(1 for r in bg if r["error"])
    return out


def chosen_token_logprobs(check: str = "load_s0") -> dict[str, Any]:
    """Distribution of the chosen-token logprob over all generated tokens of D0 focal calls (review L6)."""
    lps = [t[1] for s in _load(check)[1] for t in s["completion"]["top_logprobs"]]
    if not lps:
        return {}
    lps.sort()
    return {
        "n_tokens": len(lps),
        "median": st.median(lps),
        "p05": lps[int(0.05 * len(lps))],
        "min": lps[0],
        "frac_gt_minus_0.01": sum(1 for x in lps if x > -0.01) / len(lps),
    }


def poisson_burst_share(check: str = "load_r0.05") -> dict[str, Any]:
    """Share of background requests that were the t=0 burst (review L6)."""
    p = CALIB / check / "bg.jsonl"
    if not p.exists():
        return {}
    rows = read_jsonl(p)
    return {"n_bg": len(rows), "n_at_t0": sum(1 for r in rows if r["nominal_s"] == 0)}


def thermal(check: str = "repeats") -> dict[str, Any]:
    eps, steps = _load(check)
    tps = [s["serving"]["timings"].get("predicted_per_second") for s in steps]
    tps = [x for x in tps if x]
    if not tps:
        return {}
    k = max(1, len(tps) // 10)
    FIGS.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(6, 3))
    ax.plot(range(len(tps)), tps, lw=0.8)
    ax.set_xlabel("focal LLM call (run order)")
    ax.set_ylabel("generation tok/s")
    ax.set_title("S0 focal calls, 'repeats' check")
    fig.tight_layout()
    fig.savefig(FIGS / "calib_thermal.png", dpi=130)
    plt.close(fig)
    return {
        "n_calls": len(tps),
        "tok_s_first_decile_mean": st.mean(tps[:k]),
        "tok_s_last_decile_mean": st.mean(tps[-k:]),
        "tok_s_min": min(tps),
        "tok_s_max": max(tps),
    }


def load_figure(summaries: dict[str, dict]) -> None:
    FIGS.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(6, 3))
    width = 0.2
    names = [n for n in summaries if summaries[n]]
    for i, n in enumerate(names):
        h = summaries[n]["slot_sample_hist"]
        tot = sum(h.values())
        xs = [int(x) for x in h]
        ax.bar([x + (i - (len(names) - 1) / 2) * width for x in xs], [h[x] / tot for x in h], width=width, label=n)
    ax.set_xticks(range(0, 5))
    ax.set_xlabel("processing slots during focal call (/slots samples)")
    ax.set_ylabel("share of samples")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIGS / "calib_load.png", dpi=130)
    plt.close(fig)


def main() -> None:
    loads = {n: load_summary(n) for n in ("load_s0", "load_r0.05", "load_r0.1", "load_r0.2", "load_closed")}
    s0_wall = (loads.get("load_s0") or {}).get("episode_wall_s_mean")
    for v in loads.values():
        if v and s0_wall:
            v["wall_ratio_vs_s0"] = v["episode_wall_s_mean"] / s0_wall
    load_figure(loads)
    summary = {
        "c_repeats": repeat_table("repeats"),
        "d_nprobs_single": single_summary("nprobs"),
        "d_nprobs0_vs_repeats": cross_compare("nprobs0", "repeats"),
        "b_history_single": single_summary("history"),
        "mech_overlap_single": single_summary("overlap"),
        "a_parallel1_vs_repeats": cross_compare("parallel1", "repeats"),
        "a_replay_p1_vs_p4": replay_compare("replay_p1", "replay_p4"),
        "e_load": loads,
        "e_s1_vs_s0_d0_texts": [
            {"rate": n, **row} for n in ("load_r0.05", "load_r0.1", "load_r0.2", "load_closed") for row in _s1_vs_s0(n)
        ],
        "thermal": thermal(),
        "e_closed_loop": closed_load_check(),
        "chosen_token_logprob_s0": chosen_token_logprobs(),
        "poisson_burst": {n: poisson_burst_share(n) for n in ("load_r0.05", "load_r0.1", "load_r0.2")},
        "lp_drift_s1_vs_s0": {
            n: logprob_drift(n, ("load_s0", "load_s0_e1"))
            for n in ("load_r0.05", "load_r0.1", "load_r0.2", "load_closed")
        },
        "lp_drift_idle_repeats": repeat_drift(),
        "lp_drift_overlap_single": overlap_drift(),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, sort_keys=True))
    print(json.dumps(summary, indent=1, sort_keys=True)[:6000])


def _lp_diff(a: list, b: list) -> float:
    """Max |logprob difference| over aligned generated tokens (chosen + top-k candidates by position)."""
    d = 0.0
    for x, y in zip(a, b, strict=False):
        d = max(d, abs(x[1] - y[1]))
        for cx, cy in zip(x[2], y[2], strict=False):
            if cx[0] == cy[0]:
                d = max(d, abs(cx[1] - cy[1]))
    return d


def logprob_drift(check: str, ref_checks: tuple[str, ...]) -> dict[str, Any]:
    """Numeric drift of D0 focal-call logprobs at S1 vs the S0 run with the same (task, D, E, rep, call index),
    restricted to calls whose prompts are identical (prompt_sha256). First run of each key is used."""

    def calls(chks: tuple[str, ...]) -> dict[tuple, dict]:
        out: dict[tuple, dict] = {}
        for chk in chks:
            for srow in _load(chk)[1]:
                c = srow["cell"]
                if c["D"] != 0:
                    continue
                key = (srow["task_id"], c["E"], srow["rep"], srow["llm_call_idx"])
                if key not in out or srow["block"] < out[key]["block"]:
                    out[key] = srow
        return out

    a, b = calls((check,)), calls(ref_checks)
    diffs = []
    for k in sorted(set(a) & set(b)):
        if a[k]["prompt_sha256"] != b[k]["prompt_sha256"]:
            continue
        diffs.append(_lp_diff(a[k]["completion"]["top_logprobs"], b[k]["completion"]["top_logprobs"]))
    return {
        "n_calls": len(diffs),
        "n_nonzero": sum(1 for d in diffs if d > 0),
        "median_max_abs_diff": st.median(diffs) if diffs else None,
        "max_abs_diff": max(diffs) if diffs else None,
    }


def repeat_drift(check: str = "repeats") -> dict[str, Any]:
    """Control: logprob drift between block 0 and later blocks of identical idle D0 runs."""
    by: dict[tuple, list[dict]] = defaultdict(list)
    for srow in _load(check)[1]:
        if _cell(srow) == "D0S0E0":
            by[(srow["task_id"], srow["rep"], srow["llm_call_idx"])].append(srow)
    diffs = []
    for rows in by.values():
        rows.sort(key=lambda r: r["block"])
        diffs += [_lp_diff(rows[0]["completion"]["top_logprobs"], r["completion"]["top_logprobs"]) for r in rows[1:]]
    return {"n_pairs": len(diffs), "n_nonzero": sum(1 for d in diffs if d > 0), "max_abs_diff": max(diffs, default=0)}


def overlap_drift() -> dict[str, Any]:
    p = CALIB / "overlap" / "calls.jsonl"
    if not p.exists():
        return {}
    by: dict[int, dict[int, dict]] = defaultdict(dict)
    for r in read_jsonl(p):
        by[r["prompt_idx"]][r["variant_idx"]] = r
    out: dict[str, Any] = {}
    for k, lab in ((1, "ov_t0"), (2, "ov_stagger"), (3, "idle_repeat")):
        ds = [_lp_diff(v[0]["top_logprobs"], v[k]["top_logprobs"]) for v in by.values()]
        out[lab] = {"n": len(ds), "n_nonzero": sum(1 for d in ds if d > 0), "max_abs_diff": max(ds, default=0)}
    out["note"] = "first 3 generated tokens only (top_logprobs truncated to 3 positions in single-call logs)"
    return out


def _s1_vs_s0(check: str) -> list[dict[str, Any]]:
    """Calibration-domain observation only: D0 focal texts at S1 vs S0 for the same (task, rep)."""
    s1 = _signatures(*_load(check))
    s0 = {**_signatures(*_load("load_s0")), **_signatures(*_load("load_s0_e1"))}
    rows = []
    for (task, cell, rep), sigs in sorted(s1.items()):
        ref = s0.get((task, cell.replace("S1", "S0"), rep))
        if not ref:
            continue
        rows.append(
            {
                "task": task,
                "cell": cell,
                "rep": rep,
                "texts_identical": sigs[0]["texts"] == ref[0]["texts"],
                "actions_identical": sigs[0]["actions"] == ref[0]["actions"],
                "first_diff_call": next(
                    (i for i, (x, y) in enumerate(zip(sigs[0]["texts"], ref[0]["texts"], strict=False)) if x != y),
                    None,
                ),
                "outcome_s1": sigs[0]["outcome"],
                "outcome_s0": ref[0]["outcome"],
            }
        )
    return rows


if __name__ == "__main__":
    main()
