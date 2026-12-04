"""Proposal-v5 weights fitted exclusively from the supplied training interactions."""
from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd
from scipy.stats import rankdata

VARIANTS = ('W0', 'W1', 'W1_EPS', 'W1_CAL', 'W2', 'W2_SHUF', 'W3')


def weights(train: pd.DataFrame, variant: str = 'W0', *, c: float = 60.0,
            lam: float = 15.0, eps: float = 0.05, floor: float = 0.05,
            seed: int | None = None) -> np.ndarray:
    if variant not in VARIANTS:
        raise ValueError(f'Unknown weight variant: {variant}')
    if variant == 'W2_SHUF':
        base = weights(train, 'W2', c=c, lam=lam, eps=eps, floor=floor)
        return shuffle_w2_weights(train, base, seed)[0]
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


def shuffle_w2_weights(train: pd.DataFrame, base_weights: np.ndarray,
                       seed: int) -> tuple[np.ndarray, dict]:
    """Permute supplied W2 weights within each game's observed-duration rows.

    Items follow their first occurrence in ``train``, before missing durations
    are excluded, and each item's rows retain their original positional order.
    Missing-duration weights are copied exactly. Zero durations are observed.
    ``eligible_items`` counts games with any observed duration;
    ``permutable_items`` counts games with at least two distinct eligible weights.
    ``single_or_constant_items`` includes games with no observed durations.
    Hashes describe each entire array's C-order bytes; no identifiers are emitted.
    """
    if (isinstance(seed, (bool, np.bool_))
            or not isinstance(seed, (int, np.integer)) or not 0 <= seed <= 2**32 - 1):
        raise ValueError('W2_SHUF seed must be an integer in [0, 2**32 - 1], excluding bool')
    seed = int(seed)
    base = np.asarray(base_weights)
    if base.ndim != 1 or len(base) != len(train):
        raise ValueError('Require one base weight per training row')
    minutes = pd.to_numeric(train['playtime_minutes'], errors='raise').to_numpy(dtype=float)
    observed = ~np.isnan(minutes)
    if not np.isfinite(minutes[observed]).all() or (minutes[observed] < 0).any():
        raise ValueError('Observed durations must be finite and nonnegative')

    shuffled = base.copy()
    rng = np.random.default_rng(seed)
    changed_edges = changed_items = eligible_items = permutable_items = 0
    single_or_constant_items = missing_only_items = 0
    multisets_preserved = True
    rows = pd.Series(np.arange(len(train), dtype=np.int64))
    for _, positions in rows.groupby(train['item_id'].to_numpy(), sort=False, dropna=False):
        pos = positions.to_numpy(dtype=np.int64)
        pos = pos[observed[pos]]
        if not len(pos):
            missing_only_items += 1
            single_or_constant_items += 1
            continue
        eligible_items += 1
        before = base[pos]
        if np.unique(before).size > 1:
            permutable_items += 1
        else:
            single_or_constant_items += 1
        shuffled[pos] = rng.permutation(before)
        after = shuffled[pos]
        multisets_preserved &= bool(np.array_equal(np.sort(before), np.sort(after)))
        changed = int(np.count_nonzero(before != after))
        changed_edges += changed
        changed_items += int(changed > 0)
    if not multisets_preserved:
        raise RuntimeError('W2_SHUF failed to preserve per-item weight multisets')
    diagnostic = {
        'eligible_edges': int(observed.sum()),
        'missing_edges': int((~observed).sum()),
        'changed_edges': changed_edges,
        'changed_items': changed_items,
        'eligible_items': eligible_items,
        'permutable_items': permutable_items,
        'single_or_constant_items': single_or_constant_items,
        'missing_only_items': missing_only_items,
        'seed': seed,
        'bit_generator': type(rng.bit_generator).__name__,
        'per_item_multisets_preserved': multisets_preserved,
        'weights_before_sha256': hashlib.sha256(base.tobytes()).hexdigest(),
        'weights_after_sha256': hashlib.sha256(shuffled.tobytes()).hexdigest(),
    }
    return shuffled, diagnostic


def weight_summary(values: np.ndarray) -> dict:
    x = np.asarray(values, dtype=float)
    return {'count': len(x), 'min': float(x.min()), 'max': float(x.max()),
            'mean': float(x.mean()), 'std': float(x.std()),
            'quantiles': {str(q): float(np.quantile(x, q)) for q in (0.1, 0.5, 0.9, 0.99)},
            'zero_count': int((x == 0).sum())}
