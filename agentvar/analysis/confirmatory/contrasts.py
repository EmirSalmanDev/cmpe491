"""Cell-level V / action distance, the preregistered contrast family, generalised interval methods and Holm.

Data model
----------
Everything is built from a **pair matrix** ``M`` of shape ``(n_tasks, 8, r, r)`` (cells in ``CELLS8`` order):
``M[i, c, a, b]`` is a statistic in [0, 1] of the run pair (a, b) of task i in cell c, NaN if either unit is missing.

* V (success disagreement): ``M = 1[success_a != success_b]``;
* distance: ``M = normalized Levenshtein(action_sequence_a, action_sequence_b)``.

The cell value of a task is the mean of ``M`` over its r(r-1)/2 distinct pairs (U-statistic; for V and complete
data it equals ``2k(r-k)/(r(r-1))``). These overlapping pairs are not independent observations; uncertainty
comes from the interval methods below. A contrast is a weight vector over the 8 cells; its point estimate is the
panel mean of the per-task weighted sum of cell values (tasks with a NaN cell in the contrast are excluded and
counted).

Interval methods (generalised from :mod:`intervals`)
---------------------------------------------------
* **A (primary):** disjoint rep pairs (0,1), (2,3), (4,5) (odd r: the last rep is not used by A). Per task and pair j
  the contrast ``c_ij = sum_c w_c M[i,c,2j,2j+1]`` is formed only if the pair is complete in every contrast cell;
  otherwise the pair is dropped for that task and counted (``pairs_dropped`` counts missing pair statistics,
  ``pairs_unusable`` the task×pair contrasts lost). Point = mean over tasks of the task mean of c_ij;
  ``SE^2 = sum_i a_i / n^2`` with ``a_i = s_i^2/m_i``; t interval with Welch–Satterthwaite df (floor 1) and the
  two-sided t-test p-value of the panel-mean contrast. A task with exactly one usable pair gets the pooled
  per-pair variance of the tasks with >= 2 pairs and df 1 for its term (conservative). With r < 4 (fewer than two
  pairs) A is **not estimable** (NaN interval, p = NaN) unless the zero-event rule applies.
* **C (sensitivity):** within-cell rep bootstrap, paired by rep (one index vector per task shared by all cells),
  rescaled by r/(r-1) so the bootstrap mean equals the estimate; percentile interval.
* **TB (sensitivity):** task bootstrap of the per-task U-statistic contrasts; "approximate sensitivity analysis;
  does not guarantee coverage for future tasks".
* **B (sensitivity, V only):** simultaneous Clopper–Pearson (Bonferroni over task × contrast cell) propagated
  through 2p(1-p) by interval arithmetic.

Zero events: if every available pair statistic in the contrast cells is 0, every method except B returns the
exact bound: with N = min over contrast cells of available disjoint pairs, per-cell mean ``<= U = 1-(alpha/K)^(1/N)``
(K contrast cells; valid for any [0,1] statistic because ``P(stat > 0) >= E[stat]``), capped at the statistic's
maximum cell value ``cell_max`` (0.5 for V since 2p(1-p) <= 1/2; 1 for distance), so the contrast lies in
``[-U·sum|w_-|, U·sum w_+]``. This is never reported as "no effect"; p = 1.
"""

from __future__ import annotations

import warnings
from collections.abc import Sequence
from itertools import combinations

import numpy as np
from scipy import stats

from agentvar.analysis.confirmatory import intervals as iv
from agentvar.analysis.confirmatory.load import CELLS8
from agentvar.analysis.confirmatory.metrics import normalized_action_distance

LEVEL = iv.LEVEL


def weights(spec: dict[str, float]) -> np.ndarray:
    w = np.zeros(len(CELLS8))
    for cell, v in spec.items():
        w[CELLS8.index(cell)] = v
    return w


THETA_SPEC = {"D0S0E0": 1.0, "D0S1E0": -1.0, "D0S0E1": -1.0, "D0S1E1": 1.0}
# name -> (statistic, weights). Order = report order; "theta" is primary, the other five are the Holm family.
CELL_MAX = {"V": 0.5, "distance": 1.0}  # largest possible cell value of the statistic (zero-event cap)
CONTRASTS: dict[str, tuple[str, np.ndarray]] = {
    "theta": ("V", weights(THETA_SPEC)),
    "S_D0E0": ("V", weights({"D0S1E0": 1.0, "D0S0E0": -1.0})),
    "E_D0S0": ("V", weights({"D0S0E1": 1.0, "D0S0E0": -1.0})),
    "D_S0E0": ("V", weights({"D1S0E0": 1.0, "D0S0E0": -1.0})),
    "SxD_E0": ("V", weights({"D1S1E0": 1.0, "D1S0E0": -1.0, "D0S1E0": -1.0, "D0S0E0": 1.0})),
    "theta_distance": ("distance", weights(THETA_SPEC)),
}
# S-difference brackets (S1 cell, S0 cell) of each S-involving contrast; used by the S-discordance bound.
S_BRACKETS: dict[str, tuple[tuple[str, str], ...]] = {
    "theta": (("D0S1E1", "D0S0E1"), ("D0S1E0", "D0S0E0")),
    "S_D0E0": (("D0S1E0", "D0S0E0"),),
    "SxD_E0": (("D1S1E0", "D1S0E0"), ("D0S1E0", "D0S0E0")),
    "theta_distance": (("D0S1E1", "D0S0E1"), ("D0S1E0", "D0S0E0")),
}
PRIMARY = "theta"
SECONDARY = ("S_D0E0", "E_D0S0", "D_S0E0", "SxD_E0", "theta_distance")


# ------------------------------------------------------------------------------------------- pair matrices


def success_pair_matrix(x: np.ndarray) -> np.ndarray:
    """``(n, C, r)`` 0/1/NaN success array -> ``(n, C, r, r)`` disagreement indicators (NaN if a run is missing)."""
    x = np.asarray(x, dtype=float)
    return np.abs(x[..., :, None] - x[..., None, :])


def distance_pair_matrix(seqs: Sequence[Sequence[Sequence[Sequence[str] | None]]]) -> np.ndarray:
    """``[task][cell][rep] -> sequence or None`` -> ``(n, C, r, r)`` normalized Levenshtein distances."""
    n, c, r = len(seqs), len(seqs[0]), len(seqs[0][0])
    m = np.full((n, c, r, r), np.nan)
    for i in range(n):
        for k in range(c):
            s = seqs[i][k]
            for a in range(r):
                if s[a] is not None:
                    m[i, k, a, a] = 0.0
            for a, b in combinations(range(r), 2):
                if s[a] is not None and s[b] is not None:
                    m[i, k, a, b] = m[i, k, b, a] = normalized_action_distance(s[a], s[b])
    return m


def cell_values(m: np.ndarray) -> np.ndarray:
    """U-statistic per task×cell: mean of M over available distinct pairs, ``(n, C)``; NaN if no pair."""
    r = m.shape[-1]
    iu = np.triu_indices(r, 1)
    p = m[..., iu[0], iu[1]]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanmean(p, axis=-1)


def contrast_point(cv: np.ndarray, w: np.ndarray) -> tuple[float, np.ndarray]:
    """Panel-mean contrast of U-statistic cell values and the per-task contrasts (NaN tasks excluded)."""
    idx = w != 0
    ci = cv[:, idx] @ w[idx]
    ok = np.isfinite(ci)
    return (float(ci[ok].mean()) if ok.any() else float("nan")), ci


# ------------------------------------------------------------------------------------------- zero events


def _zero_event(m: np.ndarray, w: np.ndarray, level: float, cell_max: float = 1.0) -> tuple[bool, float, float, int]:
    idx = w != 0
    mc = m[:, idx]
    vals = mc[np.isfinite(mc)]
    r = m.shape[-1]
    half = r // 2
    disjoint = mc[..., np.arange(0, 2 * half, 2), np.arange(1, 2 * half, 2)]  # (n, K, half)
    n_pairs = int(np.isfinite(disjoint).sum(axis=(0, 2)).min()) if half else 0
    if vals.size == 0 or np.any(vals != 0) or n_pairs == 0:
        return False, float("nan"), float("nan"), n_pairs
    u = min(iv.zero_event_upper(n_pairs, (1.0 - level) / int(idx.sum())), cell_max)
    return True, -u * float(-w[w < 0].sum()), u * float(w[w > 0].sum()), n_pairs


def _zero_note(n_pairs: int, low: float, high: float) -> str:
    return (
        f"zero observed events in all contrast cells; NOT evidence of no effect. Exact bound from N={n_pairs} "
        f"disjoint pairs per cell (Bonferroni over cells): contrast in [{low:.4f}, {high:.4f}]"
    )


# ------------------------------------------------------------------------------------------------- method A


def method_a(m: np.ndarray, w: np.ndarray, level: float = LEVEL, cell_max: float = 1.0) -> dict:
    """Generalised split-pair interval and t-test p-value (module docstring)."""
    n, _, r = m.shape[0], m.shape[1], m.shape[-1]
    half = r // 2
    idx = w != 0
    pa = m[:, idx][..., np.arange(0, 2 * half, 2), np.arange(1, 2 * half, 2)]  # (n, K, half)
    pairs_dropped = int((~np.isfinite(pa)).sum())
    complete = np.isfinite(pa).all(axis=1)  # (n, half)
    c = np.einsum("nkj,k->nj", np.nan_to_num(pa), w[idx])
    c = np.where(complete, c, np.nan)
    m_i = complete.sum(axis=1)
    used = m_i >= 1
    out: dict = {
        "method": "A",
        "level": level,
        "n_pairs_per_task": half,
        "rep_dropped_odd_r": bool(r % 2),
        "pairs_dropped": pairs_dropped,
        "pairs_unusable": int(n * half - complete.sum()),
        "n_tasks_used": int(used.sum()),
        "n_tasks_excluded": int(n - used.sum()),
        "zero_event": False,
        "degenerate": False,
        "estimable": True,
        "note": "",
    }
    point = float(np.nanmean(np.nanmean(c[used], axis=1))) if used.any() else float("nan")
    out["point_pairs"] = point
    zero, zlo, zhi, npairs = _zero_event(m, w, level, cell_max)
    if zero:
        out.update(low=zlo, high=zhi, se=float("nan"), df=float("nan"), p_value=1.0, zero_event=True)
        out["note"] = _zero_note(npairs, zlo, zhi)
        return out
    multi = m_i >= 2
    if not multi.any():
        out.update(low=float("nan"), high=float("nan"), se=float("nan"), df=float("nan"), p_value=float("nan"))
        out["estimable"] = False
        out["note"] = f"method A not estimable: needs >= 2 disjoint rep pairs per task (r={r} gives {half})"
        return out
    s2 = np.array([np.nanvar(c[i], ddof=1) if multi[i] else np.nan for i in range(n)])
    pooled = float(np.nanmean(s2))
    a = np.where(multi, s2 / np.maximum(m_i, 1), np.where(m_i == 1, pooled, 0.0))
    dfi = np.where(multi, m_i - 1, 1)
    a_used, df_used = a[used], dfi[used]
    nu = int(used.sum())
    se = float(np.sqrt(a_used.sum()) / nu)
    denom = float((a_used**2 / df_used).sum())
    df = float(a_used.sum() ** 2 / denom) if denom > 0 else 1.0
    df = max(df, 1.0)
    if se == 0:
        out.update(low=point, high=point, se=0.0, df=df, p_value=float("nan"), degenerate=True)
        out["note"] = "degenerate zero-width interval despite observed events; classify as inconclusive"
        return out
    tq = float(stats.t.ppf(0.5 + level / 2.0, df))
    out.update(
        low=point - tq * se,
        high=point + tq * se,
        se=se,
        df=df,
        p_value=float(2.0 * stats.t.sf(abs(point / se), df)),
    )
    if (m_i == 1).any():
        out["note"] = f"{int((m_i == 1).sum())} task(s) with one usable pair: pooled variance, df 1"
    return out


# ------------------------------------------------------------------------------------------ bootstraps


def _boot_result(
    method: str,
    point: float,
    samples: np.ndarray,
    m: np.ndarray,
    w: np.ndarray,
    level: float,
    note: str,
    cell_max: float = 1.0,
) -> dict:
    out = {"method": method, "level": level, "point": point, "zero_event": False, "degenerate": False, "note": note}
    zero, zlo, zhi, npairs = _zero_event(m, w, level, cell_max)
    if zero:
        out.update(low=zlo, high=zhi, zero_event=True, note=_zero_note(npairs, zlo, zhi) + "; " + note)
        return out
    s = samples[np.isfinite(samples)]
    if s.size == 0:
        out.update(low=float("nan"), high=float("nan"), note="no finite bootstrap replicate; " + note)
        return out
    lo, hi = np.quantile(s, [0.5 - level / 2.0, 0.5 + level / 2.0])
    out.update(low=float(lo), high=float(hi))
    if np.isclose(lo, hi):
        out["degenerate"] = True
        out["note"] = "degenerate zero-width interval despite observed events; classify as inconclusive; " + note
    return out


def method_c(
    m: np.ndarray,
    w: np.ndarray,
    seed: int,
    n_boot: int = iv.B_DEFAULT,
    level: float = LEVEL,
    chunk: int = 250,
    cell_max: float = 1.0,
) -> dict:
    """Rep bootstrap paired by rep (shared index vector per task across cells), rescaled, percentile."""
    n, r = m.shape[0], m.shape[-1]
    idx_c = w != 0
    mc = m[:, idx_c].copy()  # (n, K, r, r)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, r, size=(n_boot, n, r))
    offdiag = ~np.eye(r, dtype=bool)
    samples = np.empty(n_boot)
    ti = np.arange(n)[None, :, None, None, None]
    ki = np.arange(mc.shape[1])[None, None, :, None, None]
    for s0 in range(0, n_boot, chunk):
        ib = idx[s0 : s0 + chunk]
        g = mc[ti, ki, ib[:, :, None, :, None], ib[:, :, None, None, :]]  # (b, n, K, r, r)
        g = np.where(offdiag, g, np.nan)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            v = np.nanmean(g, axis=(-1, -2)) * r / (r - 1)
            ct = v @ w[idx_c]
            samples[s0 : s0 + chunk] = np.nanmean(ct, axis=1)
    point, _ = contrast_point(cell_values(m), w)
    return _boot_result(
        "C", point, samples, m, w, level, f"rep bootstrap paired by rep, rescaled, B={n_boot}", cell_max
    )


def task_bootstrap(
    m: np.ndarray, w: np.ndarray, seed: int, n_boot: int = iv.B_DEFAULT, level: float = LEVEL, cell_max: float = 1.0
) -> dict:
    point, ci = contrast_point(cell_values(m), w)
    c = ci[np.isfinite(ci)]
    rng = np.random.default_rng(seed)
    samples = c[rng.integers(0, c.size, size=(n_boot, c.size))].mean(axis=1) if c.size else np.full(n_boot, np.nan)
    return _boot_result("TB", point, samples, m, w, level, f"{iv.SENSITIVITY_LABEL}; B={n_boot}", cell_max)


def method_b(x: np.ndarray, w: np.ndarray, level: float = LEVEL) -> dict:
    """Simultaneous Clopper–Pearson propagation for a V contrast from a ``(n, 8, r)`` success array (NaN missing)."""
    x = np.asarray(x, dtype=float)
    idx = w != 0
    xc = x[:, idx]
    n, k_cells = xc.shape[0], xc.shape[1]
    alpha_each = (1.0 - level) / (n * k_cells)
    k = np.nansum(xc, axis=-1).astype(int)
    nr = np.isfinite(xc).sum(axis=-1)
    glo, ghi = np.zeros(k.shape), np.full(k.shape, 0.5)
    for rr in np.unique(nr):
        if rr < 1:
            continue
        gmin, gmax = iv._cp_g_table(int(rr), alpha_each)
        sel = nr == rr
        glo[sel], ghi[sel] = gmin[k[sel]], gmax[k[sel]]
    vlo, vhi = glo.mean(axis=0), ghi.mean(axis=0)
    wc = w[idx]
    low = float((wc * np.where(wc > 0, vlo, vhi)).sum())
    high = float((wc * np.where(wc > 0, vhi, vlo)).sum())
    point, _ = contrast_point(cell_values(success_pair_matrix(x)), w)
    return {
        "method": "B", "level": level, "point": point, "low": low, "high": high, "zero_event": False,
        "degenerate": False, "note": "simultaneous Clopper-Pearson (Bonferroni over task x cell), conservative",
    }  # fmt: skip


# ------------------------------------------------------------------------------------------------- Holm


def holm(pvalues: dict[str, float], alpha: float = 0.05) -> dict[str, dict]:
    """Holm step-down. NaN p-values count in the family size, are ordered last and are never rejected."""
    names = list(pvalues)
    mfam = len(names)
    order = sorted(names, key=lambda k: (not np.isfinite(pvalues[k]), pvalues[k] if np.isfinite(pvalues[k]) else 0))
    out: dict[str, dict] = {}
    running, still = 0.0, True
    for rank, k in enumerate(order):
        p = pvalues[k]
        if not np.isfinite(p):
            out[k] = {"p": float("nan"), "p_holm": float("nan"), "reject": False, "rank": rank + 1}
            still = False
            continue
        adj = min(1.0, max(running, (mfam - rank) * p))
        running = adj
        still = still and p <= alpha / (mfam - rank)
        out[k] = {"p": float(p), "p_holm": float(adj), "reject": bool(still), "rank": rank + 1}
    return out


# ----------------------------------------------------------------------------------- S-discordance bound


def unit_s_diff(units: np.ndarray | Sequence, brackets: Sequence[tuple[str, str]]) -> np.ndarray:
    """Per (task, bracket, rep): 1.0 if the S1 unit differs from the paired S0 unit (same task, rep, D, E), 0.0 if
    identical, NaN if either is missing. ``units`` is the ``(n, 8, r)`` success array (NaN missing) or the
    ``[task][cell][rep]`` action-sequence list (None missing)."""
    if isinstance(units, np.ndarray):
        out = []
        for c1, c0 in brackets:
            a, b = units[:, CELLS8.index(c1)], units[:, CELLS8.index(c0)]
            out.append(np.where(np.isfinite(a) & np.isfinite(b), (a != b).astype(float), np.nan))
        return np.stack(out, axis=1)
    n, r = len(units), len(units[0][0])
    d = np.full((n, len(brackets), r), np.nan)
    for i in range(n):
        for k, (c1, c0) in enumerate(brackets):
            s1, s0 = units[i][CELLS8.index(c1)], units[i][CELLS8.index(c0)]
            for j in range(r):
                if s1[j] is not None and s0[j] is not None:
                    d[i, k, j] = float(list(s1[j]) != list(s0[j]))
    return d


def s_discordance_counts(diff: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """``diff``: ``(..., n, B, r)`` from :func:`unit_s_diff`. Blocks = (task, disjoint rep pair (2j, 2j+1)) complete in
    every bracket; a block is discordant if any of its 2·B unit comparisons differs. Returns (k, N)."""
    half = diff.shape[-1] // 2
    blk = diff[..., : 2 * half].reshape(*diff.shape[:-1], half, 2)  # (..., n, B, half, 2)
    complete = np.isfinite(blk).all(axis=(-3, -1))  # (..., n, half)
    disc = (np.nan_to_num(blk) > 0).any(axis=(-3, -1)) & complete  # (..., n, half)
    return disc.sum(axis=(-2, -1)), complete.sum(axis=(-2, -1))


def cp_upper(k: np.ndarray | int, n: np.ndarray | int, level: float = LEVEL) -> np.ndarray:
    """One-sided Clopper–Pearson upper bound for k/N (k=0: 1-alpha^(1/N); k=N or N=0: 1)."""
    k, n = np.asarray(k, dtype=float), np.asarray(n, dtype=float)
    alpha = 1.0 - level
    with np.errstate(divide="ignore", invalid="ignore"):
        u = stats.beta.ppf(level, k + 1, np.maximum(n - k, 1))
        u = np.where(k == 0, 1.0 - alpha ** (1.0 / np.maximum(n, 1)), u)
    return np.where((n == 0) | (k >= n), 1.0, u)


def s_discordance(diff: np.ndarray, level: float = LEVEL) -> dict:
    """k, N and the bound ``|contrast| <= c·U`` (c = number of brackets): a non-discordant block has every bracket's
    pair statistic difference exactly 0 and each lies in [-1, 1]; blocks are independent, and for heterogeneous
    block probabilities the CP bound on the mean holds (product inequality for k = 0)."""
    k, n_blocks = s_discordance_counts(diff)
    c = diff.shape[-2]
    u = float(cp_upper(k, n_blocks, level))
    return {"k": int(k), "N": int(n_blocks), "brackets": c, "U": u, "bound": c * u}


def apply_s_discordance(a: dict, disc: dict) -> dict:
    """Replace a degenerate (zero-width) method-A interval by ``[-bound, bound]``; other branches unchanged."""
    out = dict(a)
    out["s_discordance"] = disc
    out["s_discordance_bound"] = False
    if a.get("degenerate") and not a.get("zero_event"):
        b = disc["bound"]
        out.update(low=-b, high=b, degenerate=False, s_discordance_bound=True)
        out["note"] = (
            f"method A zero-width (S1 runs reproduce S0 runs); S-discordance bound used: k={disc['k']} discordant of "
            f"N={disc['N']} (task, rep-pair) blocks, |contrast| <= {disc['brackets']} x {disc['U']:.4f} = {b:.4f}"
        )
    return out
