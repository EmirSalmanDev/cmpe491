"""Core estimators (PROTOCOL §7): disagreement probability V, the S×E interaction theta, action distance.

Conventions
-----------
A success array has shape ``(n_tasks, 4, r)`` with axis 1 ordered as :data:`THETA_CELLS`
(the four greedy cells used by theta) and axis 2 the repetition index. Repetition index ``j`` is the same
CRN block in every cell (same env/bg seeds), so reps are *paired* across cells.

* ``v_ic = 2k(r-k) / (r(r-1))`` — unbiased for ``2 p_ic (1 - p_ic)`` under i.i.d. runs within a task×cell;
  it equals the fraction of the r(r-1)/2 run pairs that disagree on success. It is the standard U-statistic,
  not a new metric.
* ``V_c = mean_i v_ic`` over the fixed task panel (the primary estimand is the fixed 24-task panel).
* ``theta = [V(D0,S1,E1) - V(D0,S0,E1)] - [V(D0,S1,E0) - V(D0,S0,E0)]``.

The r(r-1)/2 pairs inside a task×cell overlap (with r=4: six pairs from four runs); they are not independent
observations. Uncertainty is handled in :mod:`agentvar.analysis.confirmatory.intervals`.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import combinations

import numpy as np

THETA_CELLS: tuple[str, str, str, str] = ("D0S0E0", "D0S1E0", "D0S0E1", "D0S1E1")
# theta = V(S1E1) - V(S0E1) - V(S1E0) + V(S0E0), in THETA_CELLS order.
THETA_WEIGHTS: np.ndarray = np.array([1.0, -1.0, -1.0, 1.0])


def _as_success(success: np.ndarray) -> np.ndarray:
    x = np.asarray(success)
    if x.ndim != 3:
        raise ValueError(f"success array must be (task, cell, rep), got shape {x.shape}")
    if x.shape[2] < 2:
        raise ValueError("need r >= 2 repetitions to estimate disagreement")
    if x.dtype != bool:
        if not np.isin(x, (0, 1)).all():
            raise ValueError("success array must be boolean or 0/1")
        x = x.astype(bool)
    return x


def v_from_counts(k: np.ndarray | int, r: int) -> np.ndarray:
    """Unbiased disagreement estimator ``2k(r-k)/(r(r-1))`` from success counts ``k`` out of ``r``."""
    if r < 2:
        raise ValueError("r must be >= 2")
    k = np.asarray(k, dtype=float)
    if np.any((k < 0) | (k > r)):
        raise ValueError("k must be in [0, r]")
    return 2.0 * k * (r - k) / (r * (r - 1))


def v_ic(success: np.ndarray) -> np.ndarray:
    """Per task×cell disagreement estimates, shape ``(n_tasks, n_cells)``."""
    x = _as_success(success)
    r = x.shape[2]
    return v_from_counts(x.sum(axis=2), r)


def v_cell(success: np.ndarray) -> np.ndarray:
    """``V_c`` = mean over the task panel of ``v_ic``, shape ``(n_cells,)``."""
    return v_ic(success).mean(axis=0)


def task_theta(v: np.ndarray) -> np.ndarray:
    """Per-task interaction contrast from a ``(..., n_tasks, 4)`` array of per-cell values (THETA_CELLS order)."""
    v = np.asarray(v, dtype=float)
    if v.shape[-1] != 4:
        raise ValueError("last axis must hold the 4 THETA_CELLS")
    return v @ THETA_WEIGHTS


def theta(success: np.ndarray) -> float:
    """Point estimate of theta from a ``(n_tasks, 4, r)`` success array (cells in THETA_CELLS order)."""
    x = _as_success(success)
    if x.shape[1] != 4:
        raise ValueError("cell axis must hold the 4 THETA_CELLS")
    return float(task_theta(v_ic(x)).mean())


def true_v(p: np.ndarray) -> np.ndarray:
    """Exact disagreement probability ``2p(1-p)`` of two independent runs with success probability p."""
    p = np.asarray(p, dtype=float)
    return 2.0 * p * (1.0 - p)


def true_theta(p_cells: np.ndarray) -> float:
    """Exact theta of a fixed panel from a ``(n_tasks, 4)`` array of cell success probabilities."""
    return float(task_theta(true_v(p_cells)).mean())


# ---------------------------------------------------------------------------------------------- action distance


def levenshtein(a: Sequence[str], b: Sequence[str]) -> int:
    """Edit distance (unit insert/delete/substitute) between two sequences of hashable tokens."""
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ta in enumerate(a, start=1):
        cur = [i] + [0] * len(b)
        for j, tb in enumerate(b, start=1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ta != tb))
        prev = cur
    return prev[-1]


def normalized_action_distance(a: Sequence[str], b: Sequence[str]) -> float:
    """Levenshtein distance divided by the longer sequence length; two empty sequences have distance 0."""
    m = max(len(a), len(b))
    if m == 0:
        return 0.0
    return levenshtein(a, b) / m


def mean_pairwise_distance(seqs: Sequence[Sequence[str]]) -> float:
    """Mean normalized distance over the r(r-1)/2 run pairs of one task×cell (pairs overlap; not independent)."""
    if len(seqs) < 2:
        raise ValueError("need at least 2 sequences")
    d = [normalized_action_distance(seqs[i], seqs[j]) for i, j in combinations(range(len(seqs)), 2)]
    return float(np.mean(d))


def task_mean_distances(seqs_by_task: Sequence[Sequence[Sequence[str]]]) -> np.ndarray:
    """Per-task mean pairwise distance for one cell: input is ``[task][rep] -> sequence``."""
    return np.array([mean_pairwise_distance(s) for s in seqs_by_task], dtype=float)
