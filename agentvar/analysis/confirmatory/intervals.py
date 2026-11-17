"""Interval methods for theta on the fixed task panel (PROTOCOL §7), plus §8 classification.

Input everywhere: a success array ``(n_tasks, 4, r)`` in :data:`metrics.THETA_CELLS` order, reps paired across
cells by CRN block index. The estimand is theta of the *fixed* panel; only rep-level randomness is resampled
by the primary candidates A/B/C. The task bootstrap answers a different question and is labelled
"approximate sensitivity analysis" only.

Methods
-------
A  Split-pair blocks. Reps are cut into ``m = r // 2`` disjoint pairs (2j, 2j+1); per pair the disagreement
   indicator ``1[x_a != x_b]`` is unbiased for ``2p(1-p)`` and pairs are independent. Per task the m pair
   contrasts are i.i.d., so ``SE^2 = sum_i s_i^2 / m / n^2`` with Welch–Satterthwaite df and a t quantile.
   Fragile: only m = 2 (r=4) or 3 (r=6) pairs per task, and rare events give s_i = 0 for most tasks.
B  Simultaneous Clopper–Pearson. Each p_ic gets a CP interval at level ``1 - alpha/(n*4)`` (Bonferroni);
   each is mapped to bounds on ``g(p) = 2p(1-p)`` (non-monotone: upper = 0.5 if the interval contains 0.5),
   averaged to bounds on V_c and combined into theta by interval arithmetic. Coverage >= 1-alpha by
   construction (if reps within a task×cell are i.i.d.), typically very wide.
C  Within-cell rep bootstrap, paired by rep. Tasks fixed; per task one vector of r rep indices is drawn with
   replacement and applied to all four cells (keeps CRN pairing). On the bootstrap sample we use the
   rescaled estimator ``2k*(r-k*)/(r-1)^2`` (= unbiased formula × r/(r-1)) so that the bootstrap mean equals the
   observed estimate (the plain formula has bootstrap mean ``(r-1)/r`` × estimate). Percentile interval.
TB Task bootstrap (sensitivity only): resample the per-task contrasts with replacement; percentile interval.
   "approximate sensitivity analysis; does not guarantee coverage for future tasks".

Zero events
-----------
If no task shows any disagreement in any of the four cells, A/C/TB would return a zero-width interval at 0.
That is never reported as "no effect". Instead we return the exact upper-bound interval: with
``N = n_tasks * (r // 2)`` independent disjoint pairs per cell and zero discordant pairs, the one-sided bound
``U = 1 - (alpha/4)^(1/N)`` holds for the panel-mean pair disagreement of each of the 4 cells simultaneously
(heterogeneous p: ``prod(1-q_j) <= (1-mean q)^N``), hence ``theta in [-2U, 2U]``. Any other zero-width
interval is flagged ``degenerate`` and classified "inconclusive".
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from functools import lru_cache

import numpy as np
from scipy import stats

from agentvar.analysis.confirmatory.metrics import THETA_WEIGHTS, _as_success, task_theta, theta, v_from_counts

LEVEL = 0.95
B_DEFAULT = 2000
SENSITIVITY_LABEL = "approximate sensitivity analysis; does not guarantee coverage for future tasks"
METHODS = ("A", "B", "C", "TB")


@dataclass(frozen=True)
class IntervalResult:
    method: str
    point: float
    low: float
    high: float
    level: float
    zero_event: bool = False
    degenerate: bool = False
    note: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


# --------------------------------------------------------------------------------------------- zero-event bound


def zero_event_upper(n_independent: int, alpha: float) -> float:
    """Exact one-sided (1-alpha) upper bound on a probability when 0 events occur in n independent trials."""
    if n_independent < 1:
        raise ValueError("n_independent must be >= 1")
    return 1.0 - alpha ** (1.0 / n_independent)


def zero_event_theta_bound(n_tasks: int, r: int, level: float = LEVEL) -> float:
    """Half-width ``2U`` of the zero-event theta interval (see module docstring)."""
    alpha = 1.0 - level
    return 2.0 * zero_event_upper(n_tasks * (r // 2), alpha / 4.0)


def _zero_event_mask(x: np.ndarray) -> np.ndarray:
    """True where every task×cell is constant over reps (no disagreement anywhere). x: (..., n, 4, r)."""
    k = x.sum(axis=-1)
    r = x.shape[-1]
    return ((k == 0) | (k == r)).all(axis=(-1, -2))


def _zero_note(n_tasks: int, r: int, level: float) -> str:
    h = zero_event_theta_bound(n_tasks, r, level)
    return (
        f"zero observed disagreement in all 4 cells; NOT evidence of no effect. Exact bound: per-cell V <= {h / 2:.4f}"
        f" (N={n_tasks * (r // 2)} disjoint pairs/cell, Bonferroni over 4 cells), so |theta| <= {h:.4f}"
    )


# ------------------------------------------------------------------------------------------------------- method A


def method_a_batch(x: np.ndarray, level: float = LEVEL) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Split-pair intervals for a batch ``(S, n, 4, r)``. Returns (point, low, high, zero_event)."""
    x = np.asarray(x, dtype=bool)
    n, r = x.shape[-3], x.shape[-1]
    m = r // 2
    if m < 2:
        raise ValueError("method A needs r >= 4 (at least two disjoint pairs)")
    d = (x[..., 0 : 2 * m : 2] != x[..., 1 : 2 * m : 2]).astype(float)  # (S, n, 4, m)
    c = np.einsum("...cm,c->...m", d, THETA_WEIGHTS)  # (S, n, m)
    point = c.mean(axis=(-1, -2))
    a = c.var(axis=-1, ddof=1) / m  # per-task variance of the task mean, (S, n)
    se = np.sqrt(a.sum(axis=-1)) / n
    with np.errstate(divide="ignore", invalid="ignore"):
        df = a.sum(axis=-1) ** 2 / (a**2 / (m - 1)).sum(axis=-1)
    df = np.where(np.isfinite(df), np.maximum(df, 1.0), 1.0)
    tq = stats.t.ppf(0.5 + level / 2.0, df)
    low, high = point - tq * se, point + tq * se
    zero = _zero_event_mask(x)
    h = zero_event_theta_bound(n, r, level)
    low = np.where(zero, -h, low)
    high = np.where(zero, h, high)
    return point, low, high, zero


# ------------------------------------------------------------------------------------------------------- method B


@lru_cache(maxsize=64)
def _cp_g_table(r: int, alpha_each: float) -> tuple[np.ndarray, np.ndarray]:
    """Bounds on g(p)=2p(1-p) implied by the two-sided CP interval for p, for k = 0..r."""
    k = np.arange(r + 1)
    lo = np.where(k == 0, 0.0, stats.beta.ppf(alpha_each / 2.0, np.maximum(k, 1), r - k + 1))
    hi = np.where(k == r, 1.0, stats.beta.ppf(1.0 - alpha_each / 2.0, k + 1, np.maximum(r - k, 1)))
    g_lo, g_hi = 2 * lo * (1 - lo), 2 * hi * (1 - hi)
    gmin = np.minimum(g_lo, g_hi)
    gmax = np.where((lo <= 0.5) & (hi >= 0.5), 0.5, np.maximum(g_lo, g_hi))
    return gmin, gmax


def method_b_batch(x: np.ndarray, level: float = LEVEL) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Simultaneous CP propagation for a batch ``(S, n, 4, r)``. Returns (point, low, high)."""
    x = np.asarray(x, dtype=bool)
    n, ncell, r = x.shape[-3], x.shape[-2], x.shape[-1]
    alpha_each = (1.0 - level) / (n * ncell)
    gmin, gmax = _cp_g_table(r, alpha_each)
    k = x.sum(axis=-1)
    vlo, vhi = gmin[k].mean(axis=-2), gmax[k].mean(axis=-2)  # (S, 4)
    pos = THETA_WEIGHTS > 0
    low = (vlo[..., pos]).sum(axis=-1) - (vhi[..., ~pos]).sum(axis=-1)
    high = (vhi[..., pos]).sum(axis=-1) - (vlo[..., ~pos]).sum(axis=-1)
    point = task_theta(v_from_counts(k, r)).mean(axis=-1)
    return point, low, high


# ------------------------------------------------------------------------------------------------- bootstraps


def _percentile(samples: np.ndarray, level: float) -> tuple[float, float]:
    q = np.quantile(samples, [0.5 - level / 2.0, 0.5 + level / 2.0])
    return float(q[0]), float(q[1])


def rep_bootstrap_samples(x: np.ndarray, n_boot: int, seed: int) -> np.ndarray:
    """Method C bootstrap replicates of theta (rescaled estimator), reps paired across cells."""
    x = _as_success(x)
    n, _, r = x.shape
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, r, size=(n_boot, n, r))
    xb = x[np.arange(n)[None, :, None], :, idx]  # (B, n, r, 4)
    k = xb.sum(axis=2)  # (B, n, 4)
    v = 2.0 * k * (r - k) / (r - 1) ** 2
    return task_theta(v).mean(axis=1)


def task_bootstrap_samples(x: np.ndarray, n_boot: int, seed: int) -> np.ndarray:
    """Task-bootstrap replicates of theta: tasks resampled with all their cells and reps (sensitivity only)."""
    x = _as_success(x)
    c = task_theta(v_from_counts(x.sum(axis=2), x.shape[2]))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, c.shape[0], size=(n_boot, c.shape[0]))
    return c[idx].mean(axis=1)


# ------------------------------------------------------------------------------------------------- public API


def _finish(
    method: str, point: float, low: float, high: float, x: np.ndarray, level: float, note: str = ""
) -> IntervalResult:
    n, _, r = x.shape
    zero = bool(_zero_event_mask(x))
    if zero and method != "B":
        h = zero_event_theta_bound(n, r, level)
        low, high = -h, h
        note = _zero_note(n, r, level) + ("; " + note if note else "")
    degenerate = (not zero) and np.isclose(low, high)
    if degenerate:
        note = "degenerate zero-width interval despite observed disagreement; classify as inconclusive" + (
            "; " + note if note else ""
        )
    return IntervalResult(method, float(point), float(low), float(high), level, zero, bool(degenerate), note)


def interval(
    x: np.ndarray, method: str, seed: int | None = None, level: float = LEVEL, n_boot: int = B_DEFAULT
) -> IntervalResult:
    """Interval for theta by ``method`` in {A, B, C, TB}. Bootstrap methods need an explicit seed
    (derive it with ``agentvar.seeds.H``, e.g. ``H("calib", "sim", ...)`` in simulations)."""
    x = _as_success(x)
    if x.shape[1] != 4:
        raise ValueError("cell axis must hold the 4 THETA_CELLS")
    if method == "A":
        p, lo, hi, _ = method_a_batch(x[None], level)
        return _finish("A", p[0], lo[0], hi[0], x, level, "split-pair; few pairs per task, fragile under rare events")
    if method == "B":
        p, lo, hi = method_b_batch(x[None], level)
        return _finish("B", p[0], lo[0], hi[0], x, level, "simultaneous Clopper-Pearson (Bonferroni over task x cell)")
    if method in ("C", "TB"):
        if seed is None:
            raise ValueError("bootstrap methods require an explicit seed from agentvar.seeds.H")
        if method == "C":
            s = rep_bootstrap_samples(x, n_boot, seed)
            note = f"rep bootstrap paired by rep, rescaled estimator, percentile, B={n_boot}"
        else:
            s = task_bootstrap_samples(x, n_boot, seed)
            note = f"{SENSITIVITY_LABEL}; B={n_boot}"
        lo, hi = _percentile(s, level)
        return _finish(method, theta(x), lo, hi, x, level, note)
    raise ValueError(f"unknown method {method!r}; expected one of {METHODS}")


# ------------------------------------------------------------------------------------------ §8 classification

INFORMATIVE = "informative effect"
PRECISE = "precise bound"
INCONCLUSIVE = "inconclusive"


def classify(low: float, high: float, delta: float, degenerate: bool = False) -> str:
    """PROTOCOL §8: excludes 0 -> informative; inside [-delta, delta] -> precise bound; else inconclusive."""
    if degenerate:
        return INCONCLUSIVE
    if low > 0 or high < 0:
        return INFORMATIVE
    if -delta <= low and high <= delta:
        return PRECISE
    return INCONCLUSIVE
