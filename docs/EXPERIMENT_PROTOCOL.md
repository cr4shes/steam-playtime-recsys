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
