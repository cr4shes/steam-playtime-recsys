# Planned validation research

This describes experimental scope; measured runs are recorded separately.
Proposal v5 remains the scientific specification. The intermediate report has
been rescheduled to December 11, 2026.

## Profile before searching

Use the existing Turbo-CF implementation and validation runner. Freeze input,
source and configuration hashes, mapping order, binary ownership masking,
training-only preprocessing and the 50,000-user validation cohort.

Benchmark one configuration in a fresh process without concurrent experiments:
W3, alpha=0.5, power=1, filter=3, lambda=15, epsilon=0.05, c=60 minutes,
batch size 256 and K={10,20}. The cubic filter exercises polynomial graph
construction and weighted preprocessing. Profiling adds observation around the
existing runner rather than a second implementation.

Record end-to-end wall time, load/preparation/fit/scoring times, absolute OS peak
working set, sampled private memory, CPU/RAM details and numerical-library thread
settings. The Day 3 timeout is 120 seconds and fixed memory ceiling is 1792 MiB.
Refuse a launch if this exceeds half the available RAM immediately before it.

Proceed to the first sweep only if both limits are met and a conservative 15-run
projection, including loading/preparation, is at most 30 minutes. Enforce the same
limits during the sweep. A sizing estimate does not guarantee every filter will
fit: record a breach and stop for a uniformly revised resource plan rather than
silently dropping runs or giving variants different search budgets.

## Equal filter-selection budgets

Fix alpha=0.5, power=1, c=60 minutes, lambda=15, epsilon=0.05 and batch size 256.
Compare filters {1,2,3} for each primary variant W0, W1, W2 and W3: exactly three
configurations per variant, for 12 primary runs in total. W1_EPS remains a separate
sensitivity experiment, outside the primary comparison. W1_CAL is omitted
because positive constant rescaling preserves Turbo-CF rankings. The sizing run
does not add a hyperparameter choice or justify favoring one variant.

Use validation NDCG@20 to select a filter, with the lower filter number breaking
an exact tie. Retain Recall@10/20, NDCG@10/20 and coverage for every run. Report
fixed-filter comparisons separately from each arm's validation-best filter.
W1 remains the original logarithmic baseline; W1_CAL remains a scale control.
Their numerical handling and the other weights are defined once in
[the protocol](EXPERIMENT_PROTOCOL.md).

Save complete configurations, source/input/mapping hashes, environment, durations,
memory observations and results. Keep all new per-user outputs untracked,
including stable-index metric arrays; public registries retain artifact references
and hashes. Historical committed results are preserved. Record failures
explicitly and preserve negative results. Aggregate
differences alone are not significance evidence.

The sweep CLI defaults to planning only. Execution is limited to one alpha/power
choice and all three filters, through isolated benchmark subprocesses with per-run
timeout/memory checks. The Day 3 primary configuration is
`../configs/day3_primary_sweep.json`. No broad grid or iALS work is part of this
comparison. A failure stops subsequent runs and preserves completed records.

## Remaining research

The early December 5 bounded sensitivity milestone is recorded in
[the scientific summary](../reports/early_dec05_sensitivity.md): matched alpha
{0.3,0.5,0.7} and separate lambda {0,3.75,15,60} at alpha=0.5. All new runs were
executed December 4; exact prior results were reused after checks. The report
draft includes the negative outcomes and retains validation-only limitations.

After profiling and the bounded filter comparison: broader equal-budget
alpha/power search, batch-size/memory sensitivity, binary/log iALS baselines,
three-seed iALS checks, missing-duration sensitivity, game-popularity/playtime/
observed-count group analyses and paired per-user significance tests.

The proposal's fallback is an iALS weighting study if weighted Turbo-CF is
unstable; negative weighting results remain valid findings. Final test evaluation
requires a separately approved protocol with locked configurations. No test data
is used for development or model selection.
