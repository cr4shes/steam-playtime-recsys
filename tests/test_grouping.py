import numpy as np
import pandas as pd
import pytest
from scipy import sparse

from gamerel.grouping import observed_playtime_groups
from gamerel.evaluation import evaluate


def test_training_observation_counts_include_zero_exclude_missing_and_use_exact_bands():
    rows = [(f'u{u}', item, 0.0) for item, n in [('a', 29), ('b', 30), ('c', 99), ('d', 100)] for u in range(n)]
    rows.append(('u', 'missing', np.nan))
    train = pd.DataFrame(rows, columns=['user_id', 'item_id', 'playtime_minutes'])
    groups = observed_playtime_groups(train, pd.Index(['a', 'b', 'c', 'd', 'missing']))
    assert groups == {'n_lt_30': {'a', 'missing'}, 'n_30_99': {'b', 'c'}, 'n_ge_100': {'d'}}


def test_group_recall_denominators_and_full_catalog_ranking():
    users = pd.Index(['u']); items = pd.Index(['seen', 'low', 'mid', 'high'])
    train = sparse.csr_matrix([[1, 0, 0, 0]], dtype=np.float32)
    truth = pd.DataFrame({'user_id': ['u', 'u', 'u'], 'item_id': ['low', 'high', 'cold']})
    groups = {'low': {'seen', 'low'}, 'mid': {'mid'}, 'high': {'high'}, 'empty': set()}

    class Fixed:
        def predict(self, history):
            return np.array([[999, 0, 2, 1]], dtype=float)

    result = evaluate(Fixed(), train, truth, users, items, seen_matrix=train,
                      item_groups=groups, k_values=(1,))
    assert result['recall@1'] == 0
    grouped = result['item_group_metrics']
    assert grouped['groups']['low']['relevant_interactions'] == 1
    assert grouped['groups']['high']['relevant_interactions'] == 1
    assert grouped['groups']['low']['recall@1'] == 0
    assert grouped['groups']['high']['recall@1'] == 0
    assert grouped['groups']['mid']['recall@1'] is None
    assert grouped['groups']['mid']['coverage_at_max_k'] == 1
    assert grouped['groups']['empty']['coverage_at_max_k'] is None
    assert grouped['ungrouped_relevant_interactions'] == 1


def test_group_hits_are_micro_relevant_item_recall_not_user_ndcg():
    users = pd.Index(['u', 'v']); items = pd.Index(['a', 'b', 'c'])
    train = sparse.csr_matrix((2, 3), dtype=np.float32)
    truth = pd.DataFrame({'user_id': ['u', 'u', 'v'], 'item_id': ['a', 'b', 'b']})

    class Fixed:
        def predict(self, history):
            return np.broadcast_to([3, 2, 1], (history.shape[0], 3))

    result = evaluate(Fixed(), train, truth, users, items, seen_matrix=train,
                      item_groups={'all': set(items)}, k_values=(1,))
    group = result['item_group_metrics']['groups']['all']
    assert group['hits@1'] == 1
    assert group['relevant_interactions'] == 3
    assert group['recall@1'] == pytest.approx(1/3)
    assert result['recall@1'] == 0.25


def test_groups_must_be_disjoint_and_partition_training_catalog():
    users = pd.Index(['u']); items = pd.Index(['a', 'b'])
    train = sparse.csr_matrix([[1, 0]], dtype=np.float32)
    truth = pd.DataFrame({'user_id': ['u'], 'item_id': ['b']})
    with pytest.raises(ValueError, match='partition'):
        evaluate(None, train, truth, users, items, seen_matrix=train,
                 item_groups={'x': {'a'}, 'y': {'a', 'b'}})
