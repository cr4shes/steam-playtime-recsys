# Planned validation research

This is a prospective experimental protocol, not a record of completed runs.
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
settings. The planned timeout is 120 seconds; the memory ceiling is the smaller
of 4 GiB or half the available RAM measured immediately before launch.

Proceed to the first sweep only if both limits are met and a conservative 15-run
projection, including loading/preparation, is at most 30 minutes. Enforce the same
limits during the sweep. A sizing estimate does not guarantee every filter will
fit: record a breach and stop for a uniformly revised resource plan rather than
silently dropping runs or giving variants different search budgets.

## Equal filter-selection budgets

Fix alpha=0.5, power=1, c=60 minutes, lambda=15, epsilon=0.05 and batch size 256.
Compare filters {1,2,3} for each primary variant W0, W1, W2 and W3: exactly three
configurations per variant. Include W1_EPS as a separately labelled sensitivity arm
with the same three configurations, for 15 sweep runs in total. W1_CAL is omitted
because positive constant rescaling preserves Turbo-CF rankings. The sizing run
does not add a hyperparameter choice or justify favoring one variant.

Use validation NDCG@20 to select a filter, with the lower filter number breaking
an exact tie. Retain Recall@10/20, NDCG@10/20 and coverage for every run. Report
fixed-filter comparisons separately from each arm's validation-best filter.
W1 remains the original logarithmic baseline; W1_CAL remains a scale control.
Their numerical handling and the other weights are defined once in
[the protocol](EXPERIMENT_PROTOCOL.md).

Save complete configurations, source/input/mapping hashes, environment, durations,
memory observations and results. Keep private per-user outputs outside public
artifacts when they contain raw identifiers or lookup mappings. Stable-index
metric arrays may be committed as pseudonymous numerical evidence. Record failures
explicitly and preserve negative results. Aggregate
differences alone are not significance evidence.

The grid expansion and load-once/caching infrastructure are prepared. The sweep
CLI defaults to planning only and refuses `--execute` until per-configuration
timeout/memory enforcement is integrated. No full grid is launched in the
December 3 implementation task. A limited integration smoke checks output
alignment and group reporting; it is not a tuning study.

## Remaining research

After profiling and the bounded filter comparison: broader equal-budget
alpha/power search, batch-size/memory sensitivity, binary/log iALS baselines,
three-seed iALS checks, missing-duration sensitivity, game-popularity/playtime/
observed-count group analyses and paired per-user significance tests.

The proposal's fallback is an iALS weighting study if weighted Turbo-CF is
unstable; negative weighting results remain valid findings. Final test evaluation
requires a separately approved protocol with locked configurations. No test data
is used for development or model selection.
