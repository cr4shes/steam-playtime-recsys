"""Paired inference with users as the resampling unit.

These numerical functions consume already aligned values. They do not load,
align, or save private observations. Returned summaries contain JSON-safe Python
values; an undefined ratio or interval endpoint is represented by ``None``.
"""
from __future__ import annotations

from numbers import Integral

import numpy as np
import scipy
from scipy.special import log_ndtr
from scipy.stats import rankdata, wilcoxon


def _array(values, name: str) -> np.ndarray:
    try:
        result = np.asarray(values, dtype=np.float64)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must be a finite numeric array") from error
    if result.ndim not in (1, 2) or result.size == 0:
        raise ValueError(f"{name} must be a nonempty one- or two-dimensional array")
    if not np.isfinite(result).all():
        raise ValueError(f"{name} must contain only finite values")
    return result


def _integer(value, name: str, *, minimum: int) -> int:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return int(value)


def _output(values: np.ndarray, scalar: bool):
    result = [None if np.isnan(value) else float(value) for value in values]
    return result[0] if scalar else result


def bootstrap_ratio_ci(
    numerator,
    denominator,
    *,
    n_resamples: int = 10000,
    seed: int = 20261204,
    batch_size: int = 16,
) -> dict:
    """Percentile 95% CI for ratios of sums, resampling whole users.

    ``numerator`` has shape ``(n_users,)`` or ``(n_users, n_metrics)``.
    ``denominator`` has the same shape, or shape ``(n_users,)`` to share a
    denominator across metrics. The same sampled user indices are used for all
    numerators and denominators. Zero-target users must remain in these arrays.

    A zero denominator makes that point/replicate undefined. Undefined replicates
    are counted and omitted from percentile computation; if none are defined,
    both endpoints are ``None``. For 1D input, output fields are scalars; for 2D
    input, they are lists in input-column order. Draw indices and gathered values
    are bounded by ``batch_size * n_users``, never ``n_resamples * n_users``.
    """
    numerator = _array(numerator, "numerator")
    denominator = _array(denominator, "denominator")
    n_resamples = _integer(n_resamples, "n_resamples", minimum=1)
    batch_size = _integer(batch_size, "batch_size", minimum=1)
    seed = _integer(seed, "seed", minimum=0)
    scalar = numerator.ndim == 1
    if denominator.shape != numerator.shape:
        if numerator.ndim != 2 or denominator.shape != (numerator.shape[0],):
            raise ValueError("denominator must match numerator or have one value per user")
        denominator = np.broadcast_to(denominator[:, None], numerator.shape)
    if scalar:
        numerator = numerator[:, None]
        denominator = denominator[:, None]
    n_users, n_metrics = numerator.shape
    rng = np.random.Generator(np.random.PCG64(seed))
    samples = np.full((n_resamples, n_metrics), np.nan)
    estimate = np.full(n_metrics, np.nan)
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            total_denominator = denominator.sum(axis=0)
            np.divide(numerator.sum(axis=0), total_denominator, out=estimate,
                      where=total_denominator != 0)
            for start in range(0, n_resamples, batch_size):
                stop = min(start + batch_size, n_resamples)
                indices = rng.integers(0, n_users, size=(stop - start, n_users))
                # Gather one column at a time to avoid a batch*n_users*n_metrics
                # temporary. All columns still use exactly the same indices.
                for column in range(n_metrics):
                    numerators = numerator[:, column][indices].sum(axis=1)
                    denominators = denominator[:, column][indices].sum(axis=1)
                    np.divide(numerators, denominators, out=samples[start:stop, column],
                              where=denominators != 0)
    except FloatingPointError as error:
        raise ValueError("ratio arithmetic overflowed; use smaller finite values") from error
    low = np.full(n_metrics, np.nan)
    high = np.full(n_metrics, np.nan)
    defined = np.sum(~np.isnan(samples), axis=0)
    for column in range(n_metrics):
        values = samples[:, column]
        if defined[column]:
            low[column], high[column] = np.quantile(
                values[~np.isnan(values)], [0.025, 0.975], method="linear",
            )
    defined_output = [int(value) for value in defined]
    undefined_output = [n_resamples - value for value in defined_output]
    return {
        "estimate": _output(estimate, scalar),
        "ci_low": _output(low, scalar),
        "ci_high": _output(high, scalar),
        "defined_resamples": defined_output[0] if scalar else defined_output,
        "undefined_resamples": undefined_output[0] if scalar else undefined_output,
        "n_users": n_users,
        "settings": {
            "n_resamples": n_resamples,
            "seed": seed,
            "batch_size": batch_size,
            "confidence_level": 0.95,
            "method": "percentile",
            "quantile_method": "linear",
            "rng": "PCG64",
            "resampling_unit": "user",
            "undefined_replicate_policy": "exclude_and_count",
            "numpy_version": np.__version__,
        },
    }


def bootstrap_mean_ci(
    values,
    *,
    n_resamples: int = 10000,
    seed: int = 20261204,
    batch_size: int = 16,
) -> dict:
    """Percentile 95% mean CI using the same whole-user ratio bootstrap."""
    values = _array(values, "values")
    return bootstrap_ratio_ci(
        values, np.ones(values.shape[0]), n_resamples=n_resamples,
        seed=seed, batch_size=batch_size,
    )


def paired_comparison(
    a,
    b,
    *,
    n_resamples: int = 10000,
    seed: int = 20261204,
    batch_size: int = 16,
) -> dict:
    """Summarize aligned user differences ``a - b`` and exploratory inference.

    Mean differences, exact sign counts, the bootstrap, and paired Cohen's dz
    use unrounded differences. Dz divides the mean by the sample standard
    deviation (ddof=1); it is undefined for one pair or zero variance. Only the
    Wilcoxon test and signed rank-biserial effect use differences rounded to
    twelve decimal places. Their zero differences are excluded, tied absolute
    differences receive average ranks, and positive effects favor ``a``.

    Wilcoxon uses its two-sided asymptotic approximation without a continuity
    correction. The all-zero case is explicitly assigned statistic=0, p=1,
    z=0, and rank-biserial=0. Log10 probabilities remain finite when float64 p
    underflows, using the test's asymptotic z statistic and a log normal tail.
    """
    a = _array(a, "a")
    b = _array(b, "b")
    if a.ndim != 1 or b.ndim != 1 or a.shape != b.shape:
        raise ValueError("a and b must be aligned nonempty one-dimensional arrays")
    try:
        with np.errstate(over="raise", invalid="raise"):
            difference = a - b
            rounded = np.round(difference, decimals=12)
            constant = np.all(difference == difference[0])
            standard_deviation = (float(np.std(difference, ddof=1))
                                  if a.size > 1 and not constant else 0.0)
    except FloatingPointError as error:
        raise ValueError("paired arithmetic overflowed; use smaller finite values") from error
    mean_ci = bootstrap_mean_ci(
        difference, n_resamples=n_resamples, seed=seed, batch_size=batch_size,
    )
    mean_difference = mean_ci["estimate"]
    cohen_dz = float(mean_difference / standard_deviation) if standard_deviation > 0 else None
    nonzero = rounded[rounded != 0]
    n_nonzero = int(nonzero.size)
    n_zero = int(a.size - n_nonzero)
    statistic, p_value, z_statistic, log10_p, rank_biserial = 0.0, 1.0, 0.0, 0.0, 0.0
    if n_nonzero:
        test = wilcoxon(
            rounded, zero_method="wilcox", method="asymptotic",
            correction=False, alternative="two-sided",
        )
        statistic = float(test.statistic)
        p_value = float(test.pvalue)
        z_statistic = float(test.zstatistic)
        log10_p = (float(np.log10(p_value)) if p_value > 0 else
                   float((np.log(2.0) + log_ndtr(-abs(z_statistic))) / np.log(10.0)))
        ranks = rankdata(np.abs(nonzero), method="average")
        w_plus = float(ranks[nonzero > 0].sum())
        w_minus = float(ranks[nonzero < 0].sum())
        rank_biserial = (w_plus - w_minus) / (w_plus + w_minus)
    return {
        "n_users": int(a.size),
        "mean_difference": mean_difference,
        "improved": int(np.count_nonzero(difference > 0)),
        "worsened": int(np.count_nonzero(difference < 0)),
        "tied": int(np.count_nonzero(difference == 0)),
        "mean_ci": mean_ci,
        "cohen_dz": cohen_dz,
        "rank_biserial": rank_biserial,
        "settings": {
            "difference": "A-B",
            "mean_and_sign_counts": "unrounded_differences",
            "cohen_dz_standard_deviation_ddof": 1,
            "rank_biserial": "(W_plus-W_minus)/(W_plus+W_minus)",
            "inference_role": "exploratory",
        },
        "wilcoxon": {
            "statistic": statistic,
            "p": p_value,
            "log10_p": log10_p,
            "zstatistic": z_statistic,
            "n_zero": n_zero,
            "n_nonzero": n_nonzero,
            "settings": {
                "zero_method": "wilcox",
                "method": "asymptotic",
                "correction": False,
                "alternative": "two-sided",
                "difference_round_decimals": 12,
                "rank_ties": "average",
                "scipy_version": scipy.__version__,
            },
        },
    }


def holm_adjust(pvalues) -> list[float]:
    """Holm step-down familywise adjustment, preserving input order.

    Supply the complete prespecified family (twelve core tests in this study).
    This helper does not select tests, interpret significance, or replace raw p.
    """
    pvalues = _array(pvalues, "pvalues")
    if pvalues.ndim != 1 or np.any((pvalues < 0) | (pvalues > 1)):
        raise ValueError("pvalues must be a nonempty one-dimensional array in [0, 1]")
    order = np.argsort(pvalues, kind="stable")
    adjusted = np.empty(pvalues.size)
    adjusted[order] = np.minimum(
        1.0, np.maximum.accumulate(pvalues[order] * np.arange(pvalues.size, 0, -1)),
    )
    return [float(value) for value in adjusted]
