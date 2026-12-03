"""Item groups fitted only from observed training durations (including zero)."""
from __future__ import annotations

import pandas as pd


def observed_playtime_groups(train: pd.DataFrame, items: pd.Index) -> dict[str, set]:
    counts = train.groupby('item_id')['playtime_minutes'].count().reindex(items, fill_value=0)
    return {'n_lt_30': set(items[counts.to_numpy() < 30]),
            'n_30_99': set(items[(counts.to_numpy() >= 30) & (counts.to_numpy() < 100)]),
            'n_ge_100': set(items[counts.to_numpy() >= 100])}
