"""PROTOCOL §8 result classification (thin layer over :func:`intervals.classify`).

``delta`` is preregistered (0.10 absolute disagreement probability) and passed in, never chosen from data.
A not-estimable interval (NaN bounds) or a degenerate zero-width interval is "inconclusive"; a zero-event bound
is classified like any other interval (it contains 0, so it is never "informative").
"""

from __future__ import annotations

import math

from agentvar.analysis.confirmatory.intervals import INCONCLUSIVE, INFORMATIVE, PRECISE, classify

DELTA = 0.10
CLASSES = (INFORMATIVE, PRECISE, INCONCLUSIVE)

__all__ = ["CLASSES", "DELTA", "INCONCLUSIVE", "INFORMATIVE", "PRECISE", "classify", "classify_result"]


def classify_result(res: dict, delta: float = DELTA) -> str:
    """Classify an interval-result dict with keys ``low``, ``high`` and optional ``degenerate``."""
    lo, hi = res.get("low"), res.get("high")
    if lo is None or hi is None or not (math.isfinite(lo) and math.isfinite(hi)):
        return INCONCLUSIVE
    return classify(lo, hi, delta, bool(res.get("degenerate", False)))
