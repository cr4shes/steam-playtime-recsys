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

Earlier proposed **ceiling**, conditional on profiling (superseded by the
December 14 proposal below): rank {16,32}, regularization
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
research-campaign eligibility guard remains an explicit implementation prerequisite;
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

Historical cost estimates below use only `results/ials_training_profile_dec12.json`, especially
benchmark.phase_seconds and resource_gate.parent_wall_seconds. They are arithmetic
projections from one W0/rank16/two-iteration training profile, not new measurements.
Validation/scoring was unmeasured when this table was written; the December 14
section below now supplies that measurement and updated projections:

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

The subsequently authorized single smoke used configs/ials_validation_smoke.json:
W0/rank16/regularization1/beta20/two iterations/seed0/mean_observed, full catalog,
batch256, private aligned metrics, unchanged 120 s/1792 MiB and one-thread setup.
It completed on December 14, 2026 in results/ials_validation_smoke_W0.json and
remains excluded from selection. Before a campaign,
use measured real end-to-end loading, scoring, writing and fit times to review
one identical resource budget and one common parameter grid for every W0--W3 arm.
The earlier eight-configuration-per-arm grid is an unapproved ceiling, not a
feasibility-verified commitment. Retain all failures and do not select a smaller
rank, iteration budget or confidence policy from exploratory accuracy results.

## December 14 equal-budget iALS design — PROPOSED

**Not approved or executed.** The original dated schedule above records earlier
intent, not completed daily experiments. The current next step is review of this
design and a separately authorized resource checkpoint, not a campaign launch.
The two-iteration smoke is valid feasibility evidence and is never a selectable
candidate. Only its timing/memory/configuration evidence informed this proposal;
its NDCG/Recall values were not used to choose parameters.

### Exact candidate manifest and selection

[configs/ials_equal_budget_proposed.json](../configs/ials_equal_budget_proposed.json)
is the exact machine-readable design: status=PROPOSED, execution_authorized=false.
It deliberately has primary_candidates instead of a top-level runs list; existing
validation/benchmark configuration checks reject it before dataset access. It
must not be passed to an experiment command or treated as execution approval.

| Arm | Factors | Regularization | Beta | Fixed iterations | Search seed | Calibration | Eligible candidates if later approved |
|---|---:|---|---|---:|---:|---|---:|
| W0 | 16 | 0.1, 1.0 | 5, 20 | 10 | 0 | mean_observed | 4 |
| W1 | 16 | 0.1, 1.0 | 5, 20 | 10 | 0 | mean_observed | 4 |
| W2 | 16 | 0.1, 1.0 | 5, 20 | 10 | 0 | mean_observed | 4 |
| W3 | 16 | 0.1, 1.0 | 5, 20 | 10 | 0 | mean_observed | 4 |

All 16 rows explicitly declare tolerance=null, weight_scale=1, c_minutes=60,
lambda=15 and epsilon=0.05. This removes rank32 from the earlier ceiling for
resource reasons; ten iterations is a fixed budget, not demonstrated convergence.
The order interleaves W0/W1/W2/W3 inside each regularization/beta block.

Select within each arm by maximum **unrounded ownership validation NDCG@20**;
exact ties retain smaller rank, larger regularization, then smaller beta. Rank
is fixed here. Ranking score ties retain stable training-catalog order. Recall,
coverage, Tail Share and RQ2 cannot break configuration ties opportunistically.

Keep identical train/validation hashes, training maps, 50,000-user warm cohort,
full 2,473-item training catalog, independent binary ownership masking, cold-item
misses and K=10/20, batch256. All duration statistics and mean_owned confidence
factors are training-only, including owned zero-weight edges. Keep original W1
and missing-duration handling; no W1_CAL or implicit weight rescaling. Equal
mean excess confidence does not equalize distributions or identify causality.
RQ2 remains a separate W3-W2 relevant-target recall comparison on training-derived
groups; reconcile the sparse denominator (516 targets, 273 distinct relevant
games) and retain full-catalog ranking. Report all four parameter-matched W3-W2
cells descriptively; do not select a cell by sparse recall. Ownership-selected
arms may have different regularization/beta, so a comparison of those winners
does not isolate shrinkage. Post-hoc engaged/disjoint-target analyses
remain exploratory and cannot select the ownership winner.

The **16 primary runs** exclude one proposed feasibility checkpoint. A separate
fixed-setting none sensitivity adds four runs only if approved: all four arms at
rank16/regularization1/beta20/ten iterations/seed0, with no sensitivity grid or
primary winner selection. Later seeds1/2 repeat each seed0-selected primary
configuration (eight additional runs only if approved). Thus the primary proposal
is 16; checkpoint plus primary is 17; all conditional extensions would total 29.
Neither the two-iteration smoke nor a future checkpoint may be reused as a
selection-eligible primary result, even when parameters otherwise match.

### Measured costs and conditional ten-iteration projection

Sources are the committed results/ials_validation_smoke_W0.json and
results/ials_training_profile_dec12.json. The design manifest records their Git
blob SHA-256 values, avoiding checkout line-ending ambiguity. Relevant fields are
benchmark.resource_gate, benchmark.phase_seconds and runs[0].timings_seconds.
No ranking metric is used in the arithmetic below.

| Quantity | Evidence | Status |
|---|---:|---|
| Two-iteration parent / worker wall time | 39.192622 / 36.172760 s | measured W0 validation smoke |
| Load/check/binary matrix | 8.525842 s | measured |
| Weight/matrix preparation | 0.355805 s | measured W0 only; W1-W3 unmeasured |
| Fit | 13.074381 s | measured two iterations |
| User / item updates | 6.920508 / 0.928606 s | measured total over two iterations |
| Objective diagnostics | 5.033478 s | measured initial plus two post-update passes |
| Scoring / evaluation excluding scoring | 0.215160 / 12.942929 s | measured full validation |
| Initial aggregate/sidecar writing | 0.355388 s | measured; final metadata update excluded |
| Peak working set / private commit | 692.10 / 750.46 MiB | measured W0 two iterations |
| Available RAM at supervisor preflight | 20.919 GiB | measured launch condition, not a future guarantee |

For the same rank/configuration, estimate one additional iteration by
u=(user_updates+item_updates)/2 and o=objective_diagnostics/3. This gives
u=3.924557 s and o=1.677826 s. Retaining the measured parent overhead:
T10=39.192622+8*(u+o)=**84.011685 s**. Replacing u/o with the earlier, slower
training-profile rates gives **99.062525 s**. These are two conditional point
projections, not a confidence interval or an observed runtime range. The older
88.95 s estimate covered training-only execution and omitted validation cost;
it is not an independent ten-iteration validation measurement.

If all arms took the projected W0 cost, 16 sequential primary fits would take
about 22.4-26.4 minutes. This is conditional arithmetic, not a campaign forecast
validated on W1-W3. Sixteen 120 s worker budgets sum to 32 minutes; preflight,
orchestration, checks and termination overhead are additional, and any failure
stops the incomplete campaign. Memory peaks are per run, not summed over 16 fits.

The projections leave about 36.0 or 20.9 s below the 120 s cap. They assume fixed
load/evaluation/output overhead and representative iteration rates. BLAS/cache,
system load, confidence distributions and numerical behavior can change costs.
W1 needs training-median/log preparation; W2 needs within-item percentiles; W3
also needs global percentiles/shrinkage. None has a measured preparation/peak
profile here. One W0 smoke does not certify all 16 candidates.

At rank16 the measured factor storage is 19,436,800 bytes (18.54 MiB), independent
of iteration count. A float64 256-by-2,473 score batch is 4.83 MiB. Ten iterations
do not require five copies of the factor state; nevertheless future transient
allocations and W1-W3 preprocessing peaks remain unmeasured. Observed W0 private
commit headroom is 1,041.54 MiB below 1,792 MiB, not a guaranteed reserve. Avoid a
dense user-item confidence matrix. Keep one worker and thread environment 1/1/1.

### Predeclared ten-iteration feasibility checkpoint — completed December 14

The predeclared checkpoint was exactly **one W3** feasibility run at rank16, regularization1, beta20,
ten fixed iterations, seed0, mean_observed, unchanged weights, K=10/20, batch256,
item_groups=true and private aligned metrics. The manifest contains its exact
candidate. W3 was chosen before scores because its code includes the additional
local/global percentile and shrinkage preparation; it is not proven to be the
worst runtime or memory case. The existing ials_validation purpose supervised
that excluded fit after separate explicit authorization. Its committed record is
[results/ials_W3_ten_iteration_feasibility.json](../results/ials_W3_ten_iteration_feasibility.json).
The hard guard passed; parent wall time 102.2308988 s exceeded the original 100 s
readiness target. **Readiness remains NO-GO**; selection_eligible=false. The original
thresholds below and manifest remain unchanged. No rerun is authorized.
The [December 15 decision record](IALS_CAMPAIGN_DECISION.md) compares prospective
resource alternatives and specifies the future campaign capability/tests.

The original checkpoint rules required an unused aggregate/private destination,
reviewed committed config/code,
matching four input hashes/maps/cohort/policies, successful RAM preflight
(>=3.5 GiB required, >=5 GiB preferred), 120 s/1792 MiB, one isolated worker and
no automatic retry. They required completed/validation_result_valid=true,
selection_eligible=false, all ten iterations, finite non-increasing objectives
within the existing numerical tolerance, and verified private artifact hashes.
Do not use its ranking metrics to revise the grid.

The original checkpoint's approved readiness rule additionally required parent
wall time <=100 s and both peak memory counters <=1,433.6 MiB (80% of the unchanged
hard limit). That rule was applied and the time condition failed. It has not been
relaxed or replaced for this historical run. A hard failure or a headroom miss
holds the campaign for review; do not launch
another checkpoint, lower one arm's settings or increase limits automatically.
Even a pass needs independent review and campaign authorization; every future
candidate still gets its own fixed guard and the first failure stops the campaign.

### Research-campaign capability — synthetic implementation, December 16

The December 14 design required a distinct approved-manifest-bound research
purpose. The implementation now exists, with synthetic-only acceptance testing.
The authoritative narrowed design,
resource alternatives, source review units and synthetic acceptance tests are now
in [IALS_CAMPAIGN_DECISION.md](IALS_CAMPAIGN_DECISION.md). Legacy benchmark purposes
remain feasibility-only, capped at 120 s/1792 MiB, with selection_eligible=false.
The new research purpose alone uses 150/120 s and 1792/1433.6 MiB, bound to a
separate approved manifest plus explicit pinned private execution scope. The
Turbo-CF sweep's 15-member boundary and 4096-MiB
helper default cannot be used for an unchecked 16-member iALS campaign.

The policy is accepted for implementation/testing only. No real approved manifest,
live execution scope or real campaign is created. It does not retroactively change
W3 readiness or approve a grid, rerun or held-out access. Next gate: independent
code review, freeze exact reviewed source/config/data/environment identities, then
separate approval and execution authorization. Preserve the 16 proposed candidates,
confidence policy and primary selection/tie rules throughout that review.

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

### December 19 G1 implementation for the December 30 presentation

The December 23 date above records the original plan. The current presentation
date is December 30. Only G1 is implemented and synthetically tested: no real
users have been selected, and no cached demo/scoring stage is executed.

`gamerel.demo.select_demo_users(history_lengths, warm_user_mask)` is a pure
function. Its first argument is a one-dimensional nonnegative integer vector of
binary training-ownership counts over **all** training users, in the existing
first-occurrence training-row order. The second is an independently supplied
Boolean mask in exactly that order: training users present in validation, using
membership only. An integer index vector is deliberately not accepted as a mask.
Future preparation must count independent binary ownership edges, including
owned zero-minute and missing-duration interactions; weighted nonzeros are not
history lengths. G1 does not implement a data loader or derive this membership.

For q={0.25,0.5,0.75}, linear quantiles interpolate sorted training lengths at
(N-1)q. Process thresholds in that order; choose the remaining warm row minimizing
(absolute distance to threshold, training row), remove it, and label A/B/C.
Fewer than three warm rows, empty populations, noninteger/negative counts or
misaligned/non-Boolean masks fail. No hit, target-duration or score input exists.

All returned selections are private user-level data. `save_demo_selection` accepts
the same two inputs plus an explicit output path and provenance. It reuses the
existing private-directory validator: storage must be external or an ignored,
untracked `results/private/` subtree. Writes are UTF-8/LF and exclusive; an existing
record is never overwritten. Public privacy scans reject selection records,
including selected training-row fields if their artifact marker is removed.
No selection artifact, row indices or user lookup table belongs in Git/reports.

The version-1 record contains labels, private training rows, selected lengths,
population sizes, thresholds, quantile/tie/replacement rules and canonical hashes
of the full normalized lengths and Boolean mask. Required caller provenance is:
`input_files` (file names/SHA-256), `source_sha256`, `configuration`, `mapping`
(including `users_sha256`), `cohort` (including `sha256`), `code_revision` (HEAD),
and `environment`. These are supplied identities, not a claim that G1 has read
or authenticated source datasets. G3 must verify the exact bytes, cohort and
mapping before real selection. Code hashes must describe the reviewed G1 source.

`configuration_sha256` hashes the existing `jsonio.json_bytes(configuration)`;
`selection_sha256` hashes `json_bytes(record)` **excluding** its own hash field.
These definitions differ from a final file SHA-256 and from older configuration
hash conventions. Canonical sorted-key JSON, normalized integer/Boolean inputs,
and absence of timestamps/runtime paths make identical inputs and provenance
byte-reproducible. Changing provenance or any input changes the bound record.

Next gates remain independent G2 review and explicit G3 authorization for real
selection. Freeze input/source/config/cohort/mapping identities and a protected,
unused private destination before G3. A G1/G3 selection approval never authorizes
G4 recommendation scoring, model fitting, campaign execution or test access.

### December 20 G3a preparation — synthetic only; G3b NOT APPROVED

G1 remains unchanged at reviewed commit
`2767e682f61c736978a669e0e437f3387e05970b`. The new
`gamerel.demo_preparation` module has no CLI, default grant or import-time data
access. `preparation_requirements()` reads only the committed public aggregate
`results/ials_validation_smoke_W0.json` at that revision. It obtains the complete
four input sizes/digests, training mappings, counts and evaluator-cohort identity
directly from Git; neither review-PDF prefixes nor mutable working JSON are used.

Future `prepare_demo_selection(configuration, authorization_path=...,
authorization_sha256=...)` requires separate explicit G3b review/authorization.
An independently supplied raw authorization SHA-256 must bind the clean reviewed
HEAD, complete runtime package source hashes, original G1 Git-blob identity,
environment, exact configuration, input authority, mapping/cohort identities,
resolved data directory and repository storage identity. A Boolean or run ID
alone cannot enable it. No live authorization is created by G3a development.

The sole configuration has `data_dir` and the fixed relative output
`results/private/demo_abc/selection.json`. The authorization file must itself be
`results/private/demo_abc/g3b_authorization.json`. Both must pass
`validate_private_dir` as `ignored_repository_private`; external folders and
redirected outputs are rejected. Known cloud-provider paths/environment roots
are rejected. Independent confirmation that this exact repository is not cloud
synchronised is also required in the pinned private authorization; heuristic
provider detection is not proof against an unrecognised sync service.

Before parsing, G3b reads exactly the four predeclared train/validation files,
rejects redirected paths, checks full byte sizes and SHA-256 values, and holds
the verified bytes in memory. The canonical loader has an optional internal
byte-reader hook so the same parser/integrity rules consume that snapshot.
Ordinary loader calls retain their prior file-reading behavior. The scoped
reader rejects test/private-sidecar paths; changing files after verification
cannot substitute unverified parse inputs. This is a data-provider boundary,
not a sandbox against arbitrary code with filesystem privileges.

Preparation derives integer counts from the independent binary ownership CSR,
including owned zero/missing-duration edges, and a Boolean mask solely from
validation user presence in training-row order. No caller-supplied mixed
Boolean/integer vector enters G1. Training duplicates are rejected; 149,377
users, 2,473 items, 3,608,947 unique edges, validation dimensions and the 50,000
warm-user cohort/mapping hashes must match the authority. Validation items/times
are parsed for existing integrity checks but do not enter selection inputs.
No evaluator, recommendation score or model is called.

The derived normalized-array hashes are checked against G1, then source/scope
identities are rechecked before invoking the unchanged exclusive G1 writer.
The private record's provenance, configuration digest, selection, canonical
record digest and final file digest are verified. Only a status/hash receipt is
returned; no IDs or selected rows are printed. The immutable private
`selection.g3b_attempt.json` marker admits one attempt and prevents concurrent
execution/retry, including after a failure. Preserve failures for review; no
automatic cleanup/retry or promotion to success occurs.

G3a's extra memory includes the four verified input byte strings as well as the
canonical parser/dataframe allocations. No real-data peak/runtime measurement
is claimed. G3b still requires independent G3a PASS, a committed clean source,
frozen identities/storage and explicit selection-only authorization. G4 scoring,
the iALS campaign and held-out evaluation remain outside that authorization.
