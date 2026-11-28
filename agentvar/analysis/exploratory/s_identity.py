"""EXPLORATORY (not preregistered): how often does an S1 run reproduce its CRN-paired S0 run exactly?

For each D level and each (task, E, rep): compare S1 vs S0 completion texts (per LLM call), action sequences and
outcomes; and, for D0 calls with identical prompts, the max |logprob| difference over the returned top-k
(pre-grammar distribution). Also broken down by E level and listed per changed pair (task, E, rep, outcome
direction), because changes cluster within tasks (review M3): the pooled upper bound assumes independent pairs and
is therefore optimistic. Output: <out>/exploratory/s_identity.json. Label: exploratory.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import statistics as st
from collections import defaultdict

from agentvar.tracelog.writer import read_jsonl


def _lp_diff(a: list, b: list) -> float:
    d = 0.0
    for x, y in zip(a, b, strict=False):
        d = max(d, abs(x[1] - y[1]))
        for cx, cy in zip(x[2], y[2], strict=False):
            if cx[0] == cy[0]:
                d = max(d, abs(cx[1] - cy[1]))
    return d


def _cp_upper(k: int, n: int, alpha: float = 0.05) -> float | None:
    """One-sided (1-alpha) Clopper-Pearson upper bound for k/n."""
    if n == 0:
        return None
    if k >= n:
        return 1.0
    from scipy.stats import beta

    return float(beta.ppf(1 - alpha, k + 1, n - k))


def analyse(data: pathlib.Path) -> dict:
    rows = read_jsonl(data / "episodes.jsonl")
    eps = {}
    by_run: dict[str, list] = defaultdict(list)
    for r in rows:
        c = r["cell"]
        k = (r["task_id"], c["D"], c["S"], c["E"], r["rep"])
        if r["type"] == "episode" and r["outcome"] != "infra_error":
            if k not in eps or r["attempt"] >= eps[k]["attempt"]:
                eps[k] = r  # last non-infra attempt, as in the frozen loader
        elif r["type"] == "step":
            by_run[r["run_id"]].append(r)  # steps belong to exactly one attempt (run_id encodes the attempt)
    steps = {k: by_run[e["run_id"]] for k, e in eps.items()}
    out: dict = {"label": "exploratory (not preregistered)", "data": str(data)}
    for D in (0, 1):
        n = same_txt = same_act = same_out = 0
        drifts: list[float] = []
        by_e: dict[str, dict[str, int]] = {}
        changed: list[dict] = []
        for (t, d, s, e, rep), r1 in eps.items():
            if d != D or s != 1 or (t, d, 0, e, rep) not in eps:
                continue
            r0 = eps[(t, d, 0, e, rep)]
            n += 1
            s1 = sorted(steps[(t, d, 1, e, rep)], key=lambda x: x["llm_call_idx"])
            s0 = sorted(steps[(t, d, 0, e, rep)], key=lambda x: x["llm_call_idx"])
            t_same = [x["completion"]["text"] for x in s1] == [x["completion"]["text"] for x in s0]
            a_same = r1["action_sequence_canonical"] == r0["action_sequence_canonical"]
            o_same = r1["success"] == r0["success"]
            same_txt += t_same
            same_act += a_same
            same_out += o_same
            be = by_e.setdefault(
                f"E{e}", {"n_pairs": 0, "n_text_changed": 0, "n_action_changed": 0, "n_outcome_changed": 0}
            )
            be["n_pairs"] += 1
            be["n_text_changed"] += not t_same
            be["n_action_changed"] += not a_same
            be["n_outcome_changed"] += not o_same
            if not t_same:
                changed.append(
                    {
                        "task_id": t,
                        "E": e,
                        "rep": rep,
                        "action_changed": not a_same,
                        "success_S0": bool(r0["success"]),
                        "success_S1": bool(r1["success"]),
                    }
                )
            if D == 0:
                for a, b in zip(s1, s0, strict=False):
                    if a.get("prompt_sha256") is not None and a.get("prompt_sha256") == b.get("prompt_sha256"):
                        drifts.append(_lp_diff(a["completion"]["top_logprobs"], b["completion"]["top_logprobs"]))
        k_changed = n - same_txt
        out[f"D{D}"] = {
            "n_pairs": n,
            "n_text_changed": k_changed,
            "upper95_text_changed": _cp_upper(k_changed, n),
            "identical_texts": same_txt,
            "identical_actions": same_act,
            "identical_outcomes": same_out,
            "by_E": dict(sorted(by_e.items())),
            "changed_pairs": sorted(changed, key=lambda c: (c["task_id"], c["E"], c["rep"])),
            "n_tasks_with_change": len({c["task_id"] for c in changed}),
            "n_outcome_S0_success_S1_fail": sum(c["success_S0"] and not c["success_S1"] for c in changed),
            "n_outcome_S0_fail_S1_success": sum(c["success_S1"] and not c["success_S0"] for c in changed),
            "cluster_note": "pairs are clustered within tasks (r reps share a task); the upper bound treats them as "
            "independent and is therefore optimistic",
        }
        if D == 0 and drifts:
            out["D0"]["logprob_drift"] = {
                "n_calls": len(drifts),
                "n_nonzero": sum(1 for x in drifts if x > 0),
                "median_max_abs": st.median(drifts),
                "max_abs": max(drifts),
                "note": "top-k logprobs are the pre-grammar distribution; compares chosen tokens and same-token "
                "candidates only, so it is a lower bound on the numeric drift",
            }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    res = analyse(pathlib.Path(a.data))
    o = pathlib.Path(a.out) / "exploratory"
    o.mkdir(parents=True, exist_ok=True)
    (o / "s_identity.json").write_text(json.dumps(res, indent=1, sort_keys=True))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
