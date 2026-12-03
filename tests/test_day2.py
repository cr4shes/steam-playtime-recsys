import json

import numpy as np
import pandas as pd
import pytest
from scipy import sparse

from gamerel.data import ITEM, TIME, USER, matrix_from_train
from gamerel.evaluation import evaluate
from gamerel.models import MostPopular
from gamerel.weighting import weights


def frame(rows):
    return pd.DataFrame(rows, columns=[USER, ITEM, TIME])


def test_w1_eps_is_explicit_floor_with_training_median_missing_policy():
    train = frame([('u', 'a', 0), ('v', 'a', 60), ('w', 'b', 180), ('x', 'b', np.nan)])
    raw = weights(train, 'W1')
    positive = weights(train, 'W1_EPS', floor=0.05)
    np.testing.assert_allclose(raw, np.log1p(np.array([0, 60, 180, 60]) / 60), rtol=1e-6)
    np.testing.assert_allclose(positive, np.maximum(raw, 0.05), rtol=1e-6)
    assert positive[0] == pytest.approx(0.05)
    assert positive[-1] == positive[1]
    users = pd.Index(train.user_id.unique()); items = pd.Index(train.item_id.unique())
    matrices = [matrix_from_train(train, users, items, weights(train, variant))
                for variant in ('W0', 'W1_EPS', 'W2', 'W3')]
    for matrix in matrices:
        assert matrix.nnz == len(train)
        np.testing.assert_array_equal(matrix.indices, matrices[0].indices)
        np.testing.assert_array_equal(matrix.indptr, matrices[0].indptr)


@pytest.mark.parametrize('floor', [0, -1, np.nan, np.inf, 1e-50, 1e50])
def test_w1_eps_rejects_nonpositive_or_nonfinite_floor(floor):
    with pytest.raises(ValueError):
        weights(frame([('u', 'a', 0)]), 'W1_EPS', floor=floor)


def test_w1_eps_all_missing_and_zero_median():
    train = frame([('u', 'a', np.nan), ('v', 'b', np.nan)])
    np.testing.assert_array_equal(weights(train, 'W1_EPS'), np.ones(2))
    train.loc[0, TIME] = 0
    np.testing.assert_allclose(weights(train, 'W1_EPS', floor=0.02), [0.02, 0.02])


def test_aligned_per_user_metrics_are_order_and_batch_invariant():
    users = pd.Index(['first', 'second']); items = pd.Index(['a', 'b', 'c'])
    history = sparse.csr_matrix([[1, 0, 0], [0, 1, 0]], dtype=np.float32)
    truth = frame([('second', 'c', 1), ('first', 'b', 1), ('cold', 'a', 1)])
    model = MostPopular().fit(history)
    a = evaluate(model, history, truth, users, items, seen_matrix=history,
                 k_values=(20,), batch_size=1, return_per_user=True)
    b = evaluate(model, history, truth.iloc[::-1], users, items, seen_matrix=history,
                 k_values=(20,), batch_size=2, return_per_user=True)
    assert a['per_user'] == b['per_user']
    assert a['cohort'] == b['cohort']
    assert a['per_user']['evaluation_index'] == [0, 1]
    assert np.mean(a['per_user']['recall@20']) == a['recall@20']
    assert np.mean(a['per_user']['ndcg@20']) == a['ndcg@20']
    serialized = json.dumps(a['per_user'])
    assert all(name not in serialized for name in users)
