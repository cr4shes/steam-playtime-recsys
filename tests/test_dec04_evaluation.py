import numpy as np
import pandas as pd
import pytest
from scipy import sparse

from gamerel.evaluation import evaluate
from gamerel.grouping import popularity_tail


def test_tail_uses_ownership_counts_including_missing_and_catalog_order_ties():
    train = pd.DataFrame({'item_id': ['a', 'b', 'b', 'c', 'd', 'd', 'd'],
                          'playtime_minutes': [np.nan]*7})
    tail, definition = popularity_tail(train, pd.Index(['c', 'a', 'b', 'd']))
    assert tail == {'c', 'a'}
    assert definition['tail_catalog_items'] == 2
    assert definition['fitted_on'] == 'binary_training_ownership_counts'


def example(batch_size=1):
    users = pd.Index(['b', 'a']);items = pd.Index([f'i{i}' for i in range(25)])
    train = sparse.csr_matrix(([1,1], ([0,1],[0,0])), shape=(2,25))
    holdout = pd.DataFrame({'user_id': ['a','a','b','a'], 'item_id': ['i24','cold','i2','i1']})
    groups = {'low': set(items[:10]), 'high': set(items[10:]), 'empty': set()}
    class Fixed:
        def predict(self, history): return np.broadcast_to(np.arange(25,0,-1), (history.shape[0],25))
    return evaluate(Fixed(), train, holdout, users, items, seen_matrix=train,
                    k_values=(20,), batch_size=batch_size, return_per_user=True,
                    item_groups=groups, return_targets=True, tail_items={'i1','i2'})


def test_private_target_rows_align_and_cold_targets_remain_explicit_misses():
    result = example()
    values = result['per_target']
    assert values == {'evaluation_index':[0,1,1,1], 'target_item_index':[2,1,24,25],
                      'group':['low','low','high','cold_unmapped'], 'hit@20':[1,1,0,0]}
    assert result['target_identity']['count'] == 4
    assert result['item_group_metrics']['groups']['low']['relevant_interactions'] == 2
    assert result['item_group_metrics']['groups']['low']['relevant_unique_items'] == 2
    assert result['item_group_metrics']['groups']['high']['recall@20'] == 0
    assert result['item_group_metrics']['groups']['empty']['recall@20'] is None
    assert example(2)['per_target'] == values
    assert example(2)['target_identity'] == result['target_identity']


def test_tail_share_counts_recommendation_slots_separately_from_coverage():
    result = example()
    assert result['tail_share@20'] == .1
    assert result['tail_recommendations@20'] == 4
    assert result['recommendations@20'] == 40
    assert result['coverage_at_max_k'] == .8


def test_target_output_requires_groups_and_k20():
    users = pd.Index(['u']);items = pd.Index(['a'])
    matrix = sparse.csr_matrix([[0]])
    holdout = pd.DataFrame({'user_id':['u'],'item_id':['a']})
    with pytest.raises(ValueError, match='20|group'):
        evaluate(None,matrix,holdout,users,items,seen_matrix=matrix,k_values=(1,),return_targets=True)
