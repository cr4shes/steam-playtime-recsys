"""Small direct iALS solver: HKV (ICDM 2008), equations (3)--(5).

Preference is independent binary ownership, NOT the sign of a duration weight.
Only owned confidence values are stored; every unobserved pair has p=0, c=1.
This correctness-first vertical slice has not been profiled on full CPGRec data.
"""
from __future__ import annotations

from time import perf_counter

import numpy as np
from scipy import sparse


def _finite_number(value, *, positive=False):
    return (not isinstance(value, (bool, np.bool_))
            and isinstance(value, (int, float, np.integer, np.floating))
            and np.isfinite(value) and (value > 0 if positive else value >= 0))


def _csr(value):
    if (not sparse.issparse(value) or not getattr(value, 'has_canonical_format', False)
            or value.dtype.kind == 'c'):
        raise ValueError('Require canonical sparse input without duplicate coordinates')
    result = value.astype(np.float64).tocsr(copy=True)
    if not np.isfinite(result.data).all() or (result.data < 0).any():
        raise ValueError('Sparse input must be finite and nonnegative')
    result.eliminate_zeros()
    return result


def build_confidence(train, ownership, *, beta, calibration='none'):
    """Return stored OWNED c=1+beta*scale*w and its public aggregate contract.

    Missing sparse entries mean unobserved c=1, p=0, not zero confidence.
    mean_observed divides by the training-owned-edge mean, INCLUDING zero weights;
    it is a separate scale sensitivity, never a redefinition of a W scheme.
    """
    if not _finite_number(beta) or calibration not in ('none', 'mean_observed'):
        raise ValueError('Require finite nonnegative beta and an explicit calibration policy')
    w, b = _csr(train), _csr(ownership)
    if w.shape != b.shape or not all(b.shape) or not np.all(b.data == 1):
        raise ValueError('Require matching nonempty shapes and binary ownership')
    if (w - w.multiply(b)).nnz:
        raise ValueError('Weighted support must be a subset of binary ownership')
    with np.errstate(over='ignore', invalid='ignore'):
        mean = float(w.sum() / b.nnz) if b.nnz else 0.0
    if not np.isfinite(mean):
        raise ValueError('Owned-weight mean overflowed; no calibration was applied')
    if calibration == 'mean_observed' and mean <= 0:
        raise ValueError('Mean-observed calibration is undefined for zero owned-weight mean')
    scale = 1.0 if calibration == 'none' else 1.0 / mean
    with np.errstate(over='ignore', invalid='ignore'):
        confidence = (b + (float(beta)*scale)*w).tocsr()
    if not np.isfinite(confidence.data).all() or (confidence.data < 1).any():
        raise ValueError('Observed confidence overflowed or fell below the unobserved baseline')
    summary = {'preference': 'independent_binary_training_ownership',
               'observed_confidence': '1 + beta * calibration_factor * original_weight',
               'unobserved_preference': 0, 'unobserved_confidence': 1,
               'owned_interactions': int(b.nnz), 'positive_weight_interactions': int(w.nnz),
               'zero_weight_owned_interactions': int(b.nnz-w.nnz),
               'raw_owned_weight_mean': mean, 'calibration': calibration,
               'calibration_fitted_on': 'training_owned_edges_including_zero_weights',
               'calibration_factor': scale, 'beta': float(beta),
               'effective_beta': float(beta)*scale,
               'observed_confidence_min': float(confidence.data.min()) if b.nnz else None,
               'observed_confidence_max': float(confidence.data.max()) if b.nnz else None}
    raw_min = 0. if w.nnz < b.nnz or not w.nnz else float(w.data.min())
    raw_max = float(w.data.max()) if w.nnz else 0.
    summary['raw_observed_confidence'] = {
        'min': 1+float(beta)*raw_min, 'max': 1+float(beta)*raw_max,
        'mean': 1+float(beta)*mean, 'mean_excess': float(beta)*mean}
    summary['effective_observed_confidence'] = {
        'min': summary['observed_confidence_min'], 'max': summary['observed_confidence_max'],
        'mean': 1+float(beta)*scale*mean, 'mean_excess': float(beta)*scale*mean}
    if not all(value is None or np.isfinite(value) for values in
               (summary['raw_observed_confidence'], summary['effective_observed_confidence']) for value in values.values()):
        raise ValueError('Confidence summary overflowed; refuse nonfinite result metadata')
    return confidence, summary


def _solve_rows(confidence, fixed, regularization):
    """All-pair baseline Gram plus sparse observed corrections; no inverse."""
    gram = fixed.T @ fixed + regularization*np.eye(fixed.shape[1])
    updated = np.zeros((confidence.shape[0], fixed.shape[1]), dtype=np.float64)
    for row in range(confidence.shape[0]):
        start, stop = confidence.indptr[row:row+2]
        if start == stop:
            continue
        neighbors = fixed[confidence.indices[start:stop]]
        c = confidence.data[start:stop]
        normal = gram + (neighbors*(c-1)[:, None]).T @ neighbors
        rhs = neighbors.T @ c  # p=1 even when w=0 and c=1
        updated[row] = np.linalg.solve(normal, rhs)
    if not np.isfinite(updated).all():
        raise FloatingPointError('Nonfinite ALS factors; no regularization adjustment was applied')
    return updated


def _objective(confidence, users, items, regularization):
    # Sum of squared scores over ALL pairs via rank-sized Grams, then replace
    # observed baseline squared errors by c*(1-score)^2. No dense U x I array.
    total = float(np.sum((users.T @ users)*(items.T @ items)))
    for row in range(confidence.shape[0]):
        start, stop = confidence.indptr[row:row+2]
        scores = items[confidence.indices[start:stop]] @ users[row]
        total += float(np.sum(confidence.data[start:stop]*(1-scores)**2 - scores**2))
    total += regularization*float(np.sum(users*users) + np.sum(items*items))
    if not np.isfinite(total) or total < 0:
        raise FloatingPointError('Invalid all-pair iALS objective; inspect numerical settings')
    return total


class ImplicitALS:
    """Deterministic float64 exact ALS with plain, non-degree-scaled L2.

    Defaults are development settings, not validated/locked CPGRec parameters.
    A complete iteration updates all users then all items. tolerance=None always
    uses the declared iteration budget; other tolerances act on the training
    objective only, never on validation scores.
    """
    def __init__(self, factors=16, regularization=.1, iterations=10, beta=40.,
                 seed=0, tolerance=None, confidence_calibration='none'):
        for value in (factors, iterations):
            if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)) or value < 1:
                raise ValueError('factors and iterations must be positive integers')
        if not _finite_number(regularization, positive=True) or not _finite_number(beta):
            raise ValueError('Require finite regularization>0 and beta>=0')
        if (isinstance(seed, (bool, np.bool_)) or not isinstance(seed, (int, np.integer))
                or not 0 <= seed <= 2**32-1):
            raise ValueError('seed must be an integer in [0, 2**32-1]')
        if tolerance is not None and not _finite_number(tolerance):
            raise ValueError('tolerance must be None or finite and nonnegative')
        if confidence_calibration not in ('none', 'mean_observed'):
            raise ValueError('Unknown confidence_calibration')
        self.factors, self.regularization, self.iterations = int(factors), float(regularization), int(iterations)
        self.beta, self.seed = float(beta), int(seed)
        self.tolerance, self.confidence_calibration = tolerance, confidence_calibration

    def fit(self, train, *, ownership):
        started = perf_counter()
        confidence, summary = build_confidence(train, ownership, beta=self.beta,
                                               calibration=self.confidence_calibration)
        transpose = confidence.T.tocsr()
        rng = np.random.Generator(np.random.PCG64(self.seed))
        users = rng.normal(0, .01, (confidence.shape[0], self.factors))
        items = rng.normal(0, .01, (confidence.shape[1], self.factors))
        preparation = perf_counter()-started
        timed = perf_counter()
        history = [_objective(confidence, users, items, self.regularization)]
        objective_seconds = perf_counter()-timed
        user_seconds = item_seconds = 0.0
        converged = False
        for _ in range(self.iterations):
            timed = perf_counter()
            users = _solve_rows(confidence, items, self.regularization)
            user_seconds += perf_counter()-timed
            timed = perf_counter()
            items = _solve_rows(transpose, users, self.regularization)
            item_seconds += perf_counter()-timed
            timed = perf_counter()
            current = _objective(confidence, users, items, self.regularization)
            objective_seconds += perf_counter()-timed
            previous = history[-1]
            if current > previous + 1e-8*max(1., abs(previous)):
                raise FloatingPointError('ALS objective increased beyond numerical tolerance')
            history.append(current)
            relative_improvement = (previous-current)/max(1., abs(previous))
            if self.tolerance is not None and relative_improvement <= self.tolerance:
                converged = True
                break
        self.user_factors_, self.item_factors_ = users, items
        self.confidence_, self.confidence_summary_ = confidence, summary
        self.objective_history_, self.n_iter_, self.converged_ = history, len(history)-1, converged
        self.fit_timings_ = {'confidence_and_initialization': preparation,
                             'user_updates': user_seconds, 'item_updates': item_seconds,
                             'objective_diagnostics': objective_seconds}
        self.scoring_seconds_, self.prediction_batches_ = 0., 0
        return self

    def predict_users(self, row_ids):
        """Score known training rows; caller applies the independent binary mask."""
        if not hasattr(self, 'user_factors_'):
            raise RuntimeError('Fit iALS before scoring')
        rows = np.asarray(row_ids)
        if rows.ndim != 1 or rows.dtype.kind not in 'iu' or (rows < 0).any() or (rows >= len(self.user_factors_)).any():
            raise ValueError('Require valid integer training-row indices')
        started = perf_counter()
        scores = self.user_factors_[rows] @ self.item_factors_.T
        self.scoring_seconds_ += perf_counter()-started
        self.prediction_batches_ += 1
        return scores
