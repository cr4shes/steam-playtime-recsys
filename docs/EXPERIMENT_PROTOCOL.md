# Proposal v5 experiment protocol

Scientific specification: `proposal_v5_submitted.pdf`, copied byte-for-byte from
the approved submission. SHA-256:
`42eab14de49851cad317c8f18b23415e50caee990e36dc9ee5f2ec701760d072`.
The original submission is unchanged. The updated intermediate-report deadline
is December 11, 2026; this scheduling update does not modify the submitted proposal.

## Fixed development protocol

Only training and validation are loaded. Train defines first-occurrence user/item
maps, all 2,473 catalog items, duration statistics, graph normalization and masks.
All owned training items are masked through a separate binary matrix. Relevance
is every held-out interaction, independent of duration. Full-catalog stable sorting
uses training catalog order to break score ties. No sampled negatives, rerandomized
split, or test model selection is used.

Recall@K = hits / number of held-out targets. Binary NDCG@K uses discounts
1/log2(rank+1), divided by the ideal sum for min(K, target count). Macro averaging
gives each warm validation user equal weight. Cold users are excluded and counted;
cold-item targets of evaluated users remain misses in both denominators. Total
cold-item interactions and evaluated-target counts are also saved.

## Weights

Durations t and c are in minutes (default c=60). Every statistic is fitted on train.

- W0: 1.
- W1: log(1+t/c), exactly the proposal baseline. Missing t uses the observed global
  training median. No additive epsilon is applied. Zero-minute ownership has zero
  graph weight but remains masked.
- W1_CAL: W1 multiplied by a single training-fitted factor so its mean equals
  epsilon + (1-epsilon)/2, the W2 mean. This is a separately labelled scale control;
  it preserves W1's shape and zero weights. No clipping or item-specific imputation.
- W1_EPS (sensitivity, not a replacement for W1): max(log(1+t/c), w1_floor),
  default w1_floor=0.05. Missing durations first use the same global training
  median as W1, then the floor applies. If every duration is missing, the binary
  W1 fallback is floored as well. Floors must remain finite and positive in float32.
  Unlike additive epsilon, this changes only weights below the chosen floor.
- W2: epsilon + (1-epsilon)*p_i(t), with midrank
  p_i(t)=(count below t + 0.5*count equal t)/n_i over observed durations.
- W3: epsilon + (1-epsilon)*q, where
  q=(n_i*p_i(t)+lambda*p_all(t))/(n_i+lambda).

W2/W3 missing durations use q=0.5, including games/all training data with no
observations. If W1 has no observed durations anywhere, its explicitly declared
fallback is binary ones; W1_CAL rescales that fallback to the W2 mean. W1_CAL
rejects an observed all-zero dataset because its log-weight mean cannot be
multiplicatively calibrated to a positive mean. Default epsilon=0.05, lambda=15.

## iALS development contract — December 11; not a final protocol lock

The submitted report is preserved. This backbone follows Hu, Koren and Volinsky,
ICDM 2008, [equations (3)--(5)](https://spaces-cdn.owlstown.com/blobs/iny6erd47p1pybgoslfal4yzh8b7).
The mapping of binary ownership B and proposal weights w is this project's
declared adaptation, not explicit-rating matrix factorization:

```text
p_ui = B_ui
c_ui = 1 + beta*w_ui for B_ui=1; c_ui=1 for B_ui=0
L = sum_ALL_pairs c_ui*(B_ui - x_u^T y_i)^2
    + regularization*(sum_u ||x_u||^2 + sum_i ||y_i||^2)
```

Regularization is plain L2, not degree-scaled ALS-WR. `beta` is separate from
Turbo-CF's `alpha`. Owned W1 zeros retain p=1,c=1; absent pairs have p=0,c=1.
Original W0--W3, W1's training-median missing imputation/all-missing fallback,
W2/W3 neutral missing weights and the binary seen mask remain unchanged.

`ImplicitALS.fit(weighted_train, ownership=binary_train)` requires canonical
sparse inputs. Only owned confidences are stored, in CSR and transposed CSR;
absent entries mean the unobserved baseline 1. User normal equations are
`A=Y.T@Y + sum_owned (c-1)*y*y.T + regularization*I`,
`b=sum_owned c*y`; solve `A*x=b`. The Gram includes all unobserved pairs.
Item updates exchange users/items. No dense user-item confidence array or matrix
inverse is used. Existing weights remain float32; solver/factors are float64.
Initialization is PCG64(seed), normal mean 0/std .01, users then items.
Same-environment determinism is tested; cross-BLAS bitwise equality is not promised.

Each iteration updates all users then items. `tolerance=null` uses fixed
iterations. An explicit tolerance stops on training-objective improvement divided
by max(1,abs(previous objective)); validation does not control stopping. The full
all-pair objective is computed initially and after every iteration using
rank-sized Grams plus observed corrections. Increase above
1e-8*max(1,abs(previous)) or nonfinite arithmetic fails visibly; regularization
is never adjusted silently. A tolerance stop is not global convergence: the joint
problem is nonconvex. Objective history, actual iterations, settings, seed,
confidence statistics and phase timings are saved by the existing runner.
Objective magnitudes diagnose one fit; different confidence matrices define
different losses, so a smaller objective across W arms is not better ranking.

The evaluator uses `predict_users(training_row_indices)` for factor models,
otherwise the existing history-based `predict`. Known indices avoid recovering
user identity from zeroed W1 histories. Batch/full-catalog ranking, stable ties,
independent B masking, cold-user exclusion, cold-target misses, private alignment,
RQ2 denominators and Tail Share are unchanged. There is no new-user fold-in.

### Confidence scale: primary mapping and a separate sensitivity

Policy declared on **December 11, 2026, 14:06:32 UTC** (17:06:32 in Istanbul),
before any real-data iALS validation results. **December 12 is the milestone
label**, not the actual declaration date. The original private pre-profile record
(`2026-12-11T14:06:32.019628+00:00`) and its archived document hashes are preserved:
**`confidence_calibration=mean_observed` is the primary scale-controlled iALS
comparison.** It divides each original W weight by its mean over training-owned
edges, including owned zero-weight edges and the declared training-only missing
imputations. Thus mean observed excess confidence is beta for every core arm.
`confidence_calibration=none` is a separate **fixed-setting sensitivity**.
This supersedes the December 11 proposed ordering of these analyses; the earlier
synthetic raw-weight smoke is not a CPGRec validation result. The decision cannot
be reversed retrospectively using validation outcomes. The overall final protocol
is still unapproved.

Use identical rank, beta, plain-L2 regularization, iteration/stopping rules,
seeds and selection budgets for W0--W3. The runner defaults to mean_observed;
experiment configurations must record the explicit choice. The low-level solver's
raw-confidence default remains available for arithmetic references. Store the
training-owned mean, calibration multiplier, effective beta and raw/effective
observed-confidence min/max/mean/excess-mean. Equal mean excess confidence does
not equalize confidence distributions, per-user/item strength, conditioning or
regularization effects, and does not isolate causality.

For iALS, `weight_scale!=1` and `weight=W1_CAL` are rejected before dataset access;
confidence calibration is its only permitted global rescaling control. Original
W definitions and W1 zeros remain unchanged. Zero-mean calibration is rejected.
Turbo-CF and ItemKNN scale experiments retain their existing definitions.

### Scope and memory boundary

`configs/ials_toy.json` uses synthetic fixtures: rank 3, regularization .2,
beta 3, three iterations, seed 0. These are arithmetic smoke settings, not
CPGRec-selected parameters. One full-training W0 feasibility result is recorded in
`results/ials_training_profile_dec12.json`; other settings, convergence and
validation quality remain unverified.
The existing benchmark now has explicit `--training-only` iALS mode. It loads only
train_game.txt/train_time.txt through load_training, checks training integrity,
fits once, and records objectives, phase times and memory, without constructing
validation truth or calling an evaluator. Actual Path.open instrumentation tests
reject any validation/test dataset open. No validation/test file is needed.

The parent performs available-RAM preflight, starts one isolated worker with
OMP/OpenBLAS/MKL thread settings of 1, monitors its actual PID, and enforces at most
120 seconds and 1792 MiB for both peak working set and private committed memory.
The fixed budget must be <=half available physical RAM. After the first successful
memory query, the supervisor activates a worker/PID/config-hash-bound startup
channel. Direct training-worker launches without acknowledgment fail before loading;
preflight refusal, termination and failures are recorded without relaxed limits.
Memory checks poll at 50 ms intervals and inspect OS lifetime peak counters.
This is a sampled monitoring/termination safeguard, **not a hard operating-system
allocation quota**. An allocation may exceed the budget before observation and
termination; a passing run is evidence about observed counters, not guaranteed
future memory availability. No OS allocation quota or automatic limit increase
is introduced.
This protects accidental execution paths, not hostile Python/control-file tampering.

Unguarded iALS validation is restricted to the exact bundled synthetic fixture
location and verified file hashes; a run ID cannot grant access. Real-data iALS
validation is available only through the purpose-bound supervised worker, and
requires separate execution authorization; the present implementation task uses
synthetic data only.
Without Git metadata, an opt-in source-tree fallback recognizes this project's
pyproject name, README and required gamerel source files. It does not fabricate a
Git revision or Git membership for private-output checks. The exemption still
requires the canonical tests/fixtures location and all four exact hashes;
copied arbitrary datasets, altered fixtures and incomplete/unrelated layouts fail.
`configs/ials_training_profile.json` declares the sole authorized real-training
feasibility configuration for this milestone: W0, rank16, regularization1, beta20,
two fixed iterations, seed0, mean_observed. This profile is not validation tuning.

### Purpose-bound guarded validation

The existing benchmark supervisor's mutually exclusive `--ials-validation` mode
uses purpose `ials_validation`; `--training-only` uses `training_only`. Approval
must match the actual worker PID, declared live supervisor PID, exact raw
configuration SHA-256, exact timeout/memory limits and a successful RAM preflight.
The supervisor supplies its PID and limits to the child and activates the channel
only after monitoring starts. A training-only, missing or mismatched approval
cannot authorize validation. Both modes retain the same <=120 s/1792 MiB caps.

After acknowledgment, a private context issues an opaque token bound to process,
config bytes, parsed configuration, base directory and resolved dataset path.
run_validation consumes it once and checks supervisor liveness before loading;
scope exit revokes it. A boolean, dictionary, expired token or altered config
does not bypass the normal fixture-only restriction. This remains accidental-
misuse protection, not a sandbox against privileged Python/control-file tampering.

The worker calls the existing run_validation, loader, weighting, evaluator and
private-artifact writer. The original ownership target, complete training catalog,
independent B mask (including W1 zeros), train-fitted statistics, cold-item misses
and stable catalog ties are unchanged. Instrumented synthetic tests trace actual
train/valid opens and forbid test files; rank/mask/cold-policy reference checks
also run through the capability path. Normal extracted source-ZIP directory
names remain supported with exact fixture fingerprints.

Aggregate phase times separate load/check/binary preparation, weight preparation,
fit, model scoring, evaluation excluding scoring, and initial output writing.
The output-writing timer includes the initial aggregate and private-sidecar save;
the final metadata-only update is excluded. Training objective diagnostics stay
inside fit and are separately available in per-run timing fields.

Worker output is pending_resource_gate, never completed. Only the supervisor may
mark completed/validation_result_valid after successful exit and final resource
checks. A breach/nonzero exit moves any returned runs to rejected_worker_results;
no successful runs remain. Exit zero with missing output also fails closed.
Incomplete files remain failure diagnostics. Ignored sidecars from failed runs
may remain for diagnosis and must not be paired as successful results.
Both legacy feasibility purposes retain selection_eligible=false.

configs/ials_guarded_toy.json is the synthetic verification case. The prepared
configs/ials_validation_smoke.json is W0/rank16/regularization1/beta20/two fixed
iterations/seed0/mean_observed, K=10/20, batch256. Its separately authorized real
validation run completed on December 14, 2026 and is preserved in
results/ials_validation_smoke_W0.json. It remains selection_eligible=false.
The smoke's NDCG/Recall values are not used to choose this comparison design.
No additional real-data run is authorized by documenting a configuration.

### December 14 equal-budget design — PROPOSED, not approved or executed

The exact non-executable manifest is
[configs/ials_equal_budget_proposed.json](../configs/ials_equal_budget_proposed.json).
It proposes W0/W1/W2/W3, rank16, regularization {0.1,1.0}, beta {5,20}, ten fixed
iterations (tolerance=null), seed0 and mean_observed: four candidates per arm,
16 primary runs. This narrows the earlier conditional rank16/32 ceiling using
resource evidence only. It does not constitute a final protocol lock.

Within each arm maximize the **unrounded ownership validation macro NDCG@20**.
Preserve exact-tie precedence: smaller rank, larger regularization, smaller beta.
Rank is constant in this proposal. Recall, coverage, Tail Share and sparse-group
results cannot replace the primary selection criterion. Score ties still use
stable training-catalog order. A failed or incomplete grid cannot support a
four-arm winner table; preserve failures and review a uniform revision first.

The original W definitions are fixed at c_minutes=60, lambda=15, epsilon=0.05,
weight_scale=1. Owned W1 zeros retain preference 1 and confidence 1. All confidence
means include every owned training edge, including zero-weight and declared
missing-duration weights. Store calibration factors and raw/effective confidence
summaries. Equal mean excess confidence does not equalize distributions or
isolate a causal effect of weighting shape.

Use identical train/validation inputs, first-occurrence training maps, warm-user
cohort, binary ownership relevance/masking, full training catalog, K=10/20,
batch256, cold-target misses and private aligned outputs. RQ2 remains separate
W3-W2 sparse relevant-target Recall@20 (n<30 observed training durations); all
groups rank the same catalog. Report the four parameter-matched W3-W2 cells
without selecting a sparse-recall winner; ownership-selected arms may differ in
regularization/beta and do not isolate shrinkage. Engagement/disjoint-target analyses remain post-hoc
exploratory and cannot select a primary winner. No test access is authorized.

Raw confidence (none) remains a separate proposed fixed-setting sensitivity:
four arms, rank16/regularization1/beta20/ten iterations/seed0. It adds no primary
search budget and cannot replace mean_observed after seeing validation scores.
Seeds1/2 for each seed0-selected configuration are a separate conditional eight
fits; report every seed, without selecting the best seed.

The ials_validation capability is feasibility-only, including the
completed ten-iteration W3 checkpoint. **It cannot make selection-eligible campaign results.**
The separate ials_research_validation implementation binds its purpose
to an explicitly approved manifest hash and candidate membership, in addition
to the existing live PIDs, raw config hash, limits and RAM preflight. Only the
supervisor may promote a successful approved member to selection_eligible=true.
Proposed manifests, training/feasibility approvals, failures and orphan sidecars
must never authorize that promotion. No public bypass flag or second evaluator
is provided. Its December 16 implementation is tested only on synthetic fixtures;
no real approved manifest or execution scope exists in the repository.
The [research plan](RESEARCH_PLAN.md#december-14-equal-budget-ials-design--proposed)
contains measured/extrapolated costs, the checkpoint and implementation review gates.

### December 15 resource-policy review — prospective, unapproved

The committed W3 checkpoint in results/ials_W3_ten_iteration_feasibility.json
completed under 120 s/1792 MiB but took 102.2308988 s against its original 100 s
readiness threshold. Its readiness remains **NO-GO** and selection_eligible=false.
The [decision record](IALS_CAMPAIGN_DECISION.md) compares a prospective uniform
150 s hard/120 s readiness campaign policy, unchanged 120/100 with verified
diagnostic optimization, and a uniformly smaller iteration budget as last resort.
It recommends the first for independent approval, without adopting it. Existing
caps, eleven objective diagnostics, W definitions, evaluation and the PROPOSED
execution_authorized=false 16-candidate manifest remain unchanged. This task
implements no campaign mode and authorizes no rerun, campaign or test access.

### December 16 implementation — synthetic acceptance only

The 150 s hard/120 s readiness policy is accepted for implementing and testing
ials_research_validation only. Its memory hard/readiness limits are
1792/1433.6 MiB for both worker peak counters. training_only and ials_validation
stay at <=120 s/1792 MiB and never grant selection eligibility. The historical
W3 readiness remains NO-GO against its original 100 s target.

research.py verifies the approved manifest's raw SHA and a separate private
execution-scope file's raw SHA, explicit authorization, all 16 original candidates,
source/environment/input identities and pinned public/private destinations.
PID/supervisor/purpose/config/resource/preflight-bound startup and the scoped
single-use validation capability are reused. Loaded mapping/data/evaluation
provenance is checked before fitting, and cohort/private metrics before admission.
Only the parent may promote a member after hard/resource/readiness/provenance
gates; even valid readiness misses remain ineligible and stop the serial registry.
Complete registry re-verification is required before ownership NDCG selection.

Research parent_wall_seconds includes worker supervision and parent admission
checks; the separate components are recorded. Preflight precedes this timer and
final metadata-only writing follows it. Legacy timing definitions are preserved.
Monitoring remains a sampled worker-process safeguard, not an OS allocation quota.
See [the implementation contract](IALS_CAMPAIGN_DECISION.md#december-16-implementation-contract--synthetic-only)
for schema and review prerequisites. No real campaign, rerun or held-out access
is authorized by this implementation; the PROPOSED manifest remains unchanged.

From committed training counts (149,377 users, 2,473 games, 3,608,947 edges):
a forbidden dense float64 confidence array needs 2,818.37 MiB; rank-16/32 factors
18.54/37.07 MiB; two float64/int32 confidence CSR orientations about 83.18 MiB;
a 256-user score batch 4.83 MiB. These exclude input dataframes, binary/weighted
matrices, copies, row workspaces and library allocations, so are not peak memory.
Direct-solve work per iteration includes O(nnz*rank^2+(users+items)*rank^3),
plus Python loop overhead. Measure before extrapolating cost.

## ItemKNN and scale controls

ItemKNN forms G=X^T X in float64 and S_ij=G_ij/(||X_i|| ||X_j||+shrink),
sets the diagonal to zero, retains stable outgoing top-neighbor entries per
source-item row, then scores X_user @ S. Similarities/scores use float32.
The default neighborhood is 30 and denominator shrinkage is 10.
MostPopular uses binary training interaction counts regardless of playtime.

Scaling X by a changes the effective shrinkage to shrink/a^2. Thus these are
separate diagnostic experiments rather than interchangeable configurations:

1. Original W1 versus W1_CAL at fixed shrinkage: shape is fixed; scale and its
   induced shrinkage effect change.
2. W1_CAL with shrinkage multiplied by its calibration factor squared: restores
   the original W1 similarity in exact arithmetic.
3. Pure cosine (shrink=0): global positive rescaling should preserve rankings;
   residual differences can come from float32 rounding/ties.
4. W0 scaled by 0.525, with fixed versus scale-adjusted shrinkage, independently
   demonstrates the effect of absolute scale on the model.

The 30- and 100-neighbor discrepancy runs change only n_neighbors. These fixed
diagnostics are not an equal-budget tuning study, a significance result, or evidence
that a weighting scheme is generally superior. The JSON runner records parameters,
source/input/mapping hashes, versions, aggregate distributions, counts and timings.

## Paired user metrics and RQ2 groups

New output registries can save Recall@20 and NDCG@20 arrays with stable internal
evaluation indices. Index 0..N-1 follows ascending training-mapping row among warm
validation users, independent of holdout row order, batch size or model. A single
cohort digest and input/mapping hashes establish alignment; reject comparisons
with mismatched provenance. Raw Steam IDs, raw-ID lookup tables and individual
user-ID hashes are not exported. These arrays are pseudonymous numerical artifacts,
not a claim of irreversible anonymization; original mapping files remain private.
New metric sidecars are stored externally or in an untracked, Git-ignored
`results/private/` subtree. The directory is checked before writing; forced
tracking is rejected by the private-output preflight and privacy scanner. Public registries
record relative references, SHA-256 hashes and cohort metadata; resolving a private
reference requires the locally retained artifact. Historical Day 2 sidecars remain
unchanged. `.gitignore` and the privacy check reject newly introduced `_users/`
folders; previously committed paths remain subject to identifier scanning.

The December 4 matched batch uses second-order Turbo-CF, alpha=0.5, power=1 and
batch=256 for W0/W1/W2/W3, one W1_EPS sensitivity and W2_SHUF seeds 0/1/2.
W2_SHUF is a negative control: PCG64 permutes observed-duration W2 weights within
each game, in first-occurrence game/original row order; observed zeros are eligible,
missing rows stay neutral. Exact per-game multisets, actual changed assignments
and weight-byte hashes are recorded. It is neither a new recommendation method
nor a formal permutation test based on three seeds.

Tail Share@20 counts recommendation slots from the least-popular catalog tercile
divided by all actual unmasked top-20 recommendation slots. Popularity is binary
training ownership count, including missing-duration ownership. The tail contains
ceil(catalog size/3) items, with training-catalog order breaking boundary ties.
The proposal states tail recommendation share without fixing a cutoff; this
tercile definition was explicitly approved. It differs from catalog coverage and
from relevant-target group recall. Increased coverage alone does not prove better
recommendations for unpopular games.

Private target rows use evaluation-user index then training item index. Cold
target item indices follow the training catalog in first validation occurrence;
they are labelled `cold_unmapped` with hit=0. Every relevant target has a stable
identity shared across arms. Public group metrics separate interaction denominators,
unique relevant items, catalog size, hits and coverage. Paired group intervals use
whole-user clusters (all 50,000 users, including zero-target users), not independent
targets. Each bootstrap replicate divides paired hit differences by its shared
resampled target count; undefined zero-denominator replicates are excluded and counted.

Paired validation inference is exploratory after validation-based filter selection.
All six primary pairs and both metrics use 10,000 user bootstrap resamples,
PCG64 seed 20261204, batch 16, percentile 95% intervals with linear quantiles.
Wilcoxon is two-sided/asymptotic, zero_method=wilcox, no continuity correction,
average tied ranks; only rank differences are rounded to 12 decimals. Raw paired
means/sign counts, Cohen dz (sample SD, ddof=1) and signed rank-biserial effects are
saved. Holm adjustment covers the 12 core tests. Mean intervals and Wilcoxon’s
symmetry/shift hypothesis are distinct; intervals are pointwise, not simultaneous.
Models and preprocessing are fixed in the bootstrap; selection/training uncertainty
and dependence through shared items are not resampled. Full results and citations
are in the [research fact sheet](../reports/dec04_fact_sheet.md).

The early December 5 workload was executed on December 4. It compares core W0–W3
at the identical alpha grid {0.3,0.5,0.7}, with second-order filter, power=1,
batch=256 and lambda=15. Validation NDCG@20 is the sole primary selection metric;
exact ties choose the alpha closest to 0.5, then lower alpha. Recall/coverage/tail
share remain descriptive. Four verified alpha=0.5 observations are reused with
their original times, revisions and hashes; intervening serializer/CLI changes do
not modify the six scientific implementation modules or input content.

Separately, W3 lambda {0,3.75,15,60} holds alpha=0.5 fixed. Lambda=0 uses the
equivalent W2 anchor after full-training float32 weight-byte equality and synthetic
graph/score/metric checks, including zero and missing durations. Group assignments
and the 116,314 relevant targets remain identical, including the sparse band's
516 target interactions on 273 unique games. Two new lambda runs supplement the
W2/old-W3 anchors. No joint alpha/lambda optimization, new significance test or
post-selection uncertainty interval is reported. Full records and limitations:
[sensitivity report](../reports/early_dec05_sensitivity.md).

Observed-duration counts include observed zero-minute playtimes and exclude missing
durations. Groups n<30, 30<=n<100 and n>=100 are fitted from training alone and
partition the training catalog. All models still rank the same full catalog.
Group recall is micro-aggregated hits divided by relevant held-out interactions
in that group over evaluated warm users. Group coverage is distinct recommended
items in the group divided by its training-catalog size. Undefined empty-group
denominators produce null. Cold-item targets remain misses for overall metrics
and are reported as ungrouped relevant targets for RQ2. Group recall/coverage is
reported separately from overall macro user NDCG.

The runner loads train/validation once. It retains one active weighted matrix,
one graph and reusable polynomial powers, evicting them whenever data/weight,
normalization or graph-power keys change. The graph is immutable. Cache reuse and
phase timings are explicit. Existing outputs are not overwritten.
This cache policy applies within one validation invocation. The bounded comparison
deliberately isolates configurations in fresh processes instead of sharing memory
across them, making time/memory limits attributable to individual runs. Its public
master registry checks identical input/mapping/source/evaluation/environment/data
metadata and user cohorts, and checkpoints completed runs before proceeding.

The Day 3 comparison fixes alpha=0.5, power=1, c=60 minutes, lambda=15,
epsilon=0.05, batch=256 and K={10,20}. W0/W1/W2/W3 each receive the same three
filter choices. W1_EPS is a separate sensitivity variant and is absent from these
12 primary runs. Coverage@20 is distinct recommended training-catalog items divided
by the full training-catalog size. Select preliminary best filters by validation
NDCG@20, breaking an exact tie by the lower filter order; this is not significance
testing or broad hyperparameter optimization.

Each process is monitored every 50 ms using the actual Python worker PID, with a
120-second parent wall-time budget including loading/output and the same 1792 MiB
ceiling for OS peak working set and private committed memory (current samples and
Windows peak pagefile usage). A run is refused if that budget exceeds half the
currently available RAM. Limits are polling safeguards, not OS allocation quotas;
brief overshoot before termination is possible. Exceeding a limit or failing
provenance/artifact checks stops the batch.
The initial 4096 MiB preflight was refused before any worker launched because it
exceeded half the available RAM. Its failed registry is preserved; the revised
2048 MiB attempt stopped at the third preflight after two completed runs. Both
diagnostic attempts are preserved. The full primary batch is restarted at the
uniform 1792 MiB ceiling; model/weight/evaluation settings stay fixed.

## Turbo-CF verification and scope

The authors' pinned source and license hashes are in `turbocf_reference.json`;
attribution/license are in `../THIRD_PARTY_NOTICES.md`.
Reference: https://github.com/jindeok/Turbo-CF/tree/233f7f4d62c31f16879d5ef74e41edbc2f736503

The CPU implementation uses R_tilde=D_U^(-alpha) R D_I^(alpha-1), weighted row/column
degree sums, P=(R_tilde^T R_tilde) elementwise-raised to s, and scores R f(P).
The graph diagonal is retained. Filters match the reference:

1. f(P)=P.
2. f(P)=2P-P^2.
3. f(P)=P+0.01*(-P^3+10P^2-29P).

All three are independently tested against scalar-loop calculations, with a
hand-calculated binary graph, zero-degree handling, and batch consistency. This
establishes equation-level correctness on small matrices, not replication of
published benchmarks. Intentional project changes: train-only graph building,
independent binary masking (instead of subtracting a multiple of weighted R),
sparse input/batched scoring, float64 graph/filter arithmetic, and safe zero degrees.
Only the item-item matrices become dense; full user-item score matrices do not.

For a global positive scale a, weighted degree normalization cancels a in
R_tilde, so P is unchanged and scores scale by a. This is tested on a synthetic
matrix. Repeated W1_CAL Turbo-CF experiments are omitted; finite-precision ties
are a numerical caveat, not a reason for a duplicated tuning arm.

`configs/turbocf_smoke.json` is an untuned linear-filter validation smoke run.
Planned filter comparisons, runtime/memory profiling and equal validation budgets
are specified in `RESEARCH_PLAN.md`.
