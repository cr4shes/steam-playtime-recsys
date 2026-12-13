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
ownership/confidence semantics, primary train-mean confidence scaling and numerical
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
| Dec 12 — B feasibility | Verify training-only worker on tiny fixture; then at most one full-train W0 profile: rank16, regularization1, beta20, two iterations, seed0, mean_observed, one thread | 120 s and 1792 MiB, budget <=half available RAM; stop on breach/numerical failure; propose a smaller subset if refused, without automatically running it |
| Dec 13 — B/C | Review the training-only resource/objective evidence; implement/review guarded validation before any W0/W1 validation baselines | If full-train profile fails, first approve a smaller bounded training subset or a revised uniform resource plan; no bypass |
| Dec 14 — D | W2/W3 with exactly the same declared grid/budgets as W0/W1 | If cost requires reducing the grid, reduce it uniformly and record the reason before comparison |
| Dec 15 — E/F | Complete metrics and private aligned outputs; repeat selected configurations with seeds 1/2; fixed-setting confidence-scale control | No extra search for a losing arm; failures and objective traces remain recorded |
| Dec 16 — G | Compare fixed settings and equally selected settings across backbones; summarize negative findings, missingness and convergence limits | Draft final protocol choices for review; Dec 17 is a tentative review target, not permission for held-out access |

Proposed **ceiling**, conditional on profiling: rank {16,32}, regularization
{0.1,1}, beta {5,20}, ten fixed iterations, mean_observed confidence calibration, seed 0:
eight configurations per arm, 32 total. This grid is not launched today.
Select ownership validation NDCG@20; exact ties choose smaller rank, larger
regularization, then smaller beta. Report Recall@20, Coverage@20 and Tail Share@20
descriptively. Repeat each selected arm at seeds 1/2 (eight extra fits), reporting
all three seeds rather than choosing the best seed. This tentative budget must be
confirmed before execution; runtime may require a uniformly smaller budget.

The separate uncalibrated sensitivity has four fixed-setting runs (one per W arm,
seed 0, rank 16, regularization 1, beta 20, ten iterations), compared with the
matching primary mean_observed configurations. It uses none, adds no calibration search and does not redefine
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
guarded real-data validation path remains an explicit implementation prerequisite;
the training-only profile does not authorize loading validation records.

Cross-backbone interpretation separates objective, capacity, training iterations,
hyperparameter budgets, seeds, raw/calibrated confidence and target definition.
Do not infer that iALS or playtime weights must beat W0/Turbo-CF. Validation
selection and subsequent intervals are exploratory. Final scope still includes
protocol review, separately authorized single held-out evaluation, missing-duration
sensitivity, the December 23 demo and the final report; dates grant no data access.

## December 12 training-only feasibility evidence

December 12 is the milestone label. The policy record was created December 11
at 14:06:32 UTC; the profile's actual created_utc is
`2026-12-11T14:08:17.585566+00:00`. Neither timestamp nor the original pre-profile
record is rewritten by this clarification.

The single full-training W0 profile is recorded in
`results/ials_training_profile_dec12.json`: rank16, regularization1, beta20,
two iterations, seed0, mean_observed, single-thread environment. Its 149,377
users, 2,473 items and 3,608,947 ownership edges reproduce the training inputs.
The resource gate passed: 29.0753 s parent wall; 7.6047 s training load/integrity,
0.7278 s matrix preparation, 17.3523 s fit (including 6.5585 s objective diagnostics).
Peak working set was 688.7148 MiB; peak private committed 747.3359 MiB, both
below 1792 MiB. Training objective decreased from 75,788,219.10 through
29,320,940.43 to 17,876,458.45. This establishes feasibility for this two-iteration
W0 training configuration, not convergence, validation accuracy or a larger grid.
No validation/test records or evaluator were used. Exact values, hashes,
hardware/thread settings and phase definitions remain in the source JSON.

December 13 gate: independently review this profile and the guard; then implement
and review a guarded iALS validation worker before any real validation scoring.
The first proposed validation smoke keeps this exact W0 configuration, full
training catalog, binary mask and batch256 under the same 120 s /1792 MiB limits.
It requires a new explicit authorization; no campaign is started by this plan.
Ten-iteration cost and other weight arms remain unmeasured. On a breach, stop
and revise the uniformly applied plan rather than relaxing one arm's limits.
This first validation smoke is a feasibility check, excluded from model selection.
If two iterations enter the comparison grid, every W arm must receive the same
choice and selection budget; a favorable W0 smoke score cannot select the protocol.

## Guarded-validation implementation — synthetic verification only

The existing benchmark supervisor now has explicit, mutually exclusive iALS
validation mode with purpose/PID/supervisor/config/limit/preflight-bound approval.
Training approval cannot authorize it. A single-use scoped capability enters
the existing run_validation path; there is no public boolean bypass or second
loader/evaluator. The unguarded fixture-only exemption remains unchanged.

The authorized worker loads only the existing train/validation files, calls
the existing full-catalog evaluator and sidecar writer, and records actual scoring,
evaluation and artifact-writing time. Keep binary masking, stable ties, cold-item
misses, private user alignment, primary ownership and the predeclared confidence
policy. Test missing/wrong-purpose approval, config/PID mismatch, failure,
termination and actual file opens before authorizing a real validation smoke.
The complete isolated synthetic path was checked on 3 training users, 5 items,
6 owned edges and 2 validation users: Recall@20=1, NDCG@20=.75, coverage=.8 and
Tail Share@20=1/3. These are fixture plumbing checks, not Steam recommendation
results. The passing 120 s/1792 MiB gate does not establish Steam feasibility;
no real training or validation run is part of this implementation milestone.

Cost estimates below use only `results/ials_training_profile_dec12.json`, especially
benchmark.phase_seconds and resource_gate.parent_wall_seconds. They are arithmetic
projections from one W0/rank16/two-iteration training profile, not new measurements:

| Component | Evidence or conditional projection |
|---|---|
| Loading/preparation/non-fit overhead | Parent minus fit = 11.72 s; this includes the measured 7.60 s training load/integrity and 0.73 s preparation. Validation loading/mapping is additional and unmeasured. |
| One user+item update pass | (user_updates+item_updates)/2 = 5.298 s in the saved configuration. |
| One objective pass | objective_diagnostics/3 = 2.186 s, including the initial pass. |
| Rank16, ten iterations | 29.0753 + 8*(5.298+2.186) = about 88.95 s before additional validation/scoring. About 31.05 s of the 120 s budget would remain, with substantial extrapolation uncertainty. |
| Increasing rank16 to rank32 | Update matrix work contains rank-squared and rank-cubed terms: those terms grow 4x/8x, not a measured 4x/8x end-to-end slowdown. Python overhead, cache behavior and conditioning prevent a reliable wall-time prediction. Do not assume rank32 fits. |
| Full-catalog scoring | 50,000*2,473*16 is about 1.98 billion multiply-accumulates at rank16, plus masking, stable ranking and metrics. Elapsed scoring time is unmeasured. |
| Scoring memory | A 256-by-2,473 float64 batch is 4.83 MiB; the evaluator's score copy can add another batch, plus truth/mapping/output structures. This is not peak process memory. |

Keep 120 s/1792 MiB and available-RAM preflight. Sampled memory monitoring is a
safeguard, not an OS allocation quota. Do not increase limits or choose rank,
iterations or policy from exploratory scores. Next gate: independent review,
then review the implemented mode; only a separate authorization may launch one
fixed-setting W0 validation smoke, excluded from selection. An observed timeout
would stop work and require review of a uniformly applied plan. The full W0--W3
campaign, other ranks and ten-iteration feasibility remain unexecuted.

The future single smoke is prepared in configs/ials_validation_smoke.json:
W0/rank16/regularization1/beta20/two iterations/seed0/mean_observed, full catalog,
batch256, private aligned metrics, unchanged 120 s/1792 MiB and one-thread setup.
It remains excluded from selection and has not been executed. Before a campaign,
use measured real end-to-end loading, scoring, writing and fit times to review
one identical resource budget and one common parameter grid for every W0--W3 arm.
The earlier eight-configuration-per-arm grid is an unapproved ceiling, not a
feasibility-verified commitment. Retain all failures and do not select a smaller
rank, iteration budget or confidence policy from exploratory accuracy results.

## December 23 read-only demo scope (not implemented)

Cache W0 versus W2 top-10 recommendations for fixed Turbo-CF second-order,
alpha=0.5, power=1, original weights/epsilon0.05 and independent ownership masking.
No live fitting, tuning or test access. Preserve source/data/config/cache hashes.

Predeclare three anonymous warm validation users without looking at hits:
compute training ownership-history lengths and their 25th/50th/75th percentiles
over all training users (linear quantiles). For each percentile choose the warm
validation user nearest that training-only length, without replacement; ties use
ascending training-row order. Labels are Demo A/B/C; raw user IDs and row lookup
tables remain private. Do not pick users for favorable recommendation outcomes.

Display rank, ten cached game identifiers, ownership-validation hit indicators and
concise training-derived context (history-length band and item median playtime).
Use game titles only after verifying an item-name mapping; otherwise stable item
IDs. Keep user-level caches in ignored private storage; public aggregate evidence
and demo examples have different purposes. Three examples do not establish model
superiority. The demo itself is deferred.
