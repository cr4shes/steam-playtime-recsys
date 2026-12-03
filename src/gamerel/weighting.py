"""Proposal-v5 weights fitted exclusively from the supplied training interactions."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import rankdata

VARIANTS = ('W0', 'W1', 'W1_EPS', 'W1_CAL', 'W2', 'W3')


def weights(train: pd.DataFrame, variant: str = 'W0', *, c: float = 60.0,
            lam: float = 15.0, eps: float = 0.05, floor: float = 0.05) -> np.ndarray:
    if variant not in VARIANTS:
        raise ValueError(f'Unknown weight variant: {variant}')
    if not np.isfinite([c, lam, eps]).all() or c <= 0 or lam < 0 or not 0 < eps < 1:
        raise ValueError('Require finite c>0, lambda>=0 and 0<epsilon<1')
    with np.errstate(over='ignore', under='ignore'):
        stored_floor = np.float32(floor)
    if not np.isfinite(floor) or not np.isfinite(stored_floor) or stored_floor <= 0:
        raise ValueError('W1_EPS floor must be finite and strictly positive')
    minutes = pd.to_numeric(train['playtime_minutes'], errors='raise').to_numpy(dtype=float)
    observed = ~np.isnan(minutes)
    if not np.isfinite(minutes[observed]).all() or (minutes[observed] < 0).any():
        raise ValueError('Observed durations must be finite and nonnegative')
    if variant == 'W0':
        return np.ones(len(train), dtype=np.float32)
    if variant in ('W1', 'W1_EPS', 'W1_CAL'):
        # Preserve proposal W1 exactly; zero-minute ownership has zero graph weight.
        # A separate binary mask retains ownership even when this graph edge is zero.
        if not observed.any():
            value = eps + (1 - eps) * 0.5 if variant == 'W1_CAL' else max(1.0, floor) if variant == 'W1_EPS' else 1.0
            return np.full(len(train), value, dtype=np.float32)
        median = float(np.median(minutes[observed]))
        raw = np.log1p(np.where(observed, minutes, median) / c)
        if variant == 'W1_EPS':
            raw = np.maximum(raw, floor)
        if variant == 'W1_CAL':
            target = eps + (1 - eps) * 0.5  # W2's training mean, including neutral missing rows
            mean = float(raw.mean())
            # All-zero observations cannot be rescaled to a positive mean.
            if mean == 0:
                raise ValueError('W1_CAL undefined when the training log-weight mean is zero')
            raw *= target / mean
        return raw.astype(np.float32)

    local = np.full(len(train), 0.5)
    global_q = np.full(len(train), 0.5)
    counts = np.zeros(len(train), dtype=np.int64)
    if observed.any():
        ordered = np.sort(minutes[observed]); h = minutes[observed]
        global_q[observed] = (np.searchsorted(ordered, h, 'left')
                             + np.searchsorted(ordered, h, 'right')) / (2 * len(ordered))
        groups = train['item_id'].to_numpy()
        for _, positions in pd.Series(np.arange(len(train)))[observed].groupby(groups[observed], sort=False):
            pos = positions.to_numpy(dtype=np.int64)
            local[pos] = (rankdata(minutes[pos], method='average') - 0.5) / len(pos)
            counts[pos] = len(pos)
    if variant == 'W2':
        q = local
    else:
        q = np.divide(counts * local + lam * global_q, counts + lam,
                      out=np.full(len(train), 0.5), where=counts + lam > 0)
        q[~observed] = 0.5
    return (eps + (1 - eps) * q).astype(np.float32)


def weight_summary(values: np.ndarray) -> dict:
    x = np.asarray(values, dtype=float)
    return {'count': len(x), 'min': float(x.min()), 'max': float(x.max()),
            'mean': float(x.mean()), 'std': float(x.std()),
            'quantiles': {str(q): float(np.quantile(x, q)) for q in (0.1, 0.5, 0.9, 0.99)},
            'zero_count': int((x == 0).sum())}
