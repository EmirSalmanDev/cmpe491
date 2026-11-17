"""Known-p calibration simulation for the theta interval methods (PLAN Faz 4, PROTOCOL §7).

Usage::

    uv run python -m agentvar.analysis.sim.calibrate                       # Beta(2,2) PLACEHOLDER panel
    uv run python -m agentvar.analysis.sim.calibrate --p-file results/pilot/task_p.json

Design
------
* Panels (fixed, 24 tasks): ``main`` = base success probabilities from ``--p-file`` (``{"source", "p": [24]}``)
  or, as fallback, 24 draws from Beta(a, b) with seed ``H("calib","sim","panel",...)`` (labelled PLACEHOLDER).
  ``rare_mixed`` = 6 tasks of the main panel + 18 tasks with p near 0 or 1; ``rare_extreme`` = all 24 near 0/1.
* Cells (THETA_CELLS order S0E0, S1E0, S0E1, S1E1): ``p00 = b``; ``p10 = mix(b, s)``; ``p01 = mix(b, e)`` where
  ``mix(p, w) = p + w(0.5 - p)`` (moves p toward 0.5, i.e. raises variability); main effects ``(s, e)`` =
  (0.10, 0.30) for the main panel and (0.02, 0.05) for rare panels. ``p11`` is then set by one scalar ``t``:
  ``t in [0, 1]`` moves p01 toward 0.5, ``t in [-1, 0)`` toward its nearest boundary; ``t in [-2, -1)`` keeps p11 at
  the boundary and moves p10 toward 0.5; ``t in [-3, -2)`` additionally moves p00 toward its boundary; ``t in (1, 2]``
  keeps p11 = 0.5 and moves p01 and p10 toward their boundaries (the extra pieces make large |theta| reachable
  when base variability is high or low). theta(t) is monotone; ``t`` is solved by bisection so the *exact*
  panel theta (from 2p(1-p)) equals the target. If a target
  is outside the reachable range it is clamped and flagged ``reachable=false``; the achieved theta is used.
* Outcomes: CRN-like coupling (primary): per (task, rep) one uniform U shared by the 4 cells, success = U < p_cell.
  This mimics the experiment's shared env/bg seeds per (task, rep). Robustness: independent Bernoulli per cell.
  Reps within a task×cell are i.i.d. in both variants.
* Seeds: replicate j data ``H("calib","sim",scenario,r,coupling,j,0)``; method C bootstrap ``...,j,1``;
  task bootstrap ``...,j,2``. Bootstrap B = 500 by default (runtime), documented in the output.

Inert-load scenarios (``inert_load``, Phase 5 review H1)
-------------------------------------------------------
Greedy-like panel under CRN: E0 cells deterministic (success iff b >= 0.5), E1 cells Bernoulli(b) with a shared U
per (task, rep), S1 outcomes = S0 outcomes XOR Bernoulli(f) for f in {0 (exact inert load), 0.01, 0.05}. Method A
alone is zero-width whenever no S1 unit differs from S0 (f = 0); ``A_S`` applies the preregistered S-discordance
rule (``contrasts.apply_s_discordance``). ``A_S`` is also reported in every main scenario; the selection rule below
is unchanged (it was written before the review).

Recommendation rule (``recommend``)
-----------------------------------
For each r, among the primary candidates A, B, C (the task bootstrap is sensitivity-only and never eligible):
1. eligible = coverage >= 0.93 in *every* scenario (all panels incl. rare events, all thetas) under CRN coupling;
2. among eligible, highest P(informative) averaged over theta = ±0.10 on the main panel;
3. ties (within 0.01) broken by the narrowest median width at theta = 0 on the main panel.
A ``warning`` is attached when the chosen method is valid but has P(informative) < 0.5 at |theta| = 0.10.
If no method is eligible the output says so and names the best-coverage method only as a fallback.
Coverage under independent coupling is reported as a robustness flag, not used for selection.
The r=4 vs r=6 trade-off is reported as P(informative at |theta|=0.10), median width and episode count (24×8×r).
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
from scipy import optimize

from agentvar.analysis.confirmatory import contrasts as C
from agentvar.analysis.confirmatory import intervals as iv
from agentvar.analysis.confirmatory.metrics import true_theta
from agentvar.seeds import H

N_TASKS = 24
TARGETS = (0.0, 0.05, -0.05, 0.10, -0.10, 0.20, -0.20)
RS = (4, 6)
COUPLINGS = ("crn", "indep")
DELTAS = (0.05, 0.10)
COVERAGE_MIN = 0.93
PRIMARY_CANDIDATES = ("A", "B", "C")
SIM_METHODS = ("A", "A_S", "B", "C", "TB")  # A_S = method A + S-discordance rule (preregistered primary procedure)
INERT_FLIPS = {"inert": 0.0, "flip_0.01": 0.01, "flip_0.05": 0.05}
MAIN_EFFECTS = {"main": (0.10, 0.30), "rare_mixed": (0.02, 0.05), "rare_extreme": (0.02, 0.05)}


def tkey(t: float) -> str:
    return f"t{t:+.2f}"


# ------------------------------------------------------------------------------------------------- panels


def load_p_file(path: Path) -> tuple[np.ndarray, str]:
    obj = json.loads(Path(path).read_text())
    p = np.asarray(obj["p"], dtype=float)
    if p.shape != (N_TASKS,) or np.any((p < 0) | (p > 1)):
        raise ValueError(f"p-file must hold {N_TASKS} probabilities in [0,1]")
    return p, str(obj.get("source", str(path)))


def beta_panel(a: float, b: float) -> np.ndarray:
    rng = np.random.default_rng(H("calib", "sim", "panel", "beta", repr(a), repr(b)))
    return rng.beta(a, b, size=N_TASKS)


def rare_panels(main: np.ndarray) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(H("calib", "sim", "panel", "rare"))
    near = rng.beta(1.0, 40.0, size=N_TASKS)  # mostly < 0.05
    side = np.arange(N_TASKS) % 2 == 0
    extreme = np.where(side, near, 1.0 - near)
    mixed = extreme.copy()
    mixed[:6] = main[:6]
    return {"rare_mixed": mixed, "rare_extreme": extreme}


# --------------------------------------------------------------------------------------------- scenarios


def mix(p: np.ndarray, w: float) -> np.ndarray:
    """Move p toward 0.5 by fraction w (w<0 is not used; see ``toward_boundary``)."""
    return p + w * (0.5 - p)


def toward_boundary(p: np.ndarray, w: float) -> np.ndarray:
    nb = np.where(p >= 0.5, 1.0, 0.0)
    return p + w * (nb - p)


T_MIN, T_MAX = -3.0, 2.0


def cells_for_t(b: np.ndarray, s: float, e: float, t: float) -> np.ndarray:
    """Cell probabilities (n, 4) for the scalar interaction knob ``t in [T_MIN, T_MAX]`` (theta increasing in t)."""
    if not T_MIN <= t <= T_MAX:
        raise ValueError(f"t must be in [{T_MIN}, {T_MAX}]")
    p00, p10, p01 = b, mix(b, s), mix(b, e)
    if t > 1:  # p11 at 0.5; reduce the subtracted cells' variability
        p11 = np.full_like(b, 0.5)
        p01, p10 = toward_boundary(p01, t - 1.0), toward_boundary(p10, t - 1.0)
    elif t >= 0:
        p11 = mix(p01, t)
    elif t >= -1:
        p11 = toward_boundary(p01, -t)
    elif t >= -2:
        p11 = toward_boundary(p01, 1.0)
        p10 = mix(p10, -1.0 - t)
    else:  # p11 at boundary, p10 at 0.5; reduce p00 variability
        p11, p10 = toward_boundary(p01, 1.0), np.full_like(b, 0.5)
        p00 = toward_boundary(p00, -2.0 - t)
    return np.stack([p00, p10, p01, p11], axis=1)


def build_scenario(b: np.ndarray, s: float, e: float, target: float) -> tuple[np.ndarray, float, bool]:
    """Cell probabilities (n, 4) whose exact panel theta equals ``target`` (clamped if unreachable)."""
    lo_t, hi_t = true_theta(cells_for_t(b, s, e, T_MIN)), true_theta(cells_for_t(b, s, e, T_MAX))
    if target <= lo_t:
        t, ok = T_MIN, np.isclose(target, lo_t)
    elif target >= hi_t:
        t, ok = T_MAX, np.isclose(target, hi_t)
    else:
        t = optimize.brentq(lambda u: true_theta(cells_for_t(b, s, e, u)) - target, T_MIN, T_MAX, xtol=1e-13)
        ok = True
    p = cells_for_t(b, s, e, t)
    return p, true_theta(p), bool(ok)


def simulate(p: np.ndarray, r: int, coupling: str, seed: int) -> np.ndarray:
    """One replicate: success array (n, 4, r)."""
    rng = np.random.default_rng(seed)
    n = p.shape[0]
    if coupling == "crn":
        u = rng.random((n, 1, r))
    elif coupling == "indep":
        u = rng.random((n, 4, r))
    else:
        raise ValueError(coupling)
    return u < p[:, :, None]


# ---------------------------------------------------------------------------------------------- evaluation


def run_config(p: np.ndarray, th: float, r: int, coupling: str, scen: str, n_sim: int, n_boot: int) -> dict:
    """Simulate n_sim replicates and evaluate all methods; returns per-method summary metrics."""
    xs = np.stack([simulate(p, r, coupling, H("calib", "sim", scen, r, coupling, j, 0)) for j in range(n_sim)])
    out: dict[str, np.ndarray] = {}
    zero = iv._zero_event_mask(xs)
    pa, la, ha, _ = iv.method_a_batch(xs)
    pb, lb, hb = iv.method_b_batch(xs)
    out["A"] = np.stack([pa, la, ha])
    la_s, ha_s, used = a_with_s_rule(xs, la, ha, zero)
    out["A_S"] = np.stack([pa, la_s, ha_s])
    out["B"] = np.stack([pb, lb, hb])
    for m, k in (("C", 1), ("TB", 2)):
        res = [
            iv.interval(xs[j], m, seed=H("calib", "sim", scen, r, coupling, j, k), n_boot=n_boot) for j in range(n_sim)
        ]
        out[m] = np.array([[q.point, q.low, q.high] for q in res]).T
    summary = {}
    for m, (pt, lo, hi) in out.items():
        degen = np.isclose(lo, hi) & ~zero
        excl = ((lo > 0) | (hi < 0)) & ~degen
        width = hi - lo
        cov = (lo <= th + 1e-12) & (th - 1e-12 <= hi)
        row = {
            "coverage": float(cov.mean()),
            "coverage_mcse": float(np.sqrt(cov.mean() * (1 - cov.mean()) / n_sim)),
            "median_width": float(np.median(width)),
            "mean_point_bias": float(pt.mean() - th),
            "p_informative": float(excl.mean()),
            "p_informative_wrong_sign": float((((th > 0) & (hi < 0)) | ((th < 0) & (lo > 0))).mean()),
            "p_zero_event": float(zero.mean()),
            "p_degenerate": float(degen.mean()),
        }
        for d in DELTAS:
            prec = (lo >= -d) & (hi <= d) & ~excl & ~degen
            row[f"p_precise_d{d:.2f}"] = float(prec.mean())
            row[f"p_inconclusive_d{d:.2f}"] = float((~excl & ~prec).mean())
        summary[m] = row
    summary["A_S"]["p_s_bound_used"] = float(used.mean())
    return summary


def a_with_s_rule(xs: np.ndarray, lo: np.ndarray, hi: np.ndarray, zero: np.ndarray) -> tuple[np.ndarray, ...]:
    """Method A + S-discordance rule for a batch ``(S, n, 4, r)`` in THETA_CELLS order: where A is zero-width
    (and not a zero-event bound) the interval becomes ``[-2U, 2U]`` with U the one-sided CP bound on the share of
    S-discordant (task, rep-pair) blocks (brackets S1E1-S0E1 and S1E0-S0E0)."""
    diff = (xs[:, :, [3, 1], :] != xs[:, :, [2, 0], :]).astype(float)
    k, n_blocks = C.s_discordance_counts(diff)
    bound = 2.0 * C.cp_upper(k, n_blocks)
    used = np.isclose(lo, hi) & ~zero
    return np.where(used, -bound, lo), np.where(used, bound, hi), used


def inert_cells(b: np.ndarray, f: float) -> np.ndarray:
    """Greedy-like inert-load panel (THETA_CELLS order): E0 deterministic (1[b >= 0.5]), E1 Bernoulli(b); S1 cell
    outcomes = S0 outcomes XOR Bernoulli(f), so the S1 marginal is p(1-f) + (1-p)f (f = 0: S1 == S0 exactly)."""
    p00 = (b >= 0.5).astype(float)
    p01 = b.astype(float)

    def flip(p: np.ndarray) -> np.ndarray:
        return p * (1 - f) + (1 - p) * f

    return np.stack([p00, flip(p00), p01, flip(p01)], axis=1)


def simulate_inert(b: np.ndarray, r: int, f: float, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = b.shape[0]
    u = rng.random((n, r))
    x = np.empty((n, 4, r), dtype=bool)
    x[:, 0] = u < (b >= 0.5)[:, None]
    x[:, 2] = u < b[:, None]
    flips = rng.random((n, 2, r)) < f
    x[:, 1] = x[:, 0] ^ flips[:, 0]
    x[:, 3] = x[:, 2] ^ flips[:, 1]
    return x


def run_inert(b: np.ndarray, r: int, name: str, f: float, n_sim: int) -> dict:
    """Inert-load scenarios (CRN only): method A without and with the S-discordance rule."""
    th = true_theta(inert_cells(b, f))
    xs = np.stack([simulate_inert(b, r, f, H("calib", "sim", f"inert_{name}", r, "crn", j, 0)) for j in range(n_sim)])
    zero = iv._zero_event_mask(xs)
    _, la, ha, _ = iv.method_a_batch(xs)
    la_s, ha_s, used = a_with_s_rule(xs, la, ha, zero)
    out: dict = {"true_theta": th, "flip_prob": f}
    for m, lo, hi in (("A", la, ha), ("A_S", la_s, ha_s)):
        degen = np.isclose(lo, hi) & ~zero
        excl = ((lo > 0) | (hi < 0)) & ~degen
        cov = (lo <= th + 1e-12) & (th - 1e-12 <= hi)
        row = {
            "coverage": float(cov.mean()),
            "coverage_mcse": float(np.sqrt(cov.mean() * (1 - cov.mean()) / n_sim)),
            "median_width": float(np.median(hi - lo)),
            "p_informative": float(excl.mean()),
            "p_zero_event": float(zero.mean()),
            "p_degenerate": float(degen.mean()),
        }
        for d in DELTAS:
            prec = (lo >= -d) & (hi <= d) & ~excl & ~degen
            row[f"p_precise_d{d:.2f}"] = float(prec.mean())
            row[f"p_inconclusive_d{d:.2f}"] = float((~excl & ~prec).mean())
        out[m] = row
    out["A_S"]["p_s_bound_used"] = float(used.mean())
    return out


def recommend(results: dict, scenarios: dict) -> dict:
    """Apply the documented rule (module docstring) per r."""
    rec: dict[str, dict] = {}
    for r in RS:
        rk = f"r{r}"
        crn, ind = results["crn"][rk], results["indep"][rk]
        info = {}
        for m in PRIMARY_CANDIDATES:
            covs = [crn[pn][tk][m]["coverage"] for pn in crn for tk in crn[pn]]
            covs_ind = [ind[pn][tk][m]["coverage"] for pn in ind for tk in ind[pn]]
            info[m] = {
                "min_coverage_crn": min(covs),
                "min_coverage_indep": min(covs_ind),
                "eligible": min(covs) >= COVERAGE_MIN,
                "p_informative_abs010": float(
                    np.mean([crn["main"][tkey(t)][m]["p_informative"] for t in (0.10, -0.10)])
                ),
                "p_precise_d0.10_theta0": crn["main"][tkey(0.0)][m]["p_precise_d0.10"],
                "median_width_theta0": crn["main"][tkey(0.0)][m]["median_width"],
            }
        elig = [m for m in PRIMARY_CANDIDATES if info[m]["eligible"]]
        if elig:
            best_inf = max(info[m]["p_informative_abs010"] for m in elig)
            tied = [m for m in elig if info[m]["p_informative_abs010"] >= best_inf - 0.01]
            primary = min(tied, key=lambda m: info[m]["median_width_theta0"])
            status = "eligible"
        else:
            primary = max(PRIMARY_CANDIDATES, key=lambda m: info[m]["min_coverage_crn"])
            status = "NONE_ELIGIBLE_fallback_best_coverage"
        rec[rk] = {
            "primary": primary,
            "status": status,
            "robust_indep": info[primary]["min_coverage_indep"] >= COVERAGE_MIN,
            "episodes_main": N_TASKS * 8 * r,
            "warning": (
                "primary has P(informative at |theta|=0.10) < 0.5: valid but low-power; consider r/delta"
                if info[primary]["p_informative_abs010"] < 0.5
                else ""
            ),
            "methods": info,
        }
    rec["rule"] = (
        f"eligible: coverage>={COVERAGE_MIN} in all scenarios (CRN); max mean P(informative) at theta=+-0.10 on main "
        "panel; ties within 0.01 -> narrowest median width at theta=0; task bootstrap never eligible"
    )
    return rec


# --------------------------------------------------------------------------------------------------- report


def write_markdown(path: Path, payload: dict) -> None:
    res, label = payload["results"], payload["label"]
    lines = [
        f"# Interval-method calibration simulation — {label}",
        "",
        f"Source: `{payload['panel_source']}`. n_sim={payload['config']['n_sim']} per scenario, bootstrap "
        f"B={payload['config']['n_boot']}, level 0.95. Coupling: CRN (shared U per task×rep). TB = task bootstrap, "
        f"{iv.SENSITIVITY_LABEL}. Generated by `agentvar/analysis/sim/calibrate.py`; numbers from "
        "`sim_intervals.json`.",
        "",
        "## Main panel, CRN coupling",
        "",
        "| r | theta | method | cover | med width | P(inf) | P(prec .05) | P(prec .10) | P(inconcl .10) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in RS:
        for t in TARGETS:
            for m in SIM_METHODS:
                q = res["crn"][f"r{r}"]["main"][tkey(t)][m]
                lines.append(
                    f"| {r} | {t:+.2f} | {m} | {q['coverage']:.3f} | {q['median_width']:.3f} | {q['p_informative']:.3f}"
                    f" | {q['p_precise_d0.05']:.3f} | {q['p_precise_d0.10']:.3f} | {q['p_inconclusive_d0.10']:.3f} |"
                )
    lines += [
        "",
        "## Minimum coverage over thetas, by panel and coupling",
        "",
        "| coupling | r | panel | A | A_S | B | C | TB |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c in COUPLINGS:
        for r in RS:
            for pn in res[c][f"r{r}"]:
                mins = [min(res[c][f"r{r}"][pn][tk][m]["coverage"] for tk in res[c][f"r{r}"][pn]) for m in SIM_METHODS]
                lines.append(f"| {c} | {r} | {pn} | " + " | ".join(f"{v:.3f}" for v in mins) + " |")
    lines += [
        "",
        "## Rare-event panels (CRN): P(zero event), P(informative) at |theta|=0.10",
        "",
        "| r | panel | method | P(zero) t=0 | P(inf) t=+0.10 | P(inf) t=-0.10 | reachable ±0.10 |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in RS:
        for pn in ("rare_mixed", "rare_extreme"):
            d = res["crn"][f"r{r}"][pn]
            reach = all(payload["scenarios"][pn][tkey(t)]["reachable"] for t in (0.10, -0.10))
            for m in iv.METHODS:
                lines.append(
                    f"| {r} | {pn} | {m} | {d[tkey(0)][m]['p_zero_event']:.3f}"
                    f" | {d[tkey(0.10)][m]['p_informative']:.3f} | {d[tkey(-0.10)][m]['p_informative']:.3f} | {reach} |"
                )
    rec = payload["recommendation"]
    lines += [
        "",
        "## Recommendation (rule in calibrate.py docstring)",
        "",
        rec["rule"],
        "",
        "| r | method | eligible | min cover CRN | min cover indep | P(inf) abs0.10 main | med width t=0 |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in RS:
        for m, mi in rec[f"r{r}"]["methods"].items():
            lines.append(
                f"| {r} | {m} | {mi['eligible']} | {mi['min_coverage_crn']:.3f} | {mi['min_coverage_indep']:.3f} |"
                f" {mi['p_informative_abs010']:.3f} | {mi['median_width_theta0']:.3f} |"
            )
    lines.append("")
    for r in RS:
        q = rec[f"r{r}"]
        mi = q["methods"][q["primary"]]
        lines.append(
            f"- r={r}: primary **{q['primary']}** ({q['status']}); min coverage CRN {mi['min_coverage_crn']:.3f},"
            f" indep {mi['min_coverage_indep']:.3f}; P(inf, |theta|=0.10) {mi['p_informative_abs010']:.3f};"
            f" median width at theta=0 {mi['median_width_theta0']:.3f}; episodes {q['episodes_main']}."
            + (f" WARNING: {q['warning']}." if q["warning"] else "")
        )
    lines += [
        "",
        "## Inert-load scenarios (CRN; E0 deterministic, E1 Bernoulli(b), S1 = S0 XOR Bernoulli(f))",
        "",
        "A_S = method A + S-discordance rule (zero-width A interval -> [-2U, 2U], U = one-sided CP bound on the",
        "share of S-discordant (task, rep-pair) blocks). Keys: `inert_load.r<r>.<scenario>.<A|A_S>.*`.",
        "",
        "| r | scenario | true theta | method | cover | med width | P(inf) | P(prec .10) | P(inconcl .10) | P(bound) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in RS:
        for sn, d in payload["inert_load"][f"r{r}"].items():
            for m in ("A", "A_S"):
                q = d[m]
                lines.append(
                    f"| {r} | {sn} | {d['true_theta']:+.4f} | {m} | {q['coverage']:.3f} | {q['median_width']:.3f} |"
                    f" {q['p_informative']:.3f} | {q['p_precise_d0.10']:.3f} | {q['p_inconclusive_d0.10']:.3f} |"
                    f" {q.get('p_s_bound_used', 0.0):.3f} |"
                )
    unreach = [f"{pn}/{tk}" for pn, d in payload["scenarios"].items() for tk, s in d.items() if not s["reachable"]]
    lines += ["", f"Unreachable targets (clamped, achieved theta used): {', '.join(unreach) or 'none'}.", ""]
    path.write_text("\n".join(lines))


def main(argv: list[str] | None = None) -> dict:
    global RS
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--p-file", type=Path, default=None, help='JSON {"source": ..., "p": [24 floats]}')
    ap.add_argument("--beta", type=float, nargs=2, default=(2.0, 2.0), metavar=("A", "B"))
    ap.add_argument("--n-sim", type=int, default=1000)
    ap.add_argument("--n-boot", type=int, default=500)
    ap.add_argument("--out", type=Path, default=Path("results/pilot/sim_intervals"), help="output prefix")
    ap.add_argument("--rs", type=int, nargs="+", default=[4, 6], help="replication counts r to simulate")
    args = ap.parse_args(argv)
    RS = tuple(args.rs)

    t0 = time.time()
    if args.p_file is not None:
        base, source = load_p_file(args.p_file)
        label = f"pilot-derived panel ({source})"
    else:
        a, b = args.beta
        base, source = beta_panel(a, b), f"Beta({a:g},{b:g}) fallback"
        label = f"PLACEHOLDER (Beta({a:g},{b:g}) panel, not pilot-derived)"
    panels = {"main": base, **rare_panels(base)}

    scenarios: dict[str, dict] = {}
    for pn, b in panels.items():
        s, e = MAIN_EFFECTS[pn]
        scenarios[pn] = {}
        for t in TARGETS:
            p, th, ok = build_scenario(b, s, e, t)
            scenarios[pn][tkey(t)] = {"target": t, "true_theta": th, "reachable": ok, "p_cells": p.round(6).tolist()}

    results: dict = {c: {f"r{r}": {} for r in RS} for c in COUPLINGS}
    for c in COUPLINGS:
        for r in RS:
            for pn in panels:
                results[c][f"r{r}"][pn] = {}
                for t in TARGETS:
                    sc = scenarios[pn][tkey(t)]
                    scen_id = f"{pn}_{tkey(t)}"
                    results[c][f"r{r}"][pn][tkey(t)] = run_config(
                        np.asarray(sc["p_cells"]), sc["true_theta"], r, c, scen_id, args.n_sim, args.n_boot
                    )
                print(f"done {c} r={r} {pn} ({time.time() - t0:.0f}s)", flush=True)

    inert: dict = {}
    for r in RS:
        inert[f"r{r}"] = {name: run_inert(base, r, name, f, args.n_sim) for name, f in INERT_FLIPS.items()}
        print(f"done inert r={r} ({time.time() - t0:.0f}s)", flush=True)

    payload = {
        "label": label,
        "panel_source": source,
        "config": {
            "n_sim": args.n_sim,
            "n_boot": args.n_boot,
            "level": iv.LEVEL,
            "targets": list(TARGETS),
            "rs": list(RS),
            "couplings": list(COUPLINGS),
            "main_effects": MAIN_EFFECTS,
            "coverage_min": COVERAGE_MIN,
            "seed_scheme": (
                "H('calib','sim',scenario,r,coupling,replicate,{0:data,1:C,2:TB}); inert: scenario=inert_<name>"
            ),
            "inert_flips": INERT_FLIPS,
        },
        "panels": {pn: b.round(6).tolist() for pn, b in panels.items()},
        "scenarios": scenarios,
        "results": results,
        "inert_load": inert,
    }
    payload["recommendation"] = recommend(results, scenarios)
    payload["runtime_s"] = round(time.time() - t0, 1)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.with_suffix(".json").write_text(json.dumps(payload, indent=1, sort_keys=True))
    write_markdown(args.out.with_suffix(".md"), payload)
    return payload


if __name__ == "__main__":
    main()
