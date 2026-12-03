import math

import numpy as np
import pytest
from scipy import sparse

from gamerel.turbocf import TurboCF


def multiply(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(len(b)))
             for j in range(len(b[0]))] for i in range(len(a))]


def independent_reference(r, alpha, power, filter_order):
    # Deliberately scalar lists/loops: independent of production sparse/vector code.
    rows = [sum(row) for row in r]
    cols = [sum(row[j] for row in r) for j in range(len(r[0]))]
    normalized = [[r[u][i] / rows[u]**alpha / cols[i]**(1-alpha)
                   if rows[u] and cols[i] else 0 for i in range(len(cols))]
                  for u in range(len(rows))]
    p = [[sum(normalized[u][i] * normalized[u][j] for u in range(len(rows)))**power
          for j in range(len(cols))] for i in range(len(cols))]
    p2 = multiply(p, p); p3 = multiply(p2, p)
    filt = [[p[i][j] if filter_order == 1 else
             2*p[i][j]-p2[i][j] if filter_order == 2 else
             p[i][j]+0.01*(-p3[i][j]+10*p2[i][j]-29*p[i][j])
             for j in range(len(cols))] for i in range(len(cols))]
    return p, multiply(r, filt)


@pytest.mark.parametrize('alpha,power', [(0.5, 1), (0.6, 0.7)])
@pytest.mark.parametrize('filter_order', [1, 2, 3])
def test_graph_and_all_filters_match_independent_reference(alpha, power, filter_order):
    r = [[1, 0, 2], [0, 3, 1], [2, 1, 0]]
    graph, scores = independent_reference(r, alpha, power, filter_order)
    matrix = sparse.csr_matrix(r, dtype=float)
    model = TurboCF(alpha=alpha, power=power, filter_order=filter_order).fit(matrix)
    np.testing.assert_allclose(model.graph, graph, rtol=1e-12, atol=1e-12)
    np.testing.assert_allclose(model.predict(matrix), scores, rtol=1e-12, atol=1e-12)
    batched = np.vstack([model.predict(matrix[i:i+1]) for i in range(len(r))])
    np.testing.assert_allclose(batched, scores, rtol=1e-12, atol=1e-12)


def test_hand_calculated_binary_graph():
    matrix = sparse.csr_matrix([[1, 1, 0], [0, 1, 1]], dtype=float)
    model = TurboCF().fit(matrix)
    v = 1 / (2 * math.sqrt(2))
    np.testing.assert_allclose(model.graph, [[0.5, v, 0], [v, 0.5, v], [0, v, 0.5]])


def test_no_full_user_catalog_dense_allocation_and_zero_degrees(monkeypatch):
    matrix = sparse.csr_matrix([[0, 0, 0], [0, 2, 0]], dtype=float)
    original = sparse.csr_matrix.toarray

    def guard(self, *args, **kwargs):
        assert self.shape != matrix.shape, 'Full training user-item matrix became dense'
        return original(self, *args, **kwargs)

    monkeypatch.setattr(sparse.csr_matrix, 'toarray', guard)
    model = TurboCF().fit(matrix)
    assert np.isfinite(model.predict(matrix[:1])).all()
    np.testing.assert_array_equal(model.graph[[0, 2]], np.zeros((2, 3)))


@pytest.mark.parametrize('kwargs', [{'alpha': -1}, {'alpha': np.nan}, {'power': 0}, {'filter_order': 4}])
def test_invalid_turbo_parameters(kwargs):
    with pytest.raises(ValueError):
        TurboCF(**kwargs)


def test_constant_positive_scaling_preserves_turbocf_rankings():
    matrix = sparse.csr_matrix([[1, 0, 2], [0, 3, 1], [2, 1, 0]], dtype=float)
    a = TurboCF(alpha=0.6, power=0.7, filter_order=3).fit(matrix)
    b = TurboCF(alpha=0.6, power=0.7, filter_order=3).fit(7 * matrix)
    np.testing.assert_allclose(a.graph, b.graph, rtol=1e-12, atol=1e-12)
    np.testing.assert_allclose(7 * a.predict(matrix), b.predict(7 * matrix), rtol=1e-12, atol=1e-12)
    np.testing.assert_array_equal(np.argsort(-a.predict(matrix), axis=1), np.argsort(-b.predict(7 * matrix), axis=1))


def test_linear_filter_does_not_report_unused_square_as_reused():
    matrix = sparse.csr_matrix([[1, 0, 2], [0, 3, 1], [2, 1, 0]], dtype=float)
    a = TurboCF(filter_order=2).fit(matrix)
    b = TurboCF(filter_order=1).fit_from_graph(a.graph, a.polynomial_cache_)
    assert not b.polynomial_square_reused_
