# Planned validation research

This describes experimental scope; measured runs are recorded separately.
Proposal v5 remains the scientific specification. The student reports the
December 11 intermediate report submitted; that manuscript milestone is closed.
Its sources, PDF and historical evidence are preserved. The older Turbo-CF
planning sections below describe those earlier milestones.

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

## Second backbone: December 12--16 execution proposal

December 11 implements only a toy-tested direct iALS slice. The objective,
ownership/confidence semantics, optional train-mean scale sensitivity and numerical
settings are specified in [the protocol](EXPERIMENT_PROTOCOL.md). None of the
full-data choices below is a final protocol lock or authorization to open test data.

Completed evidence is preserved: MostPopular/ItemKNN reconciliation, 12 primary
Turbo-CF filter runs, exploratory paired ownership/RQ2 comparisons, W1_EPS and
W2_SHUF controls, matched alpha and lambda sensitivity, spectral/GLOBAL controls,
engaged/disjoint-target and mechanism analyses, and the report evidence/figures.
Measured records remain in the existing results and scientific summaries.

| Date/stage | Bounded work | Checkpoint before proceeding |
|---|---|---|
| Dec 12 — A correctness | Review independent augmented-least-squares updates, dense all-pair objective, W1 zeros/missingness, deterministic seeds, masking and alignment; compare one additional independent calculation | Resolve discrepancies before any real-data fitting; do not equate tests with external review |
| Dec 12 — B feasibility | Extend the existing benchmark worker to iALS; profile deterministic training-only subsets (about 1k then 5k users) at rank 16, two iterations, one thread; preserve catalog/policy and subset hashes | 120 s and 1792 MiB per trial, available-RAM preflight (limit <= half available); stop on breach; no unguarded fallback |
| Dec 13 — B/C | Estimate cost from actual row/edge counts and phase times; if feasible, one full-train W0 sizing run, then W0/W1 validation baselines | Full-data sizing still uses a fresh bounded process; toy timings are not extrapolated as Steam timings |
| Dec 14 — D | W2/W3 with exactly the same declared grid/budgets as W0/W1 | If cost requires reducing the grid, reduce it uniformly and record the reason before comparison |
| Dec 15 — E/F | Complete metrics and private aligned outputs; repeat selected configurations with seeds 1/2; fixed-setting confidence-scale control | No extra search for a losing arm; failures and objective traces remain recorded |
| Dec 16 — G | Compare fixed settings and equally selected settings across backbones; summarize negative findings, missingness and convergence limits | Draft final protocol choices for review; Dec 17 is a tentative review target, not permission for held-out access |

Proposed **ceiling**, conditional on profiling: rank {16,32}, regularization
{0.1,1}, beta {5,20}, ten fixed iterations, no confidence calibration, seed 0:
eight configurations per arm, 32 total. This grid is not launched today.
Select ownership validation NDCG@20; exact ties choose smaller rank, larger
regularization, then smaller beta. Report Recall@20, Coverage@20 and Tail Share@20
descriptively. Repeat each selected arm at seeds 1/2 (eight extra fits), reporting
all three seeds rather than choosing the best seed. This tentative budget must be
confirmed before execution; runtime may require a uniformly smaller budget.

The separate calibration sensitivity has four fixed-setting runs (one per W arm,
seed 0, rank 16, regularization 1, beta 20, ten iterations), compared with the
matching raw configurations. It adds no calibration search and does not redefine
the core schemes. Iteration diagnostics at 5/10 use saved objective traces;
do not select stopping by validation without declaring an additional equal budget.

Primary RQ1 remains ownership retrieval. RQ2 compares W3-W2 relevant-target recall
for n<30 observed training durations, with full-catalog ranking, exact shared
target denominators and coverage reported separately. Retain Recall/NDCG@10 as
available descriptive metrics. Median-engaged and disjoint targets remain
post-hoc exploratory; they cannot select the primary winner or define user types.

Feasibility estimates must include interpreter/dataframe overhead, factor rank,
per-row solve cost, objective evaluation and batch scoring. Subset per-iteration
rates may not scale linearly because row degrees, cache behavior and BLAS costs
change; report a range and a real full-train sizing observation before committing
to the campaign. Conditioned direct solves may require uniform parameter/budget
revision, not hidden jitter or arm-specific regularization. The present worker's
Turbo-CF-only restriction is an explicit remaining implementation prerequisite.

Cross-backbone interpretation separates objective, capacity, training iterations,
hyperparameter budgets, seeds, raw/calibrated confidence and target definition.
Do not infer that iALS or playtime weights must beat W0/Turbo-CF. Validation
selection and subsequent intervals are exploratory. Final scope still includes
protocol review, separately authorized single held-out evaluation, missing-duration
sensitivity, the December 23 demo and the final report; dates grant no data access.
