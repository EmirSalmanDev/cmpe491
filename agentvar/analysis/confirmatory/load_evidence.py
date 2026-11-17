"""Realised S1 load evidence reported next to theta (preregistered).

Per focal LLM call with ``/slots`` samples: *loaded* = median active slots >= 2; *mean active* = mean of samples.
Reported per S×E level for the theta cells (D0) and over both D levels, overall and by call-index half
(first half: ``llm_call_idx < n_calls / 2`` of that episode). The E1 - E0 differences under S1 show whether the
realised load differs between environment levels (which would confound theta).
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
    }


def load_evidence(block: Block) -> dict[str, dict[str, Any]]:
    acc: dict[str, dict[str, dict[str, list]]] = {
        sc: defaultdict(lambda: {"loaded": [], "first": [], "second": [], "mean": []}) for sc in ("D0", "all")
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
    out: dict[str, dict[str, Any]] = {}
    for sc, groups in acc.items():
        out[sc] = {k: _summ(v) for k, v in sorted(groups.items())}
        s1e0, s1e1 = out[sc].get("S1E0"), out[sc].get("S1E1")
        if s1e0 and s1e1 and s1e0["mean_active"] is not None and s1e1["mean_active"] is not None:
            out[sc]["S1_E1_minus_E0"] = {
                "mean_active": s1e1["mean_active"] - s1e0["mean_active"],
                "loaded_share": s1e1["loaded_share"] - s1e0["loaded_share"],
            }
    return out
