"""Full training-catalog metrics with an independent binary ownership mask."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse
import hashlib
import json


def evaluate(model, train_matrix: sparse.csr_matrix, holdout: pd.DataFrame,
             users: pd.Index, items: pd.Index, *, seen_matrix: sparse.csr_matrix,
             k_values=(10, 20), batch_size=256, return_per_user=False,
             item_groups: dict[str, set] | None = None, return_targets=False,
             tail_items: set | None = None) -> dict:
    if not k_values or any(not isinstance(k, int) or k <= 0 for k in k_values):
        raise ValueError('k_values must contain positive integers')
    if not isinstance(batch_size, int) or batch_size < 1:
        raise ValueError('batch_size must be a positive integer')
    k_values = tuple(sorted(set(k_values)))
    if return_targets and (item_groups is None or 20 not in k_values):
        raise ValueError('Target output requires item groups and K=20')
    if tail_items is not None and (20 not in k_values or not set(tail_items) <= set(items)):
        raise ValueError('Tail items must belong to the training catalog and require K=20')
    shape = (len(users), len(items))
    catalog = set(items)
    if not len(items) or train_matrix.shape != shape or seen_matrix.shape != shape:
        raise ValueError('Nonempty catalog and matching history/mask/mapping shapes required')
    relevant = {}
    for user, item in zip(holdout.user_id, holdout.item_id):
        relevant.setdefault(user, set()).add(item)
    # This ordering is independent of holdout row order, model, and batch size.
    user_ids = [u for u in users if u in relevant]
    cold_users_total = len(set(relevant) - set(users))
    cohort = {'count': len(user_ids), 'index_definition': 'zero_based_ascending_training_row_among_warm_validation_users',
              'sha256': hashlib.sha256(json.dumps(list(map(str, user_ids)), separators=(',', ':')).encode()).hexdigest()}
    user_values = {'evaluation_index': []}
    user_values.update({f'{metric}@{k}': [] for metric in ('recall', 'ndcg') for k in k_values})
    group_metrics = None
    target_values = {'evaluation_index': [], 'target_item_index': [], 'group': [], 'hit@20': []}
    item_indices = {item: position for position,item in enumerate(items)}
    cold_order = pd.unique(holdout.loc[~holdout.item_id.isin(items), 'item_id'])
    item_indices.update({item:len(items)+position for position,item in enumerate(cold_order)})
    item_to_group = {item:name for name,members in (item_groups or {}).items() for item in members}
    group_unique = {name:set() for name in (item_groups or {})}
    tail_slots = recommendation_slots = 0
    if item_groups is not None:
        all_members = [item for members in item_groups.values() for item in members]
        if len(all_members) != len(set(all_members)) or set(all_members) != set(items):
            raise ValueError('Item groups must partition the full training catalog')
        group_metrics = {name: {'catalog_items': len(members), 'relevant_interactions': 0,
                               **{f'hits@{k}': 0 for k in k_values}}
                         for name, members in item_groups.items()}
    ungrouped = 0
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
        # Factor models score known training rows directly. Recovering row identity
        # from weighted histories would lose owned W1 zero-duration interactions.
        indexed = getattr(model, 'predict_users', None)
        scores = np.array(indexed(row_ids) if callable(indexed) else model.predict(history),
                          dtype=float, copy=True)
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
            user_values['evaluation_index'].append(n_eval - 1)
            recommended.update(predicted.tolist())
            if tail_items is not None:
                recommendation_slots += len(predicted[:20])
                tail_slots += sum(item in tail_items for item in predicted[:20])
            if return_targets:
                predicted20 = set(predicted[:20])
                for item in sorted(truth, key=item_indices.__getitem__):
                    target_values['evaluation_index'].append(n_eval-1)
                    target_values['target_item_index'].append(item_indices[item])
                    target_values['group'].append(item_to_group.get(item, 'cold_unmapped'))
                    target_values['hit@20'].append(int(item in predicted20))
            for k in k_values:
                recall = float(hits[:k].sum()) / len(truth)
                per_user[f'recall@{k}'].append(recall)
                discounts = 1 / np.log2(np.arange(2, min(k, len(hits)) + 2))
                dcg = float((hits[:k] * discounts).sum())
                ideal = float((1 / np.log2(np.arange(2, min(k, len(truth)) + 2))).sum())
                per_user[f'ndcg@{k}'].append(dcg / ideal)
                if return_per_user:
                    user_values[f'recall@{k}'].append(recall)
                    user_values[f'ndcg@{k}'].append(dcg / ideal)
            if group_metrics is not None:
                ungrouped += len(truth - catalog)
                for name, members in item_groups.items():
                    group_truth = truth & members
                    group_unique[name].update(group_truth)
                    group_metrics[name]['relevant_interactions'] += len(group_truth)
                    for k in k_values:
                        group_metrics[name][f'hits@{k}'] += sum(item in group_truth for item in predicted[:k])
    result = {key: float(np.mean(values)) if values else None for key, values in per_user.items()}
    warm = holdout.user_id.isin(users)
    cold_items = ~holdout.item_id.isin(items)
    result.update(evaluated_users=n_eval, cold_users_excluded=cold_users_total,
                  heldout_interactions=int(len(holdout)),
                  evaluated_heldout_interactions=int(warm.sum()),
                  cold_items_counted_as_misses=int((warm & cold_items).sum()),
                  cold_item_interactions_total=int(cold_items.sum()),
                  coverage_at_max_k=len(recommended) / len(items))
    if return_per_user:
        result.update(per_user=user_values, cohort=cohort)
    if tail_items is not None:
        result.update({'tail_share@20': tail_slots/recommendation_slots if recommendation_slots else None,
                       'tail_recommendations@20': int(tail_slots), 'recommendations@20': recommendation_slots})
    if return_targets:
        identity = {key:target_values[key] for key in ('evaluation_index','target_item_index','group')}
        result.update(per_target=target_values, target_identity={
            'count':len(target_values['evaluation_index']),
            'sha256':hashlib.sha256(json.dumps(identity,separators=(',',':')).encode()).hexdigest(),
            'order':'evaluation_index_then_target_item_index',
            'item_index_definition':'training_catalog_order_then_cold_items_in_first_validation_occurrence'})
        if not return_per_user:
            result['cohort'] = cohort
    if group_metrics is not None:
        for name, group in group_metrics.items():
            denominator = group['relevant_interactions']
            group['relevant_unique_items'] = len(group_unique[name])
            for k in k_values:
                group[f'recall@{k}'] = group[f'hits@{k}'] / denominator if denominator else None
            group['coverage_at_max_k'] = len(recommended & item_groups[name]) / group['catalog_items'] if group['catalog_items'] else None
        result['item_group_metrics'] = {'groups': group_metrics,
            'ranking_universe': 'full_training_catalog',
            'recall_aggregation': 'micro_relevant_interactions_of_evaluated_warm_users',
            'coverage_denominator': 'training_catalog_items_in_group',
            'ungrouped_relevant_interactions': ungrouped}
    return result
