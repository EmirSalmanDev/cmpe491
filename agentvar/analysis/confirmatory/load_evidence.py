"""Realised S1 load evidence reported next to theta (preregistered).

Per focal LLM call with ``/slots`` samples: *loaded* = median active slots >= 2; *mean active* = mean of samples.
Reported per S×E level for the theta cells (D0) and over both D levels, overall and by call-index half
(first half: ``llm_call_idx < n_calls / 2`` of that episode). The E1 - E0 differences under S1 show whether the
realised load differs between environment levels (which would confound theta).

Preregistered acceptance (``load.accept.*``, D0 cells only): both S1 cells loaded share >= 0.8 overall and in the
second call-index half, |mean active(S1E1) - mean active(S1E0)| <= 0.25, and no S0 focal call with any sample > 1.
If ``load.accept.all`` is false, no informative claim about S is made (``claims.S_restricted``).
"""

from __future__ import annotations

import statistics as st
from collections import defaultdict
from typing import Any

from agentvar.analysis.confirmatory.load import Block, cell_label


def _summ(v: dict[str, list]) -> dict[str, Any]:
    def share(xs: list[bool]) -> float | None:
        return sum(xs) / len(xs) if xs else None

    return {
        "n_calls": len(v["loaded"]),
        "loaded_share": share(v["loaded"]),
        "loaded_share_first_half": share(v["first"]),
        "loaded_share_second_half": share(v["second"]),
        "mean_active": st.mean(v["mean"]) if v["mean"] else None,
        "share_any_gt1": share(v["gt1"]),
    }


def load_evidence(block: Block) -> dict[str, dict[str, Any]]:
    acc: dict[str, dict[str, dict[str, list]]] = {
        sc: defaultdict(lambda: {"loaded": [], "first": [], "second": [], "mean": [], "gt1": []})
        for sc in ("D0", "all")
    }
    for e in block.episodes.values():
        cell = cell_label(e)
        steps = block.steps.get(e["run_id"], [])
        n_calls = len(steps)
        for s_ in steps:
            smp = (s_.get("serving") or {}).get("active_slots_samples") or []
            if not smp:
                continue
            loaded = st.median(smp) >= 2
            half = "first" if s_["llm_call_idx"] < n_calls / 2 else "second"
            se = cell[2:]
            for sc in ("D0", "all"):
                if sc == "D0" and not cell.startswith("D0"):
                    continue
                g = acc[sc][se]
                g["loaded"].append(loaded)
                g[half].append(loaded)
                g["mean"].append(st.mean(smp))
                g["gt1"].append(max(smp) > 1)
    out: dict[str, dict[str, Any]] = {}
    for sc, groups in acc.items():
        out[sc] = {k: _summ(v) for k, v in sorted(groups.items())}
        s1e0, s1e1 = out[sc].get("S1E0"), out[sc].get("S1E1")
        if s1e0 and s1e1 and s1e0["mean_active"] is not None and s1e1["mean_active"] is not None:
            out[sc]["S1_E1_minus_E0"] = {
                "mean_active": s1e1["mean_active"] - s1e0["mean_active"],
                "loaded_share": s1e1["loaded_share"] - s1e0["loaded_share"],
            }
    out["accept"] = acceptance(out["D0"])
    return out


def acceptance(d0: dict[str, Any]) -> dict[str, Any]:
    """Preregistered load-acceptance rule on the D0 (theta) cells. Any missing input -> the flag is False."""

    def vals(key: str, cells: tuple[str, ...]) -> list[float] | None:
        xs = [d0.get(c, {}).get(key) for c in cells]
        return None if any(x is None for x in xs) else xs

    s1, s0 = ("S1E0", "S1E1"), ("S0E0", "S0E1")
    loaded, late = vals("loaded_share", s1), vals("loaded_share_second_half", s1)
    ma, gt1 = vals("mean_active", s1), vals("share_any_gt1", s0)
    acc: dict[str, Any] = {
        "scope": "D0",
        "min_loaded_share": min(loaded) if loaded else None,
        "min_second_half_loaded_share": min(late) if late else None,
        "abs_E1_minus_E0_mean_active": abs(ma[1] - ma[0]) if ma else None,
        "s0_share_any_gt1": max(gt1) if gt1 else None,
    }
    acc["loaded_share_ge_0.8"] = loaded is not None and min(loaded) >= 0.8
    acc["second_half_ge_0.8"] = late is not None and min(late) >= 0.8
    acc["abs_E1_minus_E0_mean_active_le_0.25"] = ma is not None and abs(ma[1] - ma[0]) <= 0.25
    acc["s0_control_zero"] = gt1 is not None and max(gt1) == 0
    acc["all"] = all(acc[k] for k in ACCEPT_FLAGS)
    return acc


ACCEPT_FLAGS = (
    "loaded_share_ge_0.8",
    "second_half_ge_0.8",
    "abs_E1_minus_E0_mean_active_le_0.25",
    "s0_control_zero",
)
