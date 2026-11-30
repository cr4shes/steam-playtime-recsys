import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import sparse

from gamerel.data import (ITEM, TIME, USER, check_integrity, load_validation,
                          matrix_from_train)
from gamerel.evaluation import evaluate
from gamerel.models import ItemKNN, MostPopular
from gamerel.weighting import weights


def frame(rows):
    return pd.DataFrame(rows, columns=[USER, ITEM, TIME])


def test_validation_loading_never_opens_test_files(tmp_path):
    (tmp_path / 'valid_data').mkdir()
    for name, text in {'train_game.txt': 'u,b,a\nv,a,c\n',
                       'train_time.txt': 'u,0,60\nv,120,180\n',
                       'valid_data/valid_game.txt': 'u,c\n',
                       'valid_data/valid_time.txt': 'u,15\n'}.items():
        (tmp_path / name).write_text(text, encoding='utf-8')
    data = load_validation(tmp_path)
    assert data.users.tolist() == ['u', 'v']
    assert data.items.tolist() == ['b', 'a', 'c']
    assert set(data.parse_reports) == {'train', 'valid'}


def test_integrity_does_not_disclose_cold_identifiers():
    private = str(10**16 + 7)
    result = check_integrity({'train': frame([('u', 'a', 1)]),
                              'valid': frame([(private, 'x', np.nan)])})
    assert result['cold_user_counts']['valid'] == 1
    assert private not in json.dumps(result)


@pytest.mark.parametrize('duration', [-1, np.inf, -np.inf])
def test_invalid_observed_duration_rejected(duration):
    with pytest.raises(ValueError):
        check_integrity({'train': frame([('u', 'a', duration)])})


def test_exact_full_catalog_metrics_and_cold_policies():
    users = pd.Index(['warm']); items = pd.Index(['seen', 'hit', 'other'])
    history = sparse.csr_matrix([[1, 0, 0]], dtype=np.float32)
    truth = frame([('warm', 'hit', 1), ('warm', 'cold_item', 1), ('cold_user', 'hit', 1)])

    class Fixed:
        def predict(self, batch):
            return np.broadcast_to([999, 2, 1], (batch.shape[0], 3)).copy()

    result = evaluate(Fixed(), history, truth, users, items, seen_matrix=history,
                      k_values=(1, 20), batch_size=1)
    assert result['recall@20'] == 0.5
    assert result['ndcg@20'] == pytest.approx(1 / (1 + 1 / np.log2(3)))
    assert result['evaluated_users'] == 1
    assert result['cold_users_excluded'] == 1
    assert result['cold_items_counted_as_misses'] == 1


def test_zero_weight_ownership_is_masked_and_no_padding():
    users = pd.Index(['u']); items = pd.Index(['a', 'b'])
    train = frame([('u', 'a', 0), ('u', 'b', 0)])
    matrix = matrix_from_train(train, users, items, [0, 0])
    seen = matrix_from_train(train, users, items)
    result = evaluate(MostPopular().fit(seen), matrix,
                      frame([('u', 'outside', 1)]), users, items,
                      seen_matrix=seen, k_values=(20,))
    assert result['recall@20'] == 0
    assert result['coverage_at_max_k'] == 0


def test_stable_ties_follow_training_catalog_and_batch_invariance():
    users = pd.Index(['u', 'v']); items = pd.Index(['z', 'a', 'b'])
    matrix = sparse.csr_matrix([[0, 0, 1], [0, 0, 1]], dtype=np.float32)
    truth = frame([('u', 'z', 1), ('v', 'z', 1)])
    model = MostPopular().fit(matrix)
    for batch_size in (1, 2):
        result = evaluate(model, matrix, truth, users, items, seen_matrix=matrix,
                          k_values=(1,), batch_size=batch_size)
        assert result['recall@1'] == 1


def test_itemknn_matches_independent_scalar_cosine_calculation():
    dense = np.array([[1, 0, 2], [0, 3, 1], [2, 1, 0]], dtype=float)
    expected = np.zeros((3, 3))
    for i in range(3):
        for j in range(3):
            if i != j:
                dot = sum(dense[u, i] * dense[u, j] for u in range(3))
                norm = sum(dense[u, i]**2 for u in range(3))**0.5
                norm *= sum(dense[u, j]**2 for u in range(3))**0.5
                expected[i, j] = dot / (norm + 10)
    matrix = sparse.csr_matrix(dense)
    model = ItemKNN(n_neighbors=3, shrink=10).fit(matrix)
    np.testing.assert_allclose(model.sim, expected, rtol=1e-6)
    np.testing.assert_allclose(model.predict(matrix), dense @ expected, rtol=1e-6)


def test_scale_and_shrinkage_control():
    matrix = sparse.csr_matrix([[1, 0, 2], [0, 3, 1], [2, 1, 0]])
    a = ItemKNN(n_neighbors=3, shrink=10).fit(matrix)
    b = ItemKNN(n_neighbors=3, shrink=10).fit(4 * matrix)
    c = ItemKNN(n_neighbors=3, shrink=160).fit(4 * matrix)
    assert not np.allclose(a.sim, b.sim)
    np.testing.assert_allclose(a.sim, c.sim, rtol=1e-6)


def test_original_w1_formula_and_separate_mean_calibration():
    train = frame([('u', 'a', 0), ('v', 'a', 60), ('w', 'b', 180), ('x', 'b', np.nan)])
    raw = weights(train, 'W1', c=60)
    expected = np.log1p(np.array([0, 60, 180, 60]) / 60)
    np.testing.assert_allclose(raw, expected, rtol=1e-6)
    calibrated = weights(train, 'W1_CAL', c=60)
    assert calibrated.mean() == pytest.approx(weights(train, 'W2').mean())
    np.testing.assert_allclose(calibrated[raw > 0] / raw[raw > 0],
                               np.full(3, calibrated[1] / raw[1]), rtol=1e-6)


def test_midrank_shrinkage_missing_and_nondefault_dataframe_index():
    train = frame([('u', 'a', 0), ('v', 'a', 0), ('w', 'a', 60), ('x', 'b', np.nan)])
    train.index = [99, 2, 8, 14]
    local = weights(train, 'W2', eps=0.1)
    np.testing.assert_allclose(local, 0.1 + 0.9 * np.array([1/3, 1/3, 5/6, 0.5]))
    np.testing.assert_allclose(weights(train, 'W3', lam=0), weights(train, 'W2'))
    assert weights(train, 'W3', lam=20)[3] == pytest.approx(0.525)
    train[TIME] = np.nan
    np.testing.assert_allclose(weights(train, 'W3'), np.full(4, 0.525))


def test_public_audit_has_no_private_identifiers():
    from gamerel.audit import compute_audit, render_markdown
    audit, _ = compute_audit(Path(__file__).parent / 'fixtures')
    assert 'cold_user_counts' in audit['integrity']
    assert 'test_users_missing_from_train' not in audit['joins']
    assert 'test_cold_user_count' in audit['joins']
    assert '(missing:' not in render_markdown(audit, [])


def test_incomplete_validation_is_rejected(tmp_path):
    (tmp_path / 'valid_data').mkdir()
    for name, text in {'train_game.txt': 'u,a\n', 'train_time.txt': 'u,60\n',
                       'valid_data/valid_game.txt': 'u,b\nv,c',
                       'valid_data/valid_time.txt': 'u,5\nv,6'}.items():
        (tmp_path / name).write_text(text, encoding='utf-8')
    with pytest.raises(ValueError, match='Validation'):
        load_validation(tmp_path)


def test_no_observations_calibration_still_matches_w2():
    train = frame([('u', 'a', np.nan), ('v', 'b', np.nan)])
    np.testing.assert_array_equal(weights(train, 'W1'), np.ones(2))
    assert weights(train, 'W1_CAL').mean() == pytest.approx(weights(train, 'W2').mean())


def test_cold_targets_of_excluded_users_are_reported_separately():
    users = pd.Index(['u']); items = pd.Index(['a', 'b'])
    history = sparse.csr_matrix([[1, 0]], dtype=np.float32)
    truth = frame([('u', 'b', 1), ('excluded', 'outside', 1)])
    result = evaluate(MostPopular().fit(history), history, truth, users, items,
                      seen_matrix=history, k_values=(20,))
    assert result['cold_items_counted_as_misses'] == 0
    assert result['cold_item_interactions_total'] == 1
    assert result['evaluated_heldout_interactions'] == 1
