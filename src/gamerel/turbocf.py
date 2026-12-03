"""CPU Turbo-CF equations, independently checked on small reference matrices.

Reference: Park, Shin and Shin, SIGIR 2024; authors' main.py / utils.py.
https://github.com/jindeok/Turbo-CF
Only training interactions construct the graph. Evaluation owns binary masking.
"""
from __future__ import annotations

import numpy as np
from scipy import sparse
from time import perf_counter


class TurboCF:
    def __init__(self, alpha: float = 0.5, power: float = 1.0, filter_order: int = 1):
        if not np.isfinite([alpha, power]).all() or not 0 <= alpha <= 1 or power <= 0:
            raise ValueError('Require finite alpha in [0,1] and power>0')
        if filter_order not in (1, 2, 3):
            raise ValueError('filter_order must be 1, 2 or 3')
        self.alpha, self.power, self.filter_order = alpha, power, filter_order

    def fit(self, train: sparse.csr_matrix):
        graph = self.build_graph(train)
        graph_seconds = self.fit_timings_['graph_construction']
        self.fit_from_graph(graph)
        self.fit_timings_['graph_construction'] = graph_seconds
        return self

    def build_graph(self, train: sparse.csr_matrix):
        """Construct a training-only graph; callers may reuse it across filters."""
        started = perf_counter()
        r = train.tocsr().astype(np.float64)
        if not np.isfinite(r.data).all() or (r.data < 0).any():
            raise ValueError('Training graph weights must be finite and nonnegative')
        user_degree = np.asarray(r.sum(axis=1)).ravel()
        item_degree = np.asarray(r.sum(axis=0)).ravel()
        user_scale = np.zeros_like(user_degree)
        item_scale = np.zeros_like(item_degree)
        np.power(user_degree, -self.alpha, out=user_scale, where=user_degree > 0)
        np.power(item_degree, self.alpha - 1, out=item_scale, where=item_degree > 0)
        normalized = r.multiply(user_scale[:, None]).multiply(item_scale[None, :]).tocsr()
        self.graph = np.power((normalized.T @ normalized).toarray(), self.power)
        self.graph.setflags(write=False)
        self.fit_timings_ = {'graph_construction': perf_counter() - started, 'filtering': 0.0}
        return self.graph

    def fit_from_graph(self, graph, polynomial_cache=None):
        """Apply the reference filter to an immutable graph and bounded power cache."""
        started = perf_counter()
        if graph.ndim != 2 or graph.shape[0] != graph.shape[1] or not np.isfinite(graph).all():
            raise ValueError('A finite square training graph is required')
        self.graph = graph
        cache = {} if polynomial_cache is None else polynomial_cache
        if cache and cache.get('graph_identity') != id(graph):
            raise ValueError('Polynomial cache belongs to another training graph')
        cache['graph_identity'] = id(graph)
        self.polynomial_square_reused_ = self.filter_order != 1 and 'p2' in cache
        p = graph
        if self.filter_order == 1:
            self.filter_matrix = p
        else:
            if 'p2' not in cache:
                cache['p2'] = p @ p
            p2 = cache['p2']
            if self.filter_order == 2:
                self.filter_matrix = 2 * p - p2
            else:
                if 'p3' not in cache:
                    cache['p3'] = p2 @ p
                self.filter_matrix = p + 0.01 * (-cache['p3'] + 10 * p2 - 29 * p)
        if not np.isfinite(self.filter_matrix).all():
            raise ValueError('Nonfinite Turbo-CF filter; inspect graph parameters')
        self.polynomial_cache_ = cache
        self.fit_timings_ = {'graph_construction': 0.0, 'filtering': perf_counter() - started}
        self.scoring_seconds_ = 0.0
        self.prediction_batches_ = 0
        return self

    def predict(self, history: sparse.csr_matrix) -> np.ndarray:
        # Called on evaluation batches; never allocate full users x catalog scores.
        started = perf_counter()
        scores = np.asarray(history.astype(np.float64) @ self.filter_matrix)
        self.scoring_seconds_ += perf_counter() - started
        self.prediction_batches_ += 1
        return scores
