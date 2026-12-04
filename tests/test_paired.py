"""Hand-checkable checks for paired and user-cluster inference."""
import importlib
import math

import numpy as np
import pytest


def paired_module():
    return importlib.import_module("gamerel.paired")


def test_ratio_resamples_users_with_shared_indices_and_linear_percentiles():
    # PCG64(0)'s four samples of two users are 11, 10, 00, 00. Thus
    # column one ratios are 1, 10/11, 0, 0; percentile interpolation is linear.
    result = paired_module().bootstrap_ratio_ci(
        [[0, 0], [10, 20]], [[1, 10], [10, 100]],
        n_resamples=4, seed=0, batch_size=2,
    )
    assert result["estimate"] == pytest.approx([10 / 11, 2 / 11])
    assert result["ci_low"] == [0.0, 0.0]
    assert result["ci_high"] == pytest.approx([437 / 440, 437 / 2200])
    assert result["undefined_resamples"] == [0, 0]
    assert result["n_users"] == 2
    assert result["settings"]["quantile_method"] == "linear"
    assert result["settings"]["resampling_unit"] == "user"


def test_ratio_broadcasts_user_denominator_and_preserves_zero_target_users():
    result = paired_module().bootstrap_ratio_ci(
        [[0, 0], [2, 4]], [0, 4], n_resamples=4, seed=0, batch_size=1,
    )
    assert result["estimate"] == [0.5, 1.0]
    assert result["ci_low"] == result["ci_high"] == [0.5, 1.0]
    assert result["undefined_resamples"] == [2, 2]
    assert result["defined_resamples"] == [2, 2]
    assert result["n_users"] == 2


def test_ratio_undefined_point_and_all_replicates_are_json_null():
    result = paired_module().bootstrap_ratio_ci(
        [0, 0], [0, 0], n_resamples=4, seed=0,
    )
    assert result["estimate"] is None
    assert result["ci_low"] is None
    assert result["ci_high"] is None
    assert result["undefined_resamples"] == 4
    assert result["defined_resamples"] == 0


def test_bootstrap_mean_is_paired_user_average_and_independent_of_batch_size():
    # The same four draws give means 2, 1, 0, 0: the upper bound is 1.925.
    result = paired_module().bootstrap_mean_ci([0, 2], n_resamples=4, seed=0, batch_size=1)
    assert result["estimate"] == 1.0
    assert result["ci_low"] == 0.0
    assert result["ci_high"] == pytest.approx(1.925)
    other = paired_module().bootstrap_mean_ci([0, 2], n_resamples=4, seed=0, batch_size=4)
    assert result["ci_low"] == other["ci_low"]
    assert result["ci_high"] == other["ci_high"]


def test_bootstrap_default_settings_are_reproducible():
    first = paired_module().bootstrap_mean_ci([1, 2, 4])
    second = paired_module().bootstrap_mean_ci([1, 2, 4])
    assert first == second
    settings = first["settings"]
    assert settings["n_resamples"] == 10000
    assert settings["seed"] == 20261204
    assert settings["batch_size"] == 16
    assert settings["confidence_level"] == 0.95
    assert settings["rng"] == "PCG64"


def test_bootstrap_draw_allocations_are_bounded_by_batch(monkeypatch):
    # Instrument the real generator; reject an allocation of all B*n indices.
    module = paired_module()
    real_generator = np.random.Generator
    sizes = []

    class BoundedGenerator:
        def __init__(self, bit_generator):
            self.generator = real_generator(bit_generator)

        def integers(self, low, high=None, size=None, **kwargs):
            assert size[0] <= 3
            assert size[1] == 20
            sizes.append(size)
            return self.generator.integers(low, high, size=size, **kwargs)

    monkeypatch.setattr(module.np.random, "Generator", BoundedGenerator)
    result = module.bootstrap_mean_ci(np.ones(20), n_resamples=11, batch_size=3)
    assert result["ci_low"] == result["ci_high"] == 1.0
    assert sum(shape[0] for shape in sizes) == 11


@pytest.mark.parametrize("numerator,denominator", [
    ([], []), ([1, np.nan], [1, 1]), ([1, 2], [1, np.inf]),
    ([1, 2], [1]), ([[1, 2], [3, 4]], [[1], [1]]),
    ([[1, 2]], [[1, 2, 3]]), ([[[1]]], [1]), ([1, 2], [[1], [2]]),
    (np.empty((2, 0)), [1, 1]),
])
def test_bootstrap_rejects_empty_nonfinite_and_misaligned_arrays(numerator, denominator):
    with pytest.raises(ValueError):
        paired_module().bootstrap_ratio_ci(numerator, denominator, n_resamples=4)


@pytest.mark.parametrize("setting,value", [
    ("n_resamples", 0), ("n_resamples", -1), ("n_resamples", 1.5),
    ("n_resamples", True), ("batch_size", 0), ("batch_size", -2),
    ("batch_size", 1.5), ("batch_size", False), ("seed", -1),
    ("seed", 1.5), ("seed", True),
])
def test_bootstrap_rejects_invalid_budgets_and_seeds(setting, value):
    with pytest.raises(ValueError):
        paired_module().bootstrap_mean_ci([0, 1], **{setting: value})


def test_paired_raw_signs_effects_and_asymptotic_tie_corrected_wilcoxon():
    result = paired_module().paired_comparison(
        [1, 2, -2, 0], [0, 0, 0, 0], n_resamples=32, seed=0,
    )
    # Nonzero average ranks are 1, 2.5, 2.5: W+=3.5, W-=2.5.
    # Wilcox drops the zero; var(W)=27/8, z=(2.5-3)/sqrt(27/8).
    assert result["mean_difference"] == 0.25
    assert result["improved"] == 2
    assert result["worsened"] == 1
    assert result["tied"] == 1
    assert result["n_users"] == 4
    assert result["cohen_dz"] == pytest.approx(math.sqrt(3 / 140))
    assert result["rank_biserial"] == pytest.approx(1 / 6)
    assert result["mean_ci"]["estimate"] == 0.25
    test = result["wilcoxon"]
    assert test["statistic"] == 2.5
    assert test["zstatistic"] == pytest.approx(-math.sqrt(2 / 27))
    expected_p = math.erfc(math.sqrt(1 / 27))
    assert test["p"] == pytest.approx(expected_p)
    assert test["log10_p"] == pytest.approx(math.log10(expected_p))
    assert test["n_zero"] == 1
    assert test["n_nonzero"] == 3
    settings = test["settings"]
    assert settings["zero_method"] == "wilcox"
    assert settings["method"] == "asymptotic"
    assert settings["correction"] is False
    assert settings["alternative"] == "two-sided"
    assert settings["difference_round_decimals"] == 12
    assert settings["scipy_version"]


def test_swapping_arms_reverses_effects_and_preserves_two_sided_inference():
    forward = paired_module().paired_comparison([1, 2, -2, 0], [0] * 4, n_resamples=32)
    reverse = paired_module().paired_comparison([0] * 4, [1, 2, -2, 0], n_resamples=32)
    assert reverse["mean_difference"] == -forward["mean_difference"]
    assert reverse["cohen_dz"] == -forward["cohen_dz"]
    assert reverse["rank_biserial"] == -forward["rank_biserial"]
    assert reverse["improved"] == forward["worsened"]
    assert reverse["worsened"] == forward["improved"]
    assert reverse["wilcoxon"]["p"] == forward["wilcoxon"]["p"]
    assert reverse["mean_ci"]["ci_low"] == pytest.approx(-forward["mean_ci"]["ci_high"])
    assert reverse["mean_ci"]["ci_high"] == pytest.approx(-forward["mean_ci"]["ci_low"])


def test_rounding_affects_ranks_only_and_preserves_raw_mean_and_sign_counts():
    values = [1.0, -1.0 + 5e-14, 1e-14]
    result = paired_module().paired_comparison(values, [0] * 3, n_resamples=16)
    assert result["mean_difference"] == sum(values) / 3
    assert result["improved"] == 2
    assert result["worsened"] == 1
    assert result["tied"] == 0
    assert result["rank_biserial"] == 0.0
    assert result["wilcoxon"]["n_zero"] == 1
    assert result["wilcoxon"]["statistic"] == 1.5
    assert result["wilcoxon"]["p"] == 1.0


@pytest.mark.parametrize("values", [[0.0], [0.0, 0.0, 0.0], [1.0, 2.0, 100.0]])
def test_all_ties_have_explicit_null_test_and_undefined_cohen_dz(values):
    result = paired_module().paired_comparison(values, values, n_resamples=8)
    assert result["mean_difference"] == 0.0
    assert result["mean_ci"]["ci_low"] == result["mean_ci"]["ci_high"] == 0.0
    assert result["cohen_dz"] is None
    assert result["rank_biserial"] == 0.0
    assert result["tied"] == len(values)
    test = result["wilcoxon"]
    assert test["statistic"] == test["zstatistic"] == 0.0
    assert test["p"] == 1.0
    assert test["log10_p"] == 0.0
    assert test["n_zero"] == len(values)
    assert test["n_nonzero"] == 0


def test_paired_bootstrap_keeps_large_correlated_arm_values_together():
    result = paired_module().paired_comparison(
        [0, 100], [0, 99], n_resamples=4, seed=0, batch_size=2,
    )
    assert result["mean_difference"] == 0.5
    assert result["mean_ci"]["ci_low"] == 0.0
    assert result["mean_ci"]["ci_high"] == pytest.approx(0.9625)


def test_constant_positive_difference_has_degenerate_ci_and_undefined_cohen_dz():
    result = paired_module().paired_comparison([2, 2, 2], [1, 1, 1], n_resamples=8)
    assert result["cohen_dz"] is None
    assert result["rank_biserial"] == 1.0
    assert result["mean_difference"] == 1.0
    assert result["mean_ci"]["ci_low"] == result["mean_ci"]["ci_high"] == 1.0


def test_constant_fractional_difference_cannot_create_spurious_huge_cohen_dz():
    # A rounded floating-point mean can give np.std([0.1]*3) a tiny nonzero
    # value. Exactly constant observed differences still have zero variance.
    result = paired_module().paired_comparison([0.1] * 3, [0.0] * 3, n_resamples=8)
    assert result["cohen_dz"] is None


def test_single_nonzero_pair_has_undefined_cohen_dz_and_valid_wilcoxon():
    result = paired_module().paired_comparison([2], [1], n_resamples=8)
    assert result["cohen_dz"] is None
    assert result["wilcoxon"]["statistic"] == 0.0
    assert result["wilcoxon"]["p"] == pytest.approx(math.erfc(1 / math.sqrt(2)))


def test_underflowed_wilcoxon_p_retains_finite_log10_probability():
    # Equal nonzero ranks yield z=-sqrt(n). At n=2000 p underflows float64;
    # a three-term normal-tail expansion is accurate here to <1e-8 log10 units.
    result = paired_module().paired_comparison(np.ones(2000), np.zeros(2000), n_resamples=2)
    test = result["wilcoxon"]
    assert test["p"] == 0.0
    assert test["zstatistic"] == pytest.approx(-math.sqrt(2000))
    expected_log = (-1000 + math.log(2) - 0.5 * math.log(2 * math.pi)
                    - 0.5 * math.log(2000) + math.log(1 - 1 / 2000 + 3 / 2000**2)) / math.log(10)
    assert math.isfinite(test["log10_p"])
    assert test["log10_p"] == pytest.approx(expected_log, abs=1e-8)


@pytest.mark.parametrize("a,b", [
    ([], []), ([1], [1, 2]), ([[1, 2]], [[1, 2]]),
    ([1, np.nan], [1, 2]), ([1, 2], [1, np.inf]), ([1e308], [-1e308]),
])
def test_paired_comparison_rejects_nonfinite_empty_or_misaligned_pairs(a, b):
    with pytest.raises(ValueError):
        paired_module().paired_comparison(a, b, n_resamples=4)


def test_holm_adjustment_preserves_pair_order_and_monotonic_stepdown():
    assert paired_module().holm_adjust([0.01, 0.04, 0.03, 0.002]) == pytest.approx(
        [0.03, 0.06, 0.06, 0.008],
    )
    assert paired_module().holm_adjust([0.5, 0.5, 1.0, 0.0]) == [1.0, 1.0, 1.0, 0.0]
    assert paired_module().holm_adjust([0.00001]) == [0.00001]


@pytest.mark.parametrize("values", [[], [-0.1], [1.1], [np.nan], [np.inf], [[0.5]]])
def test_holm_rejects_invalid_probability_family(values):
    with pytest.raises(ValueError):
        paired_module().holm_adjust(values)
