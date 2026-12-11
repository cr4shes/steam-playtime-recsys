"""Synthetic arithmetic references for the partial iALS development pipeline."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import sparse

from gamerel.data import matrix_from_train
from gamerel.evaluation import evaluate
from gamerel.weighting import weights


def toy():
    ownership = sparse.csr_matrix([[1, 1, 0, 0, 0], [0, 1, 1, 0, 0],
                                   [1, 0, 0, 1, 0], [0, 0, 0, 0, 0]], dtype=float)
    weighted = sparse.csr_matrix([[0, 2, 0, 0, 0], [0, .5, 1, 0, 0],
                                 [3, 0, 0, .2, 0], [0, 0, 0, 0, 0]], dtype=float)
    return ownership, weighted


def dense_reference_update(preference, confidence, fixed, regularization):
    # Independent augmented least squares, rather than the sparse normal equations.
    result = []
    for p, c in zip(preference, confidence):
        design = np.vstack((np.sqrt(c)[:, None] * fixed,
                            np.sqrt(regularization) * np.eye(fixed.shape[1])))
        target = np.concatenate((np.sqrt(c) * p, np.zeros(fixed.shape[1])))
        result.append(np.linalg.lstsq(design, target, rcond=None)[0])
    return np.asarray(result)


def test_owned_zero_weight_retains_positive_preference_and_unit_confidence():
    from gamerel.ials import build_confidence
    b, w = toy()
    c, summary = build_confidence(w, b, beta=4)
    assert c.nnz == b.nnz and c[0, 0] == 1
    assert c[0, 1] == 9 and c[0, 2] == 0  # absent storage means baseline 1, p=0
    assert summary['unobserved_confidence'] == 1
    assert summary['zero_weight_owned_interactions'] == 1
    assert summary['calibration_factor'] == 1


@pytest.mark.parametrize('variant', ['W0', 'W1', 'W2', 'W3'])
def test_existing_weight_and_missing_policies_feed_confidence_without_redefining_them(variant):
    from gamerel.ials import build_confidence
    train = pd.DataFrame({'user_id': ['a', 'a', 'b', 'b'], 'item_id': ['x', 'y', 'x', 'z'],
                          'playtime_minutes': [0, np.nan, 120, 60]})
    users = pd.Index(['a', 'b']); items = pd.Index(['x', 'y', 'z'])
    raw = weights(train, variant)
    b = matrix_from_train(train, users, items)
    w = matrix_from_train(train, users, items, raw)
    c, _ = build_confidence(w, b, beta=2)
    np.testing.assert_allclose(c.toarray()[b.toarray() != 0], (b + 2*w).toarray()[b.toarray() != 0])
    assert c.nnz == 4
    if variant == 'W1':
        assert c[0, 0] == 1 and raw[0] == 0
        np.testing.assert_allclose(c[0, 1], 1 + 2*np.log(2), rtol=1e-7)


def test_explicit_train_mean_calibration_is_scale_invariant_and_records_its_factor():
    from gamerel.ials import build_confidence
    b, w = toy()
    c, meta = build_confidence(w, b, beta=4, calibration='mean_observed')
    scaled, scaled_meta = build_confidence(7*w, b, beta=4, calibration='mean_observed')
    np.testing.assert_allclose(c.toarray(), scaled.toarray())
    assert meta['calibration_factor'] == pytest.approx(b.nnz / w.sum())
    assert scaled_meta['calibration_factor'] == pytest.approx(meta['calibration_factor']/7)
    assert np.mean(c.data - 1) == pytest.approx(4)
    with pytest.raises(ValueError, match='zero'):
        build_confidence(w*0, b, beta=4, calibration='mean_observed')
    uncalibrated, _ = build_confidence(w*0, b, beta=4)
    assert uncalibrated.nnz == b.nnz and np.all(uncalibrated.data == 1)


@pytest.mark.parametrize('transpose', [False, True])
def test_sparse_als_update_matches_independent_augmented_least_squares(transpose):
    from gamerel.ials import build_confidence, _solve_rows
    b, w = toy(); c, _ = build_confidence(w, b, beta=3)
    p = b.toarray(); dense_c = np.ones(b.shape) + 3*w.toarray()
    if transpose:
        c, p, dense_c = c.T.tocsr(), p.T, dense_c.T
    fixed = np.arange(p.shape[1]*3, dtype=float).reshape(-1, 3)/20 + .01
    expected = dense_reference_update(p, dense_c, fixed, .2)
    np.testing.assert_allclose(_solve_rows(c, fixed, .2), expected, rtol=1e-10, atol=1e-12)


def test_one_full_iteration_and_objective_match_a_dense_all_pair_reference():
    from gamerel.ials import ImplicitALS
    b, w = toy(); seed = 17; rank = 3; reg = .2; beta = 3
    rng = np.random.Generator(np.random.PCG64(seed))
    initial_users = rng.normal(0, .01, (b.shape[0], rank))
    initial_items = rng.normal(0, .01, (b.shape[1], rank))
    p = b.toarray(); c = np.ones(b.shape) + beta*w.toarray()
    u = dense_reference_update(p, c, initial_items, reg)
    v = dense_reference_update(p.T, c.T, u, reg)
    model = ImplicitALS(factors=rank, iterations=1, regularization=reg, beta=beta, seed=seed).fit(w, ownership=b)
    np.testing.assert_allclose(model.user_factors_, u, rtol=1e-10, atol=1e-12)
    np.testing.assert_allclose(model.item_factors_, v, rtol=1e-10, atol=1e-12)
    objective = lambda x, y: float(np.sum(c*(p-x@y.T)**2) + reg*(np.sum(x*x)+np.sum(y*y)))
    assert model.objective_history_[0] == pytest.approx(objective(initial_users, initial_items), rel=1e-12)
    assert model.objective_history_[-1] == pytest.approx(objective(u, v), rel=1e-12)
    assert np.linalg.norm(model.user_factors_[0]) > 0  # includes its zero-weight owned edge


def test_determinism_monotonic_objective_and_empty_rows_without_dense_user_item_storage(monkeypatch):
    from gamerel.ials import ImplicitALS
    b, w = toy()
    def forbidden(*args, **kwargs):
        raise AssertionError('Dense sparse-matrix conversion is forbidden')
    monkeypatch.setattr(sparse.csr_matrix, 'toarray', forbidden)
    monkeypatch.setattr(sparse.csr_matrix, 'todense', forbidden)
    first = ImplicitALS(factors=3, iterations=5, seed=2).fit(w, ownership=b)
    second = ImplicitALS(factors=3, iterations=5, seed=2).fit(w, ownership=b)
    np.testing.assert_array_equal(first.user_factors_, second.user_factors_)
    np.testing.assert_array_equal(first.item_factors_, second.item_factors_)
    assert np.all(np.diff(first.objective_history_) <= 1e-9)
    assert first.n_iter_ == 5 and not first.converged_
    assert not first.user_factors_[3].any() and not first.item_factors_[4].any()
    assert first.predict_users([2, 0]).shape == (2, 5)
    assert np.isfinite(first.predict_users([2, 0])).all()
    stopped = ImplicitALS(factors=3, iterations=5, tolerance=1).fit(w, ownership=b)
    assert stopped.converged_ and stopped.n_iter_ == 1


def test_indexed_scoring_preserves_batch_order_seen_mask_and_cold_policies():
    from gamerel.ials import ImplicitALS
    b, w = toy(); model = ImplicitALS(factors=3, iterations=2).fit(w, ownership=b)
    # Force owned games above all eligible games; the evaluator must still mask them.
    scores = np.array([[100, 99, 3, 2, 1], [0, 100, 99, 3, 2], [100, 3, 2, 99, 1], [0, 0, 0, 0, 0.]])
    called = []
    def indexed(rows):
        called.extend(rows.tolist()); return scores[rows]
    model.predict_users = indexed
    truth = pd.DataFrame({'user_id': ['u2', 'u0', 'u0', 'cold'], 'item_id': ['b', 'c', 'cold_item', 'c']})
    users = pd.Index(['u0', 'u1', 'u2', 'u3']); items = pd.Index(['a', 'b', 'c', 'd', 'e'])
    results = [evaluate(model, w, truth, users, items, seen_matrix=b, k_values=(1, 20),
                        batch_size=batch, return_per_user=True) for batch in (1, 2)]
    assert called == [0, 2, 0, 2]
    assert results[0] == results[1]
    assert results[0]['recall@1'] == .75
    assert results[0]['cold_users_excluded'] == 1 and results[0]['cold_items_counted_as_misses'] == 1


@pytest.mark.parametrize('parameters', [
    {'factors': 0}, {'factors': True}, {'iterations': 0}, {'regularization': 0},
    {'regularization': np.nan}, {'beta': -1}, {'beta': np.inf}, {'seed': -1},
    {'seed': True}, {'tolerance': -1}, {'confidence_calibration': 'silent'},
])
def test_invalid_model_settings_fail_before_training(parameters):
    from gamerel.ials import ImplicitALS
    with pytest.raises(ValueError):
        ImplicitALS(**parameters)


def test_confidence_rejects_nonbinary_ownership_invalid_weights_and_support_mismatch():
    from gamerel.ials import build_confidence
    b, w = toy()
    for invalid, owned in ((-w, b), (w*float('nan'), b), (w, b*2),
                           (w, b[:, :3]), (sparse.csr_matrix(np.ones(b.shape)), b)):
        with pytest.raises(ValueError):build_confidence(invalid, owned, beta=2)
    duplicate = sparse.csr_matrix(([1., 1.], [0, 0], [0, 2]), shape=(1, 2))
    with pytest.raises(ValueError):build_confidence(duplicate, duplicate, beta=2)


def test_extreme_confidence_scale_fails_visibly_instead_of_exporting_nonfinite_metadata():
    from gamerel.ials import build_confidence
    b = sparse.csr_matrix([[1., 1.]])
    with pytest.raises(ValueError):
        build_confidence(b*1e308, b, beta=0)
    with pytest.raises(ValueError):
        build_confidence(b*1e200, b, beta=1e200)
    with pytest.raises(ValueError):
        build_confidence(b.astype(complex)*(1+1j), b, beta=2)


def test_factor_batch_scores_match_inner_products_and_reject_unknown_training_rows():
    from gamerel.ials import ImplicitALS
    b, w = toy()
    with pytest.raises(RuntimeError):ImplicitALS().predict_users([0])
    model = ImplicitALS(factors=2, iterations=2).fit(w, ownership=b)
    np.testing.assert_allclose(model.predict_users([2, 0]),
                               model.user_factors_[[2, 0]] @ model.item_factors_.T)
    for rows in ([-1], [4], [.5], [True], [[0]]):
        with pytest.raises(ValueError):model.predict_users(rows)


@pytest.mark.parametrize('run', [
    {'id': 'bad', 'model': 'ials', 'regularization': 0},
    {'id': 'bad', 'model': 'ials', 'confidence_calibration': 'silent'},
    {'id': 'bad', 'model': 'turbocf', 'beta': 40},
    {'id': 'bad', 'model': 'ials', 'weight_scale': 2},
    {'id': 'bad', 'model': 'ials', 'weight_scale': .5},
    {'id': 'bad', 'model': 'ials', 'weight': 'W1_CAL'},
])
def test_invalid_als_configuration_is_rejected_before_any_data_access(monkeypatch, run):
    from gamerel import validation
    def forbidden(*args, **kwargs):
        raise AssertionError('Invalid configuration must not load a dataset')
    monkeypatch.setattr(validation, 'load_validation', forbidden)
    with pytest.raises(ValueError):validation.run_validation({'data_dir': 'unused', 'runs': [run]})


def test_validation_runner_uses_only_train_valid_and_records_ials_contract(monkeypatch):
    from gamerel import data
    from gamerel.validation import run_validation
    original = data.read_split; accessed = []
    def guarded(folder, split):
        assert split in ('train', 'valid'); accessed.append(split)
        return original(folder, split)
    monkeypatch.setattr(data, 'read_split', guarded)
    config = {'data_dir': str(Path(__file__).parent/'fixtures'),
              'evaluation': {'k_values': [10, 20], 'batch_size': 2, 'save_per_user': True,
                             'item_groups': True, 'tail_share': True},
              'runs': [{'id': 'toy_'+arm, 'model': 'ials', 'weight': arm, 'factors': 3,
                        'regularization': .2, 'iterations': 2, 'beta': 3, 'seed': 0}
                       for arm in ('W0', 'W1', 'W2', 'W3')]}
    result = run_validation(config)
    assert accessed == ['train', 'valid'] and len(result['input_files']) == 4
    assert 'ials.py' in result['source_sha256']
    cohorts = [r['user_metrics']['cohort'] for r in result['runs']]
    assert all(c == cohorts[0] for c in cohorts)
    for run in result['runs']:
        assert run['configuration']['preference'] == 'independent_binary_training_ownership'
        assert run['configuration']['confidence_calibration'] == 'mean_observed'
        assert run['ials_diagnostics']['confidence']['owned_interactions'] == result['data']['train_interactions']
        assert run['ials_diagnostics']['iterations_completed'] == 2
        assert run['metrics']['item_group_metrics']['ranking_universe'] == 'full_training_catalog'
        assert 'tail_share@20' in run['metrics'] and np.isfinite(run['metrics']['ndcg@20'])


@pytest.mark.parametrize('calibration', ['none', 'mean_observed'])
def test_legitimate_synthetic_confidence_modes_remain_explicit_and_recorded(calibration):
    from gamerel.validation import run_validation
    result = run_validation({'data_dir': str(Path(__file__).parent/'fixtures'),
        'runs': [{'id': 'legitimate', 'model': 'ials', 'weight': 'W1',
                  'factors': 2, 'iterations': 1, 'confidence_calibration': calibration}]})
    confidence = result['runs'][0]['ials_diagnostics']['confidence']
    assert confidence['calibration'] == calibration
    assert confidence['raw_observed_confidence']['mean'] == pytest.approx(1+40*confidence['raw_owned_weight_mean'])
    expected = 41 if calibration == 'mean_observed' else confidence['raw_observed_confidence']['mean']
    assert confidence['effective_observed_confidence']['mean'] == pytest.approx(expected)


def test_real_data_validation_cannot_bypass_guard_by_using_a_toy_run_id(tmp_path, monkeypatch):
    from gamerel import validation
    def forbidden(*args, **kwargs):raise AssertionError('Unguarded data access')
    monkeypatch.setattr(validation, 'load_validation', forbidden)
    with pytest.raises(ValueError, match='guard'):
        validation.run_validation({'data_dir': str(tmp_path),
            'runs': [{'id': 'ials_toy_W1', 'model': 'ials', 'weight': 'W0'}]})
