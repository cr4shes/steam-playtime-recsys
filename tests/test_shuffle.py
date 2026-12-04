import hashlib

import numpy as np
import pandas as pd
import pytest

import gamerel.weighting as weighting


def training_rows():
    # The first game's first row is missing: item order must precede filtering.
    return pd.DataFrame({
        'user_id': np.arange(12),
        'item_id': [2, 1, 1, 2, 1, 2, 3, 4, 4, 5, 5, 5],
        'playtime_minutes': [np.nan, 0, 10, 0, 20, 30, 7, 10, 10, np.nan, 0, 0],
    }, index=[90, 8, 8, -4, 30, 2, 40, 5, 0, 90, 6, 7])


def test_shuffle_uses_pcg64_first_item_occurrence_and_original_row_order():
    train = training_rows()
    original_train = train.copy(deep=True)
    base = weighting.weights(train, 'W2')
    original_bytes = base.tobytes()
    base.setflags(write=False)

    shuffled, diagnostic = weighting.shuffle_w2_weights(train, base, seed=0)
    repeated, repeated_diagnostic = weighting.shuffle_w2_weights(train, base, seed=0)

    # PCG64 seed 0 permutes the first two groups by [0, 1], then [2, 0, 1].
    expected = base[[0, 4, 1, 3, 2, 5, 6, 7, 8, 9, 10, 11]]
    assert shuffled.tobytes() == expected.tobytes() == repeated.tobytes()
    assert shuffled.dtype == base.dtype
    assert not np.shares_memory(shuffled, base)
    assert base.tobytes() == original_bytes
    pd.testing.assert_frame_equal(train, original_train)
    assert diagnostic == repeated_diagnostic
    assert diagnostic == {
        'eligible_edges': 10,
        'missing_edges': 2,
        'changed_edges': 3,
        'changed_items': 1,
        'eligible_items': 5,
        'permutable_items': 2,
        'single_or_constant_items': 3,
        'missing_only_items': 0,
        'seed': 0,
        'bit_generator': 'PCG64',
        'per_item_multisets_preserved': True,
        'weights_before_sha256': hashlib.sha256(base.tobytes()).hexdigest(),
        'weights_after_sha256': hashlib.sha256(shuffled.tobytes()).hexdigest(),
    }


def test_shuffle_variant_starts_from_w2_and_includes_observed_zero_durations():
    train = training_rows()
    base = weighting.weights(train, 'W2', eps=0.1)

    shuffled = weighting.weights(train, 'W2_SHUF', eps=0.1, seed=42)

    # Both games change; the observed zero at row 3 receives row 5's weight.
    np.testing.assert_array_equal(shuffled, base[[0, 1, 4, 5, 2, 3, 6, 7, 8, 9, 10, 11]])
    assert shuffled[3] != base[3]
    assert 'W2_SHUF' in weighting.VARIANTS


def test_shuffle_preserves_exact_item_multisets_and_missing_weights():
    train = training_rows()
    base = weighting.weights(train, 'W2')

    shuffled, diagnostic = weighting.shuffle_w2_weights(train, base, seed=42)

    observed = train.playtime_minutes.notna().to_numpy()
    assert shuffled[~observed].tobytes() == base[~observed].tobytes()
    assert np.all(shuffled[~observed] == np.float32(0.525))
    for item in train.item_id.unique():
        mask = observed & (train.item_id.to_numpy() == item)
        assert np.sort(shuffled[mask]).tobytes() == np.sort(base[mask]).tobytes()
    assert diagnostic['per_item_multisets_preserved'] is True
    assert diagnostic['changed_edges'] == 4
    assert diagnostic['changed_items'] == 2


def test_changed_edges_counts_unequal_values_instead_of_moved_ties():
    train = pd.DataFrame({'item_id': [1, 1, 1, 1],
                          'playtime_minutes': [0, 0, 10, np.nan]})
    base = weighting.weights(train, 'W2')

    shuffled, diagnostic = weighting.shuffle_w2_weights(train, base, seed=0)

    np.testing.assert_array_equal(shuffled, base[[2, 0, 1, 3]])
    assert diagnostic['changed_edges'] == 2
    assert diagnostic['changed_items'] == 1


def test_different_seeds_produce_different_assignments_without_changing_multisets():
    train = training_rows()
    base = weighting.weights(train, 'W2')

    first, _ = weighting.shuffle_w2_weights(train, base, seed=0)
    second, _ = weighting.shuffle_w2_weights(train, base, seed=2)

    assert first.tobytes() != second.tobytes()
    assert np.sort(first).tobytes() == np.sort(second).tobytes()


@pytest.mark.parametrize('seed', [None, True, False, -1, 2**32, 0.0, 1.5, '0', np.bool_(True)])
def test_shuffle_rejects_missing_noninteger_boolean_or_out_of_range_seed(seed):
    train = training_rows()
    base = weighting.weights(train, 'W2')

    with pytest.raises(ValueError, match='seed'):
        weighting.shuffle_w2_weights(train, base, seed=seed)
    with pytest.raises(ValueError, match='seed'):
        weighting.weights(train, 'W2_SHUF', seed=seed)


@pytest.mark.parametrize('seed', [0, 2**32 - 1, np.int64(2), np.uint32(1)])
def test_shuffle_accepts_integer_seed_boundaries_and_numpy_integers(seed):
    train = training_rows()

    result = weighting.weights(train, 'W2_SHUF', seed=seed)

    assert result.shape == (len(train),)


@pytest.mark.parametrize('rows,items', [([], []), ([np.nan, np.nan, np.nan], [2, 1, 1])])
def test_all_missing_and_empty_training_have_unchanged_weights_and_no_changes(rows, items):
    train = pd.DataFrame({'item_id': items, 'playtime_minutes': rows})
    base = weighting.weights(train, 'W2')

    shuffled, diagnostic = weighting.shuffle_w2_weights(train, base, seed=0)

    assert shuffled.tobytes() == base.tobytes()
    assert diagnostic['eligible_edges'] == diagnostic['eligible_items'] == 0
    assert diagnostic['changed_edges'] == diagnostic['changed_items'] == 0
    assert diagnostic['missing_edges'] == len(rows)
    assert diagnostic['permutable_items'] == 0
    assert diagnostic['single_or_constant_items'] == len(set(items))
    assert diagnostic['missing_only_items'] == len(set(items))
    assert diagnostic['per_item_multisets_preserved'] is True
    assert diagnostic['weights_before_sha256'] == diagnostic['weights_after_sha256']


@pytest.mark.parametrize('base', [np.ones(2), np.ones((12, 1))])
def test_shuffle_rejects_weights_without_one_value_per_training_row(base):
    with pytest.raises(ValueError, match='one.*row'):
        weighting.shuffle_w2_weights(training_rows(), base, seed=0)


@pytest.mark.parametrize('variant', ['W0', 'W1', 'W1_EPS', 'W1_CAL', 'W2', 'W3'])
def test_existing_variants_ignore_optional_shuffle_seed(variant):
    train = training_rows()

    assert weighting.weights(train, variant, seed=None).tobytes() == weighting.weights(train, variant).tobytes()
