"""Descriptive first-divergence analysis (RQ3, PROTOCOL §7). Descriptive only; no causal claim.

For every within-task×cell run pair (a < b, both units present) we record:

* ``first_div_tool``: first index where the canonical action sequences differ (the shorter length if one is a
  prefix of the other; None if identical);
* ``first_div_call`` / ``first_div_token``: the first LLM call whose completion token sequence differs and the
  token position inside it; ``first_div_token_global`` adds the (identical) token counts of the earlier calls;
* ``gap_a`` / ``gap_b``: at that token position, top-1 minus top-2 logprob among ``top_logprobs`` candidates of each
  run, labelled **"pre-grammar distribution"** (candidates are reported before grammar-constrained sampling, so the
  emitted token can lie outside them);
* ``category`` in :data:`CATEGORIES` (path = canonical action sequence).

The r(r-1)/2 pairs of a task×cell share runs: **pairs are not independent observations**; per-cell summaries
are descriptive distributions, not inferential statistics.
"""

from __future__ import annotations

from collections import Counter
from itertools import combinations
from typing import Any

import numpy as np

from agentvar.analysis.confirmatory.load import CELLS8, Block

CATEGORIES = (
    "same_path_both_success",
    "diff_path_both_success",
    "both_fail_same_path",
    "both_fail_diff_path",
    "discordant_outcome",
)
GAP_LABEL = "pre-grammar distribution"
PAIRS_NOTE = "pairs within a task x cell share runs (r(r-1)/2 pairs from r runs); not independent observations"


def first_diff(a: list, b: list) -> int | None:
    for i, (x, y) in enumerate(zip(a, b, strict=False)):
        if x != y:
            return i
    return None if len(a) == len(b) else min(len(a), len(b))


def _tokens(step: dict[str, Any]) -> list[str]:
    return [t[0] for t in (step.get("completion", {}).get("top_logprobs") or [])]


def _gap(step: dict[str, Any] | None, pos: int | None) -> float | None:
    if step is None or pos is None:
        return None
    tl = step.get("completion", {}).get("top_logprobs") or []
    if pos >= len(tl) or len(tl[pos]) < 3:
        return None
    lps = sorted((float(c[1]) for c in tl[pos][2]), reverse=True)
    return lps[0] - lps[1] if len(lps) >= 2 else None


def token_divergence(steps_a: list[dict], steps_b: list[dict]) -> dict[str, Any]:
    """First differing completion token across the two runs' LLM calls (in llm_call_idx order)."""
    offset = 0
    for k in range(max(len(steps_a), len(steps_b))):
        sa = steps_a[k] if k < len(steps_a) else None
        sb = steps_b[k] if k < len(steps_b) else None
        ta, tb = (_tokens(sa) if sa else None), (_tokens(sb) if sb else None)
        if ta is None or tb is None:
            return {"first_div_call": k, "first_div_token": 0, "first_div_token_global": offset,
                    "gap_a": _gap(sa, 0), "gap_b": _gap(sb, 0)}  # fmt: skip
        pos = first_diff(ta, tb)
        if pos is not None:
            return {"first_div_call": k, "first_div_token": pos, "first_div_token_global": offset + pos,
                    "gap_a": _gap(sa, pos), "gap_b": _gap(sb, pos)}  # fmt: skip
        offset += len(ta)
    return {"first_div_call": None, "first_div_token": None, "first_div_token_global": None, "gap_a": None,
            "gap_b": None}  # fmt: skip


def category(success_a: bool, success_b: bool, same_path: bool) -> str:
    if success_a and success_b:
        return "same_path_both_success" if same_path else "diff_path_both_success"
    if not success_a and not success_b:
        return "both_fail_same_path" if same_path else "both_fail_diff_path"
    return "discordant_outcome"


def pair_records(block: Block) -> list[dict[str, Any]]:
    recs = []
    for t in block.tasks:
        for cell in CELLS8:
            for ra, rb in combinations(block.reps, 2):
                ea, eb = block.episodes.get((t, cell, ra)), block.episodes.get((t, cell, rb))
                if ea is None or eb is None:
                    continue
                sa, sb = list(ea["action_sequence_canonical"]), list(eb["action_sequence_canonical"])
                rec = {
                    "task_id": t,
                    "cell": cell,
                    "rep_a": ra,
                    "rep_b": rb,
                    "first_div_tool": first_diff(sa, sb),
                    "category": category(bool(ea["success"]), bool(eb["success"]), sa == sb),
                }
                rec.update(token_divergence(block.steps.get(ea["run_id"], []), block.steps.get(eb["run_id"], [])))
                recs.append(rec)
    return recs


def _median(xs: list[float]) -> float | None:
    return float(np.median(xs)) if xs else None


def cell_summary(recs: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for cell in CELLS8:
        rs = [r for r in recs if r["cell"] == cell]
        n = len(rs)
        cats = Counter(r["category"] for r in rs)
        tool = [r["first_div_tool"] for r in rs if r["first_div_tool"] is not None]
        tok = [r["first_div_token_global"] for r in rs if r["first_div_token_global"] is not None]
        gaps = [g for r in rs for g in (r["gap_a"], r["gap_b"]) if g is not None]
        out[cell] = {
            "n_pairs": n,
            **{f"share_{c}": (cats[c] / n if n else None) for c in CATEGORIES},
            "share_tool_divergent": len(tool) / n if n else None,
            "share_token_divergent": len(tok) / n if n else None,
            "median_first_div_tool": _median(tool),
            "median_first_div_token": _median(tok),
            "median_gap_pre_grammar": _median(gaps),
            "n_gaps": len(gaps),
        }
    return out
