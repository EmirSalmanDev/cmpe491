"""Confirmatory analysis CLI (``make analysis DATA=runs/main OUT=results``).

    uv run python -m agentvar.analysis.confirmatory.run --data runs/<block> --out results[/<suffix>]

Preregistered settings: primary theta on V, method A (estimate of record = disjoint-pair estimate ``.point``; the
all-pairs U-statistic is ``.point_allpairs``) with the S-discordance bound replacing a degenerate zero-width A
interval for S-involving contrasts, level 0.95, delta 0.10, Holm (alpha 0.05) over the five
secondary contrasts (CIs unadjusted). Sensitivity: C and task bootstrap for theta and theta_distance, B for
theta. Deterministic: bootstrap seeds are ``H(seed_domain, "sim", "analysis", method, contrast)`` with
``seed_domain = "main"`` for main-domain data and ``"calib"`` for any other domain (pilot, synthetic, ...), so the
main-domain seed space is only used on main data (CLAUDE.md rule 4).
"""

from __future__ import annotations

import argparse
import statistics as st
from pathlib import Path
from typing import Any

import numpy as np

from agentvar.analysis.confirmatory import contrasts as C
from agentvar.analysis.confirmatory import intervals as iv
from agentvar.analysis.confirmatory.classify import DELTA, classify_result
from agentvar.analysis.confirmatory.divergence import GAP_LABEL, PAIRS_NOTE, cell_summary, pair_records
from agentvar.analysis.confirmatory.load import CELLS8, Block, load_block
from agentvar.analysis.confirmatory.load_evidence import load_evidence
from agentvar.analysis.confirmatory.report_tables import write_all
from agentvar.seeds import H

PRIMARY_METHOD = "A"
HOLM_ALPHA = 0.05


def seed_domain(domain: str) -> str:
    return "main" if domain == "main" else "calib"


def _mean(xs: list[float]) -> float | None:
    return st.mean(xs) if xs else None


def analyze(block: Block, *, level: float = iv.LEVEL, delta: float = DELTA, n_boot: int = iv.B_DEFAULT,
            alpha: float = HOLM_ALPHA) -> tuple[dict[str, Any], dict[str, Any]]:  # fmt: skip
    """Return (flat numbers, nested details)."""
    sd = seed_domain(block.domain)
    x = block.array("success")
    seqs = block.sequences()
    units = {"V": x, "distance": seqs}
    mats = {"V": C.success_pair_matrix(x), "distance": C.distance_pair_matrix(seqs)}
    cvals = {k: C.cell_values(m) for k, m in mats.items()}
    num: dict[str, Any] = {
        "meta.domain": block.domain,
        "meta.data": str(block.path),
        "meta.r": block.r,
        "meta.n_tasks": len(block.tasks),
        "meta.level": level,
        "meta.delta": delta,
        "meta.primary_method": PRIMARY_METHOD,
        "meta.n_boot": n_boot,
        "meta.seed_domain": sd,
        "meta.holm_alpha": alpha,
        "meta.data_git_sha": block.provenance["git_sha"],
        "meta.data_config_hash": block.provenance["config_hash"],
    }
    num.update({f"n.{k}": v for k, v in block.counts.items()})

    for c, cell in enumerate(CELLS8):
        eps = [e for (_, cl, _), e in block.episodes.items() if cl == cell]
        num[f"cells.{cell}.n_units"] = len(eps)
        num[f"cells.{cell}.success"] = _mean([float(e["success"]) for e in eps])
        num[f"cells.{cell}.V"] = float(np.nanmean(cvals["V"][:, c])) if np.isfinite(cvals["V"][:, c]).any() else None
        d = cvals["distance"][:, c]
        num[f"cells.{cell}.distance"] = float(np.nanmean(d)) if np.isfinite(d).any() else None
        num[f"cells.{cell}.tool_attempts"] = _mean([e["n_tool_attempts"] for e in eps])
        num[f"cells.{cell}.tokens"] = _mean([e["total_tokens"] for e in eps])
        num[f"cells.{cell}.wall_s"] = _mean([e["wall_ms"] / 1000 for e in eps])

    details: dict[str, Any] = {"contrasts": {}, "missing_units": block.missing_units}
    pvals: dict[str, float] = {}
    for name, (stat, w) in C.CONTRASTS.items():
        m = mats[stat]
        point, per_task = C.contrast_point(cvals[stat], w)
        cap = C.CELL_MAX[stat]
        a = C.method_a(m, w, level, cap)
        k = f"contrast.{name}"
        if name in C.S_BRACKETS:
            disc = C.s_discordance(C.unit_s_diff(units[stat], C.S_BRACKETS[name]), level)
            a = C.apply_s_discordance(a, disc)
            num.update({f"{k}.s_discordance.{f}": disc[f] for f in ("k", "N", "bound")})
            # result-dict flag s_discordance_bound -> numbers key .s_discordance.used (".bound" is the bound value)
            num[f"{k}.s_discordance.used"] = a["s_discordance_bound"]
        a["class"] = classify_result(a, delta)
        num.update({
            f"{k}.statistic": stat,
            f"{k}.point": a["point_pairs"],
            f"{k}.point_allpairs": point,
            f"{k}.ci_low": a["low"],
            f"{k}.ci_high": a["high"],
            f"{k}.se": a["se"],
            f"{k}.df": a["df"],
            f"{k}.p": a["p_value"],
            f"{k}.class": a["class"],
            f"{k}.zero_event": a["zero_event"],
            f"{k}.degenerate": a["degenerate"],
            f"{k}.estimable": a["estimable"],
            f"{k}.n_tasks_used": a["n_tasks_used"],
            f"{k}.n_tasks_excluded_point": int((~np.isfinite(per_task)).sum()),
            f"{k}.pairs_dropped": a["pairs_dropped"],
            f"{k}.pairs_unusable": a["pairs_unusable"],
            f"{k}.note": a["note"],
        })  # fmt: skip
        details["contrasts"][name] = {"A": a, "per_task": per_task.tolist(), "tasks": block.tasks}
        if name in C.SECONDARY:
            pvals[name] = a["p_value"]

        sens: dict[str, dict] = {}
        if name in ("theta", "theta_distance"):
            sens["C"] = C.method_c(m, w, H(sd, "sim", "analysis", "C", name), n_boot, level, cell_max=cap)
            sens["TB"] = C.task_bootstrap(m, w, H(sd, "sim", "analysis", "TB", name), n_boot, level, cap)
        if name == "theta":
            sens["B"] = C.method_b(x, w, level)
        for meth, res in sens.items():
            res["class"] = classify_result(res, delta)
            s = f"sensitivity.{name}.{meth}"
            num.update({f"{s}.low": res["low"], f"{s}.high": res["high"], f"{s}.class": res["class"],
                        f"{s}.zero_event": res["zero_event"], f"{s}.note": res["note"]})  # fmt: skip
        details["contrasts"][name]["sensitivity"] = sens

    hres = C.holm(pvals, alpha)
    for name, h in hres.items():
        num[f"contrast.{name}.p_holm"] = h["p_holm"]
        num[f"contrast.{name}.holm_reject"] = h["reject"]
    num["holm.family"] = ",".join(C.SECONDARY)
    num["holm.n_rejected"] = sum(h["reject"] for h in hres.values())

    for f in (
        "point",
        "point_allpairs",
        "ci_low",
        "ci_high",
        "se",
        "df",
        "p",
        "class",
        "zero_event",
        "estimable",
        "note",
        "s_discordance.used",
        "s_discordance.k",
        "s_discordance.N",
        "s_discordance.bound",
    ):
        num[f"theta.{f}"] = num[f"contrast.theta.{f}"]
    num["classification"] = num["theta.class"]

    recs = pair_records(block)
    for cell, s in cell_summary(recs).items():
        num.update({f"divergence.{cell}.{k}": v for k, v in s.items()})
    num["divergence.gap_label"] = GAP_LABEL
    num["divergence.note"] = PAIRS_NOTE
    details["divergence_pairs"] = recs

    ev = load_evidence(block)
    for sc, groups in ev.items():
        if sc == "accept":
            num.update({f"load.accept.{k}": v for k, v in groups.items()})
            continue
        for g, vals in groups.items():
            num.update({f"load.{sc}.{g}.{k}": v for k, v in vals.items()})
    details["load_evidence"] = ev
    return num, details


def main(argv: list[str] | None = None) -> dict[str, Any]:
    ap = argparse.ArgumentParser(description="agentvar confirmatory analysis")
    ap.add_argument("--data", type=Path, default=Path("runs/main"))
    ap.add_argument("--out", type=Path, default=Path("results"))
    ap.add_argument("--n-boot", type=int, default=iv.B_DEFAULT)
    args = ap.parse_args(argv)
    block = load_block(args.data)
    num, details = analyze(block, n_boot=args.n_boot)
    write_all(num, details, args.out)
    print(
        f"{block.domain}: theta={num['theta.point']:.4f} A-CI=[{num['theta.ci_low']}, {num['theta.ci_high']}] "
        f"class={num['theta.class']} -> {args.out}"
    )
    return num


if __name__ == "__main__":
    main()
