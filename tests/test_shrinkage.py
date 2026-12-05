"""Synthetic checks for proposal W3 and its exact lambda-zero W2 boundary."""

import numpy as np
import pandas as pd
import pytest

from gamerel.data import ITEM, TIME, USER, matrix_from_train
from gamerel.evaluation import evaluate
from gamerel.turbocf import TurboCF
from gamerel.weighting import weights


@pytest.fixture(params=['mixed', 'all_zero', 'all_missing'])
def training(request):
    # Interleaved games, tied zeros, a singleton, cross-game ties, missing
    # rows in an observed game, and an item with only missing durations.
    train = pd.DataFrame([
        ('u0', 'tied', 0),
        ('u1', 'tied', 0),
        ('u2', 'tied', 60),
        ('u3', 'tied', np.nan),
        ('u0', 'singleton', 120),
        ('u1', 'high', 120),
        ('u2', 'high', 600),
        ('u3', 'missing_only', np.nan),
        ('u4', 'missing_only', np.nan),
        ('u4', 'high', 120),
        ('u2', 'zero_only', 0),
        ('u3', 'zero_only', 0),
    ], columns=[USER, ITEM, TIME])
    train.index = [81, -2, 405, 19, 7, 102, 4, 63, 6, 150, 3, 29]
    if request.param == 'all_zero':
        train.loc[train[TIME].notna(), TIME] = 0
    elif request.param == 'all_missing':
        train[TIME] = np.nan
    return train


def scalar_proposal_weights(train, lam, eps):
    """Count pairwise comparisons, independently of vector ranks/searchsorted."""
    rows = list(train[[ITEM, TIME]].itertuples(index=False, name=None))
    observed = [duration for _, duration in rows if not pd.isna(duration)]

    def percentile(value, sample):
        less = sum(other < value for other in sample)
        tied = sum(other == value for other in sample)
        return (less + tied / 2) / len(sample)

    expected = []
    for item, duration in rows:
        q = 0.5
        if not pd.isna(duration):
            local = [value for game, value in rows
                     if game == item and not pd.isna(value)]
            q = (len(local) * percentile(duration, local)
                 + lam * percentile(duration, observed)) / (len(local) + lam)
        expected.append(eps + (1 - eps) * q)
    return np.array(expected, dtype=np.float32)


@pytest.mark.parametrize('epsilon', [None, 0.2], ids=['default_epsilon', 'epsilon_0.2'])
def test_lambda_zero_reproduces_w2_exactly(training, epsilon):
    kwargs = {} if epsilon is None else {'eps': epsilon}
    w2 = weights(training, 'W2', **kwargs)
    w3 = weights(training, 'W3', lam=0, **kwargs)

    assert w2.dtype == w3.dtype == np.float32
    np.testing.assert_array_equal(w3, w2)
    np.testing.assert_array_equal(
        w2, scalar_proposal_weights(training, 0, 0.05 if epsilon is None else epsilon))


@pytest.mark.parametrize('lam', [0, 3.75, 15, 60])
@pytest.mark.parametrize('epsilon', [None, 0.2], ids=['default_epsilon', 'epsilon_0.2'])
def test_w3_matches_proposal_formula_and_neutral_missing_policy(training, lam, epsilon):
    kwargs = {} if epsilon is None else {'eps': epsilon}
    eps = 0.05 if epsilon is None else epsilon
    actual = weights(training, 'W3', lam=lam, **kwargs)

    np.testing.assert_array_equal(actual, scalar_proposal_weights(training, lam, eps))
    missing = training[TIME].isna().to_numpy()
    np.testing.assert_array_equal(
        actual[missing], np.full(missing.sum(), eps + (1 - eps) * 0.5, dtype=np.float32))
    assert np.isfinite(actual).all()
    assert (actual > 0).all()


def test_w3_defaults_preserve_original_lambda_and_epsilon(training):
    np.testing.assert_array_equal(
        weights(training, 'W3'), scalar_proposal_weights(training, lam=15, eps=0.05))


@pytest.mark.parametrize('epsilon', [None, 0.2], ids=['default_epsilon', 'epsilon_0.2'])
def test_lambda_zero_preserves_sparse_matrix_graph_scores_and_metrics(training, epsilon):
    kwargs = {} if epsilon is None else {'eps': epsilon}
    users = pd.Index(pd.unique(training[USER]))
    items = pd.Index(pd.unique(training[ITEM]))
    binary = matrix_from_train(training, users, items)
    w2 = matrix_from_train(training, users, items, weights(training, 'W2', **kwargs))
    w3 = matrix_from_train(training, users, items, weights(training, 'W3', lam=0, **kwargs))

    assert w2.shape == w3.shape == binary.shape
    assert w2.dtype == w3.dtype == np.float32
    assert w2.nnz == w3.nnz == binary.nnz == len(training)
    for name in ('indptr', 'indices', 'data'):
        np.testing.assert_array_equal(getattr(w3, name), getattr(w2, name))
    # Missing and zero-minute ownership remains present in the weighted graph
    # and in the independent binary exclusion mask.
    np.testing.assert_array_equal(w2.indices, binary.indices)
    np.testing.assert_array_equal(w2.indptr, binary.indptr)

    a = TurboCF(alpha=0.5, power=1, filter_order=2).fit(w2)
    b = TurboCF(alpha=0.5, power=1, filter_order=2).fit(w3)
    np.testing.assert_array_equal(b.graph, a.graph)
    np.testing.assert_array_equal(b.filter_matrix, a.filter_matrix)
    expected_scores = a.predict(w2)
    np.testing.assert_array_equal(b.predict(w3), expected_scores)
    for batch_size in (1, 3):
        batched = np.vstack([b.predict(w3[start:start + batch_size])
                             for start in range(0, len(users), batch_size)])
        np.testing.assert_array_equal(batched, expected_scores)

    holdout = pd.DataFrame([
        ('u0', 'high', np.nan), ('u1', 'missing_only', np.nan),
        ('u2', 'singleton', np.nan), ('u3', 'singleton', np.nan),
        ('u4', 'tied', np.nan),
    ], columns=[USER, ITEM, TIME])
    expected_metrics = evaluate(a, w2, holdout, users, items, seen_matrix=binary,
                                k_values=(1, 3, 20), batch_size=1, return_per_user=True)
    actual_metrics = evaluate(b, w3, holdout, users, items, seen_matrix=binary,
                              k_values=(1, 3, 20), batch_size=3, return_per_user=True)
    assert actual_metrics == expected_metrics
