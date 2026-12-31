"""One "unplayed" state for the two ways this release records it.

A training duration is missing (``\\N``), a recorded zero, or positive. In this
release the first two are the same state under two codes: old accounts have
``\\N`` and almost no zeros, the newest accounts have zeros and no ``\\N``
(docs/MISSING_STATE_PROTOCOL.md). ``unify`` merges them. Every later weight then
depends on positive minutes and on one chosen weight for unplayed rows.

Ownership masks, graph equations and metrics are the existing ones. Weights use
training rows only; validation durations define targets and never enter a model.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .weighting import shuffle_w2_weights, weights

FAMILIES = ('CONST', 'W2', 'W2_SHUF', 'GLOBAL')
NEUTRAL = 0.525          # epsilon + (1-epsilon)/2 with epsilon=0.05
GLOBAL_LAMBDA = 1e9      # same GLOBAL endpoint as the December 5 control
PAIR_TESTS = ('relative', 'minutes', 'conflict', 'played')
STEAM_ID_BASE = 0x0110000100000000   # public constant; account number = SteamID64 - base


def unify(frame: pd.DataFrame) -> pd.DataFrame:
    """Copy with recorded zeros turned into missing durations; no row is dropped."""
    minutes = frame['playtime_minutes'].to_numpy(dtype=float)
    return frame.assign(playtime_minutes=np.where(minutes == 0, np.nan, minutes))


def family_weights(train: pd.DataFrame, family: str, seed: int | None = None) -> np.ndarray:
    """Weights of one family with its original neutral weight for missing rows.

    CONST gives every recorded row the same weight. It is stored divided by
    0.525: Turbo-CF rankings do not depend on a common scale, and at the neutral
    weight the array is exactly W0. On a unified frame the W2 percentiles and
    their shuffles use positive minutes only.
    """
    if family not in FAMILIES:
        raise ValueError(f'Unknown weight family: {family}')
    if (seed is not None) != (family == 'W2_SHUF'):
        raise ValueError('Exactly the W2_SHUF family takes a seed')
    if family == 'CONST':
        return np.ones(len(train), dtype=np.float32)
    if family == 'GLOBAL':
        return weights(train, 'W3', lam=GLOBAL_LAMBDA)
    base = weights(train, 'W2')
    return base if family == 'W2' else shuffle_w2_weights(train, base, seed)[0]


def often_unplayed_games(unified: pd.DataFrame, rate: float = 0.5) -> np.ndarray:
    """Training rows of games that at least ``rate`` of their owners never played."""
    unplayed = unified['playtime_minutes'].isna()
    return (unplayed.groupby(unified['item_id'].to_numpy()).transform('mean') >= rate).to_numpy()


def set_missing_weight(train: pd.DataFrame, base: np.ndarray, family: str, missing_weight: float,
                       where: np.ndarray | None = None) -> np.ndarray:
    """Copy ``base`` and replace only missing rows, optionally only those in ``where``.

    Zero removes the row from the graph and the history; ownership masks are a
    separate matrix and keep it.
    """
    if not np.isfinite(missing_weight) or not 0 <= missing_weight <= 1:
        raise ValueError('Missing weight must be in [0, 1]')
    if family not in FAMILIES or len(base) != len(train):
        raise ValueError('Known family and one base weight per training row required')
    result = np.array(base, dtype=np.float32, copy=True)
    rows = train['playtime_minutes'].isna().to_numpy()
    if where is not None:
        rows = rows & np.asarray(where, dtype=bool)
    result[rows] = missing_weight / NEUTRAL if family == 'CONST' else missing_weight
    return result


def coding_eras(train: pd.DataFrame, users: pd.Index, first_change: float) -> dict[str, np.ndarray]:
    """Split players by account number, which follows account creation order.

    old: below ``first_change``; new: above the last account that has any missing
    training duration; between: the rest. Only group sizes are ever reported.
    """
    account = pd.Series([int(u) - STEAM_ID_BASE for u in users], index=users)
    with_missing = train.loc[train['playtime_minutes'].isna(), 'user_id'].unique()
    last = account.loc[with_missing].max() if len(with_missing) else -1
    value = account.to_numpy()
    new = value > last
    old = ~new & (value < first_change)
    return {'old': old, 'between': ~new & ~old, 'new': new}


def target_states(valid: pd.DataFrame) -> dict[str, np.ndarray]:
    """Disjoint validation states after merging recorded zeros with missing rows."""
    minutes = valid['playtime_minutes'].to_numpy(dtype=float)
    observed = ~np.isnan(minutes)
    if not np.isfinite(minutes[observed]).all() or (minutes[observed] < 0).any():
        raise ValueError('Observed validation durations must be finite and nonnegative')
    return {'unplayed': ~observed | (minutes == 0),
            'under60': (minutes > 0) & (minutes < 60), 'h60': minutes >= 60}


def build_pairs(valid: pd.DataFrame, plan: dict, n_items: int) -> dict[str, list[np.ndarray]]:
    """(higher, lower) catalog positions of each user's held-out pairs, per test.

    ``valid`` and ``plan`` come from unified frames, so medians use positive minutes.
    relative: both played; at or above the game's training median beats below it.
    minutes: both played with unequal minutes; more minutes wins.
    conflict: the relative pairs whose higher game has fewer minutes.
    played: a played game beats an unplayed one.
    Cold games never enter; games without a training median never enter the
    tests that need one (relative, conflict).
    """
    minutes = valid['playtime_minutes'].to_numpy(dtype=float)
    item, user = plan['item_index'], plan['user_index']
    usable = (user >= 0) & (item < n_items)
    threshold = np.full(len(valid), np.nan)
    threshold[usable] = plan['thresholds']['median'][item[usable]]
    result = {name: [np.empty((0, 2), dtype=np.int64)] * len(plan['warm_users']) for name in PAIR_TESTS}
    order = np.flatnonzero(usable)
    order = order[np.argsort(user[order], kind='stable')]
    for rows in np.split(order, np.flatnonzero(np.diff(user[order])) + 1) if len(order) else []:
        t, m, i = minutes[rows], threshold[rows], item[rows]
        a, b = (x.ravel() for x in np.meshgrid(np.arange(len(rows)), np.arange(len(rows)), indexing='ij'))
        played, known = t > 0, np.isfinite(m)
        high, low = played & known & (t >= m), played & known & (t < m)
        chosen = {'relative': high[a] & low[b], 'minutes': played[a] & played[b] & (t[a] > t[b]),
                  'played': played[a] & ~played[b]}
        chosen['conflict'] = chosen['relative'] & (t[a] < t[b])
        for name, keep in chosen.items():
            if keep.any():
                result[name][int(user[rows[0]])] = np.stack([i[a[keep]], i[b[keep]]], axis=1)
    return result


def pair_points(scores: np.ndarray, pairs: np.ndarray) -> np.ndarray:
    """1 when the higher game of the pair scores higher, 0.5 on an exact tie, else 0."""
    difference = scores[pairs[:, 0]] - scores[pairs[:, 1]]
    return (difference > 0) + 0.5 * (difference == 0)


def score_users(model, history, binary, training_rows, pairs, *, k=20, batch_size=256):
    """Top-k unowned games, each user's mean pair points, and exact-tie counts.

    ``history`` may differ from the matrix that fitted ``model``. Pair scores are
    read before masking; a pair target owned in training is an error.
    """
    n = len(training_rows)
    rankings = np.empty((n, k), dtype=np.int32)
    accuracy = {name: np.full(n, np.nan) for name in pairs}
    ties = {name: 0 for name in pairs}
    for start in range(0, n, batch_size):
        rows = training_rows[start:start + batch_size]
        scores = np.asarray(model.predict(history[rows]), dtype=float)
        if scores.shape != (len(rows), binary.shape[1]) or not np.isfinite(scores).all():
            raise ValueError('Model must return finite scores for the full training catalog')
        owned = binary[rows]
        for j in range(len(rows)):
            seen = owned[j].indices
            for name, per_user in pairs.items():
                own = per_user[start + j]
                if len(own):
                    if np.isin(own, seen).any():
                        raise ValueError('Pair target is already owned in training')
                    points = pair_points(scores[j], own)
                    accuracy[name][start + j] = points.mean()
                    ties[name] += int((points == .5).sum())
            scores[j, seen] = -np.inf
            eligible = np.flatnonzero(np.isfinite(scores[j]))
            if len(eligible) < k:
                raise ValueError('Fewer than k unowned games')
            rankings[start + j] = eligible[np.argsort(-scores[j, eligible], kind='stable')[:k]]
    return rankings, accuracy, ties


def verdict(low: float, high: float, margin: float) -> dict[str, str]:
    """Direction and size are separate statements; both use the whole interval."""
    if not low <= high or margin <= 0:
        raise ValueError('Ordered interval and positive margin required')
    direction = 'positive' if low > 0 else 'negative' if high < 0 else 'open'
    size = ('at_least_margin' if low >= margin or high <= -margin else
            'smaller_than_margin' if -margin < low and high < margin else 'undetermined')
    return {'direction': direction, 'size': size}


def may_be_called_personal(direction: str, shuffle_intervals: list) -> bool:
    """A positive contrast is personal only if W2 also beats all three shuffles."""
    return (direction == 'positive' and len(shuffle_intervals) == 3
            and all(low > 0 for low, _ in shuffle_intervals))
