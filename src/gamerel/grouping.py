"""Item groups fitted only from observed training durations (including zero)."""
from __future__ import annotations

import pandas as pd
import numpy as np
import hashlib
import json


def observed_playtime_groups(train: pd.DataFrame, items: pd.Index) -> dict[str, set]:
    counts = train.groupby('item_id')['playtime_minutes'].count().reindex(items, fill_value=0)
    return {'n_lt_30': set(items[counts.to_numpy() < 30]),
            'n_30_99': set(items[(counts.to_numpy() >= 30) & (counts.to_numpy() < 100)]),
            'n_ge_100': set(items[counts.to_numpy() >= 100])}


def popularity_tail(train: pd.DataFrame, items: pd.Index):
    """Least-popular catalog tercile; ownership counts include missing durations."""
    if not len(items) or not items.is_unique:
        raise ValueError('A nonempty unique training catalog is required')
    counts = train.groupby('item_id').size().reindex(items, fill_value=0).to_numpy()
    count = (len(items)+2)//3
    positions = np.argsort(counts, kind='stable')[:count]
    return set(items[positions]), {
        'fitted_on': 'binary_training_ownership_counts',
        'definition': 'least_popular_ceil_catalog_size_divided_by_3',
        'boundary_ties': 'stable_training_catalog_order',
        'tail_catalog_items': count, 'catalog_items': len(items),
        'maximum_tail_training_interactions': int(counts[positions[-1]]),
        'assignment_sha256': hashlib.sha256(json.dumps(sorted(map(int,positions))).encode()).hexdigest()}
