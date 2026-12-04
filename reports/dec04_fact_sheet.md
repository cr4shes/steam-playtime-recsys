# Intermediate-report research fact sheet

Project: Game-Relative Playtime Weighting for Steam Game Recommendation.
Intermediate-report deadline: December 11, 2026. The submitted Proposal v5
is unchanged. This is evidence for the report, not the finished manuscript.

## Evidence and dataset

Primary evidence: [controlled filter comparison](rq1_preliminary.md),
[saved-core paired analysis](../results/dec04_rq1_paired.json),
[matched experiments](../results/dec04_validation.json), and
[RQ2/sensitivity analysis](../results/dec04_analysis.json).

| Split | Users | Training-catalog items | Interactions |
|---|---:|---:|---:|
| Usable train | 149,377 | 2,473 | 3,608,947 |
| Validation | 50,000 | Same 2,473 candidates | 116,314 |

The released cut-off training files are joined using complete aligned user
lines. Training has 1,314,514 missing durations and 59,483 zero-minute edges.
Train/validation checks report zero duplicate pairs, pair overlap, negative
durations, nonfinite observed durations or blank identifiers. There are no
cold validation users; ten relevant targets on nine cold items remain misses.
Source-file names, exact byte sizes and SHA-256 hashes are saved in every
experiment registry. Only training and validation were opened.

## Models, weights and protocol

Turbo-CF constructs a degree-normalized item graph and applies polynomial
filters [1]. This project uses the verified CPU implementation with float64
graph arithmetic, sparse histories, batch scoring and an independent binary
ownership mask. It does not claim to reproduce the paper’s benchmark times.
Equations, pinned reference code and intentional differences are in the
[protocol](../docs/EXPERIMENT_PROTOCOL.md). MostPopular/ItemKNN are historical
diagnostic baselines; iALS was not started in this task.

| Weight | Definition and role |
|---|---|
| W0 | Binary ownership, primary baseline. |
| W1 | Original log(1+t/60), primary baseline; missing duration uses observed global training median. |
| W2 | Per-game observed-duration midrank percentile, epsilon=0.05; missing duration is neutral 0.525. |
| W3 | Local/global percentile shrinkage, lambda=15 and epsilon=0.05; missing duration is neutral. |
| W1_EPS | Separate max(W1,0.05) sensitivity. This also changes short positive durations below about 3.076 minutes. |
| W2_SHUF | Negative control: within each game permute observed-edge W2 weights, including observed zeros; missing weights stay fixed. |

All matched runs fix alpha=0.5, power=1, second-order filter 2P−P², batch=256
and K={10,20}. Ranking uses the full training catalog, masks all binary seen
items, and breaks ties by training-catalog order. Every arm uses identical
input/mapping/cohort/target hashes. All preprocessing is training-derived.

Recall/NDCG are macro averages over the same 50,000 warm validation users.
Relevance is binary held-out interaction ownership. W1 has 3,549,464 nonzero
graph edges, 38 zero-weight users and nine zero-weight items; mappings and
masking still retain all ownership. W0/W2/W3 retain all 3,608,947 edges.

## Overall validation metrics

| Arm | Recall@20 | NDCG@20 | Coverage@20 | Tail Share@20 | Wall seconds |
|---|---:|---:|---:|---:|---:|
| W0 | 0.720465 | 0.514147 | 0.615042 | 0.002808 | 32.738 |
| W1 | 0.684289 | 0.471099 | 0.669632 | 0.003652 | 34.094 |
| W2 | 0.719309 | 0.508472 | 0.692681 | 0.003620 | 33.872 |
| W3 | 0.719156 | 0.508310 | 0.681359 | 0.003399 | 33.647 |
| W1_EPS | 0.686240 | 0.472344 | 0.661949 | 0.003609 | 32.126 |
| W2_SHUF seed 0 | 0.718089 | 0.510462 | 0.668823 | 0.003304 | 36.222 |
| W2_SHUF seed 1 | 0.718673 | 0.510891 | 0.675293 | 0.003361 | 33.984 |
| W2_SHUF seed 2 | 0.717623 | 0.509862 | 0.676102 | 0.003277 | 35.063 |

The original four arms exactly reproduce all saved per-user Recall/NDCG
values, not only their aggregate means. Each run uses the same 120-second /
1792 MiB guard. Runtime is one local observation per configuration.

## Exploratory paired RQ1 comparisons

All inference is exploratory: second-order was selected using this same
validation set. Selection can bias performance evaluation [4]; these results
do not establish confirmatory significance or unseen-test performance.

Differences are A−B. Bootstrap: 10,000 paired user resamples, PCG64 seed
20261204, batch=16, percentile 95% intervals, linear quantiles. The same users
are drawn jointly within each pair. Models/preprocessing/filter selection
are held fixed, not repeated inside the bootstrap [2]. Intervals are pointwise.

Wilcoxon: two-sided asymptotic signed-rank test, zero_method=wilcox (zeros
excluded), no continuity correction, average tied ranks. Differences are
rounded to 12 decimals only for ranks; raw means, sign counts and bootstrap
values are unrounded. Ties/zeros affect the null distribution [3]. Its
symmetry/shift hypothesis is distinct from a mean-difference hypothesis.
Holm correction covers all six pairs × two metrics. A printed underflow is
not an exact p=0: finite log10(p) and z statistics are retained in JSON.

Effects: paired Cohen dz = mean(delta)/sample SD(delta), ddof=1;
signed rank-biserial = (W+−W−)/(W++W−), excluding rounded zeros.

| A−B | Metric | Mean difference | Bootstrap 95% CI | Improved / worsened / tied | dz | Rank-biserial | Wilcoxon p | Holm p |
|---|---|---:|---|---|---:|---:|---:|---:|
| W1−W0 | ndcg@20 | -0.043048 | [-0.044968, -0.041127] | 10,625 / 17,159 / 22,216 | -0.1980 | -0.3016 | underflow | underflow |
| W1−W0 | recall@20 | -0.036176 | [-0.038262, -0.034070] | 1,848 / 5,825 / 42,327 | -0.1538 | -0.4942 | 5.91e-310 | 4.14e-309 |
| W2−W0 | ndcg@20 | -0.005676 | [-0.006870, -0.004497] | 10,303 / 9,990 / 29,707 | -0.0418 | -0.0357 | 1.05e-05 | 4.19e-05 |
| W2−W0 | recall@20 | -0.001156 | [-0.002566, 0.000223] | 1,934 / 1,834 / 46,232 | -0.0074 | -0.0234 | 0.213 | 0.257 |
| W3−W0 | ndcg@20 | -0.005837 | [-0.007033, -0.004668] | 10,296 / 10,012 / 29,692 | -0.0430 | -0.0378 | 3.14e-06 | 1.57e-05 |
| W3−W0 | recall@20 | -0.001309 | [-0.002708, 0.000069] | 1,922 / 1,847 / 46,231 | -0.0083 | -0.0285 | 0.128 | 0.257 |
| W2−W1 | ndcg@20 | 0.037372 | [0.035773, 0.038986] | 16,670 / 9,279 / 24,051 | 0.2040 | 0.3444 | underflow | underflow |
| W2−W1 | recall@20 | 0.035020 | [0.033158, 0.036837] | 5,575 / 1,405 / 43,020 | 0.1658 | 0.5701 | underflow | underflow |
| W3−W1 | ndcg@20 | 0.037211 | [0.035607, 0.038820] | 16,656 / 9,275 / 24,069 | 0.2036 | 0.3442 | underflow | underflow |
| W3−W1 | recall@20 | 0.034867 | [0.032998, 0.036662] | 5,553 / 1,399 / 43,048 | 0.1654 | 0.5703 | underflow | underflow |
| W3−W2 | ndcg@20 | -0.000162 | [-0.000264, -0.000061] | 391 / 655 / 48,954 | -0.0140 | -0.2424 | 1.12e-11 | 6.72e-11 |
| W3−W2 | recall@20 | -0.000153 | [-0.000334, 0.000022] | 22 / 52 / 49,926 | -0.0076 | -0.3294 | 0.0136 | 0.0409 |

W2/W3 have lower mean NDCG than W0 here, despite slightly more users with
positive than negative changes; change magnitudes also matter. Their mean
Recall intervals versus W0 cross zero. W3−W2 NDCG is about −0.000162, with
48,954 users tied. Its small magnitude must be distinguished from a small
signed-rank p-value. Recall’s bootstrap interval can cross zero while a
signed-rank test reports a small p-value because the estimands differ.

## RQ2: observed-duration sparsity

Group n counts observed training durations, including zero and excluding
missing. Groups partition the training catalog; candidates are never restricted
to a group. Relevant targets are interactions, not unique items.

| Group | Catalog items | Relevant target interactions | Unique relevant items | Users with targets |
|---|---:|---:|---:|---:|
| n_lt_30 | 599 | 516 | 273 | 454 |
| n_30_99 | 530 | 2395 | 485 | 1627 |
| n_ge_100 | 1344 | 113393 | 1343 | 49652 |

| Group | Arm | Hits@20 | Relevant-item Recall@20 | Group coverage@20 |
|---|---|---:|---:|---:|
| n_lt_30 | W0 | 59 | 0.114341 | 0.485810 |
| n_lt_30 | W2 | 59 | 0.114341 | 0.584307 |
| n_lt_30 | W3 | 54 | 0.104651 | 0.555927 |
| n_30_99 | W0 | 412 | 0.172025 | 0.513208 |
| n_30_99 | W2 | 417 | 0.174113 | 0.583019 |
| n_30_99 | W3 | 407 | 0.169937 | 0.564151 |
| n_ge_100 | W0 | 62014 | 0.546894 | 0.712798 |
| n_ge_100 | W2 | 62074 | 0.547424 | 0.784226 |
| n_ge_100 | W3 | 62058 | 0.547282 | 0.783482 |

Paired micro-recall differences resample entire user clusters, including
zero-target users among all 50,000 users. All targets of a drawn user stay
together. Each replicate divides the paired hit-total difference by the
shared resampled target denominator. Targets are not treated as independent.
Bootstrap settings match RQ1; zero-denominator replicates are excluded and
counted (JSON). These are exploratory pointwise intervals, not simultaneous
group confidence bands. Ten cold targets are ungrouped misses. The lowest
band contains only 516 targets; observed-duration counts also reflect
missingness, so these bands are not equivalent to popularity terciles.

| Group | A−B | Delta micro Recall@20 | User-clustered 95% CI | Target improved / worsened / tied |
|---|---|---:|---|---|
| n_lt_30 | W2−W0 | 0.000000 | [-0.011858, 0.011928] | 5 / 5 / 506 |
| n_lt_30 | W3−W0 | -0.009690 | [-0.020080, 0.000000] | 1 / 6 / 509 |
| n_lt_30 | W3−W2 | -0.009690 | [-0.019048, -0.001969] | 0 / 5 / 511 |
| n_30_99 | W2−W0 | 0.002088 | [-0.005728, 0.009988] | 42 / 37 / 2316 |
| n_30_99 | W3−W0 | -0.002088 | [-0.009662, 0.005616] | 35 / 40 / 2320 |
| n_30_99 | W3−W2 | -0.004175 | [-0.007215, -0.001630] | 1 / 11 / 2383 |
| n_ge_100 | W2−W0 | 0.000529 | [-0.000643, 0.001699] | 2307 / 2247 / 108839 |
| n_ge_100 | W3−W0 | 0.000388 | [-0.000794, 0.001562] | 2303 / 2259 / 108831 |
| n_ge_100 | W3−W2 | -0.000141 | [-0.000281, -0.000009] | 26 / 42 / 113325 |

## W2_SHUF negative control and W1_EPS sensitivity

| Seed | Eligible observed edges | Actually changed edges | Changed games | Multisets preserved |
|---|---:|---:|---:|---|
| 0 | 2294433 | 2274355 | 2371 | True |
| 1 | 2294433 | 2274331 | 2375 | True |
| 2 | 2294433 | 2274600 | 2365 | True |

The shuffle uses first-occurrence game order and original within-game row
order with NumPy PCG64. Identical/single eligible weights can remain unchanged.
Every per-game observed multiset is verified; 1,314,514 missing-duration weights
stay fixed. Binary ownership edges, catalog, splits, users and masks remain
unchanged. Before/after weight-byte hashes and seed diagnostics are saved.
This is a negative control, not a proposed recommendation method or a formal
permutation test. Three seeds cannot establish that playtime is useless or
harmful. No independent-preview metric was used as a local measurement.

| Separate sensitivity | Mean delta versus original W1 | Paired user 95% CI |
|---|---:|---|
| W1_EPS ndcg@20 | 0.001244 | [0.001028, 0.001476] |
| W1_EPS recall@20 | 0.001951 | [0.001600, 0.002334] |

Original W1 is retained. The floor affects zero durations and positive
durations below the floor; it is not an ownership-only repair.

## Coverage, tail share and relevant-item recall are distinct

Coverage@20 = unique recommended catalog items / 2,473. Tail Share@20 =
recommendation slots occupied by tail items / all actual unmasked top-20
recommendation slots. Tail means the least-popular ceil(2473/3)=825 items
by binary training ownership count, with catalog order breaking boundary ties.
The proposal specifies share from tail games without a cutoff; this tercile
operationalization was explicitly approved. It is distinct from duration-count
groups. Group recall = relevant targets hit / relevant target interactions
in that group. Increased coverage alone proves neither better tail recovery
nor greater satisfaction.

## Artifact integrity, limitations and remaining questions

Per-user and per-target artifacts are Git-ignored under results/private/dec04.
Public records contain hashes/references; indices are internal, without raw
Steam user IDs or raw-ID lookup tables. A merged private RQ2 file stores the
same evaluation-user index, target-item index, group and W0/W2/W3 hits.
Its target identity and each arm’s exact denominators/hits are checked.

Software verification: 189 tests pass in the editable environment (16.30 s)
and the non-editable installed package with source-path injection disabled
(22.31 s). Dependency checks and Git-visible identifier/path/credential scans
pass. All 57 protected historical artifacts, HEAD and index remain unchanged.
No required input/artifact is missing. Expected missing durations retain
the declared policy; no zero-duration or cold target was silently dropped.

Inferences condition on one split, fixed models and training-derived statistics;
user-cluster resampling assumes users independent conditional on this catalog.
It does not model shared-item dependence, training uncertainty or filter selection.
The task recovers held-out ownership, not satisfaction or future playtime.
Open questions: do effects persist after a locked final protocol; does shrinkage
help sparse groups at other predeclared settings; what mechanism explains the
permutation control; how does missing-duration policy affect conclusions?
No alpha sweep, iALS or real test evaluation was performed.

## Methodological sources

1. Park, Shin and Shin (SIGIR 2024), [Turbo-CF](https://arxiv.org/abs/2404.14243).
2. Efron (1979), [Bootstrap Methods: Another Look at the Jackknife](https://doi.org/10.1214/aos/1176344552).
3. [SciPy Wilcoxon documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.wilcoxon.html), including zero handling and tied differences.
4. Cawley and Talbot (2010), [On Over-fitting in Model Selection and Subsequent Selection Bias in Performance Evaluation](https://jmlr.org/papers/v11/cawley10a.html).
5. [Submitted scientific specification](../docs/proposal_v5_submitted.pdf) and [data contract](../docs/DATA_CONTRACT.md).
