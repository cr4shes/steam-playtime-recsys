"""Full training-catalog metrics with an independent binary ownership mask."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse


def evaluate(model, train_matrix: sparse.csr_matrix, holdout: pd.DataFrame,
             users: pd.Index, items: pd.Index, *, seen_matrix: sparse.csr_matrix,
             k_values=(10, 20), batch_size=256) -> dict:
    if not k_values or any(not isinstance(k, int) or k <= 0 for k in k_values):
        raise ValueError('k_values must contain positive integers')
    if not isinstance(batch_size, int) or batch_size < 1:
        raise ValueError('batch_size must be a positive integer')
    k_values = tuple(sorted(set(k_values)))
    shape = (len(users), len(items))
    if not len(items) or train_matrix.shape != shape or seen_matrix.shape != shape:
        raise ValueError('Nonempty catalog and matching history/mask/mapping shapes required')
    relevant = {}
    for user, item in zip(holdout.user_id, holdout.item_id):
        relevant.setdefault(user, set()).add(item)
    user_ids = list(relevant)
    cold_users = n_eval = 0
    per_user = {f'{metric}@{k}': [] for metric in ('recall', 'ndcg') for k in k_values}
    recommended = set()
    user_to_row = pd.Series(np.arange(len(users)), index=users)
    cols = items.to_numpy()
    max_k = min(max(k_values), len(cols))
    for start in range(0, len(user_ids), batch_size):
        batch = user_ids[start:start + batch_size]
        known = [u for u in batch if u in user_to_row.index]
        cold_users += len(batch) - len(known)
        if not known:
            continue
        row_ids = user_to_row.loc[known].to_numpy(dtype=int)
        history = train_matrix[row_ids]
        ownership = seen_matrix[row_ids].tocsr()
        scores = np.array(model.predict(history), dtype=float, copy=True)
        if scores.shape != (len(known), len(cols)) or not np.isfinite(scores).all():
            raise ValueError('Model must return finite scores for the full training catalog')
        for j, user in enumerate(known):
            mask = ownership[j]
            scores[j, mask.indices[mask.data != 0]] = -np.inf
            eligible = np.flatnonzero(np.isfinite(scores[j]))
            order = np.argsort(-scores[j, eligible], kind='stable')[:max_k]
            predicted = cols[eligible[order]]
            truth = relevant[user]
            hits = np.array([item in truth for item in predicted], dtype=float)
            n_eval += 1
            recommended.update(predicted.tolist())
            for k in k_values:
                per_user[f'recall@{k}'].append(float(hits[:k].sum()) / len(truth))
                discounts = 1 / np.log2(np.arange(2, min(k, len(hits)) + 2))
                dcg = float((hits[:k] * discounts).sum())
                ideal = float((1 / np.log2(np.arange(2, min(k, len(truth)) + 2))).sum())
                per_user[f'ndcg@{k}'].append(dcg / ideal)
    result = {key: float(np.mean(values)) if values else None for key, values in per_user.items()}
    warm = holdout.user_id.isin(users)
    cold_items = ~holdout.item_id.isin(items)
    result.update(evaluated_users=n_eval, cold_users_excluded=cold_users,
                  heldout_interactions=int(len(holdout)),
                  evaluated_heldout_interactions=int(warm.sum()),
                  cold_items_counted_as_misses=int((warm & cold_items).sum()),
                  cold_item_interactions_total=int(cold_items.sum()),
                  coverage_at_max_k=len(recommended) / len(items))
    return result
