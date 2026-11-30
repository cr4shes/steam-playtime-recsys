"""Small statistics helpers shared by the audit and, later, the weighting schemes."""
from __future__ import annotations

import numpy as np


def midrank_percentile(sample: np.ndarray, value: float) -> float:
    """Empirical mid-rank percentile of ``value`` within ``sample`` (in [0, 1]).

    p(t) = (#{x < t} + 0.5 * #{x == t}) / n. Ties get the middle of their block, so
    a game where most players have the same duration does not push them to 0 or 1.
    """
    sample = np.sort(np.asarray(sample, dtype=float))
    n = sample.size
    if n == 0:
        return float("nan")
    below = np.searchsorted(sample, value, side="left")
    upto = np.searchsorted(sample, value, side="right")
    return float((below + 0.5 * (upto - below)) / n)


def gini(counts: np.ndarray) -> float:
    """Gini coefficient of non-negative counts (0 = equal, 1 = concentrated)."""
    x = np.sort(np.asarray(counts, dtype=float))
    if x.size == 0 or x.sum() == 0:
        return 0.0
    n = x.size
    cum = np.cumsum(x)
    return float((n + 1 - 2 * (cum / cum[-1]).sum()) / n)


def top_share(counts: np.ndarray, frac: float) -> float:
    """Share of the total held by the top ``frac`` of entries."""
    x = np.sort(np.asarray(counts, dtype=float))[::-1]
    k = max(1, int(round(frac * x.size)))
    return float(x[:k].sum() / x.sum())
