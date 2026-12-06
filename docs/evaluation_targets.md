# Ownership and secondary engaged-target evaluation

This December 5 analysis is **post-hoc, exploratory and validation-only**. It
does not replace Proposal v5, the original RQ1 or its ownership results. The
earlier claimed played-only result was unrecovered; this is a newly specified,
reproducible analysis, not retrospective verification of that claim.

## Relevance definitions

Original ownership/interaction relevance includes every held-out interaction,
regardless of its recorded duration: 116,314 targets on 50,000 warm validation
users. Missing duration is distinct from observed zero. Existing result files
and ownership tables are preserved.

Secondary definitions use validation duration **only as an evaluation label**:

| Definition | Exact requirement | Eligible targets | Eligible users |
|---|---|---:|---:|
| Median, principal engaged definition | Observed duration >0 and >= the game's observed training median | 34,106 | 21,223 |
| Q75 sensitivity | Observed duration >0 and >= the game's observed training 75th percentile | 16,717 | 12,382 |
| H60 sensitivity | Observed duration >=60 minutes | 50,113 | 28,414 |

Median/Q75 thresholds use only observed training durations, including zero, with
linear quantile interpolation. Equality at the threshold qualifies, subject to
the strictly positive-duration gate. An all-zero training distribution therefore
does not make a zero-minute validation interaction relevant. Thresholds and all
weighting/imputation/normalization statistics are fitted on training alone.

## Missing, cold and exclusion policies

Missing validation durations and observed zeros are excluded from all engaged
definitions. For Median/Q75, games with no observed training duration have no
threshold and are excluded; cold items also lack a training threshold. H60 needs
no item-specific estimate, so qualifying cold-item targets remain relevant and
count as misses against the full training catalog. Its six such targets are
retained. No per-game imputation of validation durations is performed.

Exclusion precedence is cold user, missing validation duration, zero duration,
cold item without a relative threshold, known item without an observed training
duration, then below threshold. These categories are mutually exclusive:

| Category | Median | Q75 | H60 |
|---|---:|---:|---:|
| Eligible | 34,106 | 16,717 | 50,113 |
| Missing validation duration | 42,129 | 42,129 | 42,129 |
| Zero-minute interaction | 4,898 | 4,898 | 4,898 |
| Cold item without relative threshold | 9 | 9 | 0 |
| Known item without observed training duration | 0 | 0 | 0 |
| Below threshold | 35,172 | 52,561 | 19,174 |
| Cold user excluded | 0 | 0 | 0 |
| **Total original validation targets** | **116,314** | **116,314** | **116,314** |

There are 23 training games without observed durations. Their zero exclusion
count above reflects this validation set and the stated precedence, not their
absence from training. Original ownership evaluation retains all ten cold-item
targets; one has missing duration, explaining why only nine reach the relative
threshold cold-item exclusion category. In H60, cold targets that fail the fixed
duration rule fall into missing/below-threshold categories.

## Two user estimands and matched ranking

**A:** macro Recall@10/20 and NDCG@10/20 among users with at least one eligible
target. **B:** the same metrics over the original 50,000 warm users, assigning
zero to both Recall and NDCG for empty ground truth. Thus B point means equal A
point means times the eligible-user fraction. B bootstrap intervals also resample
empty-target users; they are not obtained merely by scaling A intervals.

Users without eligible targets number 28,777 / 37,618 / 21,586 respectively.
Each definition has a fixed model-independent cohort and relevant-target set;
every paired comparison uses exactly that cohort and denominator. Cold users
would be excluded/reported under the original protocol, rather than receiving a
new model-dependent policy. All validation users in this dataset are warm.

All arms use original Turbo-CF second-order filtering, alpha=0.5, power=1,
batch=256, the same training mappings/full 2,473-item catalog, binary ownership
masking and stable catalog-order tie-breaking. Duration labels never filter
candidates, train a model or choose hyperparameters. One ordered top-20 ranking
per user/arm supports all four relevance definitions. Original ownership metrics
are recomputed only as a compatibility check; original artifacts are untouched.

## Negative controls and uncertainty

W0/W1/W2/W3 retain their original definitions. GLOBAL is the existing finite
W3 lambda=1e9 global-percentile approximation. W2_SHUF seeds 0/1/2 and GLOBAL_SHUF
seed 0 permute observed-duration weights, including observed zeros, within each
training item. Missing-duration neutral weights are unchanged. Ownership edges,
each item's weight multiset and per-item mean are checked before scoring.
These are assignment controls, not proposed recommenders.

For each definition and each cohort, six paired contrasts use 10,000 whole-user
bootstrap resamples: W2-W0; W2-W2_SHUF0/1/2; W2-GLOBAL; GLOBAL-GLOBAL_SHUF0.
PCG64 seed=20261204, batch=16, percentile 95% intervals, linear quantiles.
Identical sampled users are shared across all models/metrics within a job.
Relative differences divide the paired mean difference by the baseline mean;
relative intervals use the corresponding resampled baseline, with undefined
zero-denominator draws counted. Positive/negative/tied users use unrounded
differences. Intervals are pointwise exploratory, not simultaneous or independent
confirmatory tests; no new Wilcoxon/p-value claims are made.

## Interpretation and later independent validation

Engaged-target recovery is a different estimand from ownership recovery. It
conditions on observed held-out engagement and excludes missing/zero durations;
missingness and user-cohort changes may explain part of any apparent advantage.
The eligible-user cohorts are outcome-defined by validation duration labels,
not pre-existing training-derived user types. Re-evaluating ownership within
them describes this conditioning; it does not identify an independent cohort
effect apart from relevance. The later [same-user disjoint-target analysis](../reports/dec06_mechanism.md)
keeps all 21,223 median-eligible users fixed, with zero metrics for empty
subgroups and nonempty-user results separately reported.
Median/Q75 relevance is also conceptually aligned with game-relative percentiles.
A favorable result does not prove actual preference, causal usefulness of exact
duration assignment, or superiority on the original RQ1. Shuffle-seed uncertainty,
shared-item dependence and training uncertainty are not estimated by a user-only
bootstrap with fitted models/weights held fixed.

Before any future held-out test evaluation, the student must approve and freeze:
which secondary definition/cohort is primary for that estimand; exact threshold
interpolation/positive/tie/missing/cold policies; train-only fitted objects;
model/configuration choices; seed and inference/multiplicity plan; and handling
of empty truth. Do not select the definition from eventual test outcomes. The
original ownership outcome must remain separately reported. No test access is
authorized by this document.

The present runner intentionally loads validation only and fixes this study's
50,000-user cardinality. It is not an approved final-test entry point. A later
test implementation must handle the actual warm/cold-user counts without
assuming validation counts, and pass the same metric/label/alignment checks.

Exact configuration: [engaged_validation.json](../configs/engaged_validation.json).
Counts, hashes, runtime and full numerical comparisons are in the
[evidence registry](../results/engaged_evidence.json) and
[results summary](../reports/engaged_validation.md). Private indexed targets/rankings
remain ignored under `results/private/engaged_validation/`.
