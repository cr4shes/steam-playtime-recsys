"""CPU Turbo-CF equations, independently checked on small reference matrices.

Reference: Park, Shin and Shin, SIGIR 2024; authors' main.py / utils.py.
https://github.com/jindeok/Turbo-CF
Only training interactions construct the graph. Evaluation owns binary masking.
"""
from __future__ import annotations

import numpy as np
from scipy import sparse


class TurboCF:
    def __init__(self, alpha: float = 0.5, power: float = 1.0, filter_order: int = 1):
        if not np.isfinite([alpha, power]).all() or not 0 <= alpha <= 1 or power <= 0:
            raise ValueError('Require finite alpha in [0,1] and power>0')
        if filter_order not in (1, 2, 3):
            raise ValueError('filter_order must be 1, 2 or 3')
        self.alpha, self.power, self.filter_order = alpha, power, filter_order

    def fit(self, train: sparse.csr_matrix):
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
        p = self.graph
        if self.filter_order == 1:
            self.filter_matrix = p
        else:
            p2 = p @ p
            if self.filter_order == 2:
                self.filter_matrix = 2 * p - p2
            else:
                self.filter_matrix = p + 0.01 * (-(p2 @ p) + 10 * p2 - 29 * p)
        if not np.isfinite(self.filter_matrix).all():
            raise ValueError('Nonfinite Turbo-CF filter; inspect graph parameters')
        return self

    def predict(self, history: sparse.csr_matrix) -> np.ndarray:
        # Called on evaluation batches; never allocate full users x catalog scores.
        return np.asarray(history.astype(np.float64) @ self.filter_matrix)
