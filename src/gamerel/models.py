"""MostPopular and weighted, row-pruned item cosine baselines."""
from __future__ import annotations

import numpy as np
from scipy import sparse


class MostPopular:
    def fit(self, binary_train: sparse.csr_matrix):
        self.pop = np.asarray((binary_train != 0).sum(axis=0)).ravel().astype(float)
        return self

    def predict(self, history: sparse.csr_matrix) -> np.ndarray:
        return np.broadcast_to(self.pop, (history.shape[0], len(self.pop))).copy()


class ItemKNN:
    """Similarity = Gram/(column-L2 outer product + shrink).

    Keep outgoing top-k per source-item row, then score history @ similarity.
    Stable pruning matches the starter implementation; no symmetrization follows.
    """
    def __init__(self, n_neighbors: int = 30, shrink: float = 10.0):
        if not isinstance(n_neighbors, int) or n_neighbors < 1 or not np.isfinite(shrink) or shrink < 0:
            raise ValueError('n_neighbors must be a positive integer and shrink finite/nonnegative')
        self.n_neighbors, self.shrink = n_neighbors, shrink

    def fit(self, train: sparse.csr_matrix):
        x = train.tocsr().astype(np.float64)
        gram = (x.T @ x).toarray()
        norms = np.sqrt(np.maximum(np.diag(gram), 0))
        norm = np.outer(norms, norms)
        sim = np.divide(gram, norm + self.shrink, out=np.zeros_like(gram), where=norm > 0)
        np.fill_diagonal(sim, 0.0)
        for row in range(len(sim)):
            if self.n_neighbors < len(sim[row]):
                drop = np.argsort(sim[row], kind='stable')[:-self.n_neighbors]
                sim[row, drop] = 0
        self.sim = sim.astype(np.float32)
        return self

    def predict(self, history: sparse.csr_matrix) -> np.ndarray:
        return np.asarray(history @ self.sim, dtype=np.float32)
