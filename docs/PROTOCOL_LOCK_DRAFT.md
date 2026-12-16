# Final-test protocol lock — student-review draft

**Not approved; no held-out test access is authorized.** December 6 workload,
prepared early on December 5, 2026. Proposal v5 remains the specification.
This draft separates the original primary outcome from secondary questions
discovered post-hoc on validation. Student approval must freeze exact executable
configurations and unresolved choices before any test evaluation.

## Outcomes and hypotheses

| Label | Outcome and proposed comparison | Status |
|---|---|---|
| H1 / RQ1 primary | Original ownership macro NDCG@20; W2-W0, W2-W1, W3-W0, W3-W1 | Proposal-v5 question; retains all held-out ownership targets regardless of duration |
| H1b / RQ1b secondary | Median-engaged macro NDCG@20; designated W2-W0 contrast, W3 and other arms descriptive | Discovered post-hoc on validation; game-relative operational label, not observed preference or a pre-existing user type |
| Sensitivities | Q75 and H60, both eligible-user and original-warm-user means | Descriptive; no selecting a preferred label from test results |
| RQ2 secondary | W3-W2 relevant-target Recall@20 for training-observed-duration count n<30 | Sparse-item hypothesis currently unsupported on validation; middle/dense groups descriptive |

H1b uses positive observed held-out duration >= the game's observed training
median (linear quantile, including observed training zeros). Q75 substitutes
the 75th percentile; H60 uses observed duration >=60 minutes. For H1b/Q75,
missing, zero, cold-item and undefined-training-threshold targets are excluded
with disjoint reported counts. H60 retains qualifying cold items as misses.
No validation/test duration imputation or fitting is permitted.

H1 averages all warm held-out users and retains cold-item targets as misses.
H1b's designated secondary estimand A averages users with nonempty eligible
truth, an **outcome-defined** cohort. Also report B on all warm users with empty
truth Recall/NDCG=0. Never mix denominators or infer independent user types.
For any same-user target decomposition, retain the fixed cohort with zero
metrics for empty categories and report nonempty-user means separately.
Exclude/report cold users in every estimand. Do not hardcode validation's
50,000/21,223 users in a future test entry point.

## Models, selection, seeds and fitting

- Retain W0, original W1=log1p(minutes/60), W2 and proposal W3 with epsilon=0.05,
  lambda=15. W1 missing duration uses the observed global training median;
  zero duration gives zero graph weight but remains in the binary seen mask.
  W2/W3 missing durations use neutral q=0.5 (weight0.525). All observed zeros
  contribute to training statistics. W1_EPS floor0.05 also changes short positive
  durations below the floor; it is a sensitivity, not redefined W1.
- Designated matched Turbo-CF comparison: second-order filter, alpha=0.5,
  power=1, batch256, all arms. Keep a separate validation-selected-alpha table:
  maximize validation ownership NDCG@20 in the identical {0.3,0.5,0.7} grid;
  exact ties choose closest to0.5, then lower. Current choice is0.3 for all
  arms, only best within that grid. Do not change alpha by test outcome or by
  engaged-label performance. These are distinct comparisons, not interchangeable
  claims. Filter choice was validation-based; do not reselect it on test.
- W1_CAL, W1_EPS, finite GLOBAL lambda1e9, W2_SHUF seeds0/1/2,
  GLOBAL_SHUF seed0 and spectral rescaling remain labelled controls/sensitivities.
  Shuffles are assignment negative controls, not proposed recommenders or formal
  permutation tests. Deterministic Turbo-CF has no training-seed variation;
  bootstrap seeds are distinct from control permutation seeds.
- Proposal iALS has a toy-tested direct solver, one passing guarded full-training
  W0 profile and one passing two-iteration real W0 validation feasibility smoke
  (results/ials_validation_smoke_W0.json, actual execution December 14, 2026).
  A separate ten-iteration W3 checkpoint also completed; its 102.2308988 s parent
  time missed the original 100 s readiness target, so readiness remains NO-GO.
  Both feasibility records are selection_eligible=false; controlled W0-W3
  comparisons remain unexecuted. Their ranking metrics do not inform the grid.
  The policy
  was declared December 11, 2026 at 14:06:32 UTC, under the December 12 milestone label. It sets
  mean_observed as primary: c_ui=1+beta*w_ui/mean_owned_training(w), including
  owned zero weights. none is a separate fixed-setting sensitivity, not an outcome-
  selected replacement. iALS rejects weight_scale!=1 and W1_CAL before data access.
  Raw/effective confidence summaries are retained; equal mean excess does not
  equalize distributions or identify causality. All four arms use the same rank,
  beta, regularization, iterations and validation-selection budget. The December 14
  [proposed manifest](../configs/ials_equal_budget_proposed.json) narrows the earlier
  ceiling to rank16, regularization {0.1,1.0}, beta {5,20}, ten fixed iterations,
  seed0: four candidates per arm, 16 primary runs. It is **PROPOSED, not approved
  or executed**. Select unrounded ownership validation NDCG@20; exact ties retain
  smaller rank, larger regularization, then smaller beta. A separate proposed
  W3 ten-iteration feasibility checkpoint remains excluded; its original
  resource/headroom gate and the required future campaign capability are in the
  [research plan](RESEARCH_PLAN.md#december-14-equal-budget-ials-design--proposed).
  The December 15 [resource-policy decision](IALS_CAMPAIGN_DECISION.md) recommends
  a prospective uniform 150/120 s policy for review only; it does not revise the
  original failure, executable caps, manifest or final protocol lock.
  Seeds1/2 for selected configurations and the four fixed-setting none sensitivity
  runs remain conditional additions, not extra primary search. Current feasibility
  capabilities cannot authorize selection; an approved-manifest-bound distinct
  research purpose has now been implemented for synthetic testing only. Separate
  independent code review, a frozen APPROVED manifest and explicit private scope
  authorization are still prerequisites. The December 16 implementation policy
  is uniform 150 s hard/120 s readiness, 1792/1433.6 MiB worker peaks, one worker
  and one numerical thread; it does not alter the original 120/100 W3 failure.
  Factors, regularization, beta, iterations/solver/stopping rule therefore remain
  **unlocked**. Complete review or obtain explicit scope revision; do not call
  this draft a complete project-wide final lock while they are unresolved.
- Preserve train-only item/user maps, duration statistics, weights and graph
  normalization for first final evaluation. No train+validation refit without a
  separate pre-test protocol change. Freeze actual code/source/config hashes,
  input hashes, environment versions, dtypes and numerical tie-breaking.

## Ranking and metrics

Rank the complete training catalog; mask every owned training item through an
independent binary matrix, including zero-weight W1 edges. Stable catalog-order
ties, no sampled negatives or group-restricted candidate lists. Primary NDCG@20
uses binary relevance and ideal DCG for min(20, relevant-target count).
Recall@20, metrics@10, Coverage@20, Tail Share@20 and group recall are secondary.
Coverage counts unique recommended catalog items; tail share counts slots in
the least-popular ceil(catalog/3) training-ownership tercile, stable boundary
ties. RQ2 groups use observed training-duration counts (<30,30-99,>=100).
Report relevant target interactions, unique games and catalog denominators
separately. Cold targets are ungrouped misses, not reassigned to sparse games.

## Proposed inference and multiplicity (approval required)

H1: four fixed-alpha NDCG@20 contrasts above form one Holm-adjusted family.
H1b's designated W2-W0 and RQ2's designated W3-W2 contrasts remain explicitly
secondary and cannot rescue failure of H1. Report their paired estimates and
pointwise intervals; no confirmatory secondary p-value family is proposed here.
Selected-alpha, Q75/H60, other metrics, controls and mechanism decompositions
remain descriptive. Any formal secondary-testing family would need separate
pre-test specification/approval. Do not promote comparisons after viewing test.

Proposed intervals: 10,000 paired whole-user percentile bootstrap resamples,
PCG64 seed20261223, batch16, confidence0.95, linear quantiles. RQ2 resamples
whole users and recomputes paired hit-difference / common target denominator;
report excluded zero-denominator draws. Bootstrap intervals are pointwise,
not multiplicity-adjusted simultaneous intervals. Fixed training, shared-item
and model-seed uncertainty is not represented by user bootstrap alone.
Proposed paired Wilcoxon for macro NDCG: two-sided, method=asymptotic,
zero_method=wilcox, no continuity correction, average ties, 12-decimal difference
rounding only for signed ranks; report nonzero count and rank-biserial effect.
Wilcoxon does not specifically test the mean difference. Use bootstrap
intervals for RQ2's target-recall ratio; do not substitute a user-level signed
rank test for that ratio. Report inference settings and all designated contrasts.
Existing validation tests/intervals remain exploratory after outcome/filter
selection; this draft does not retrospectively make them confirmatory.

## Test-label support and access gate

Existing [data contract](DATA_CONTRACT.md#raw-format) documents line-aligned
held-out game/time files, cumulative minutes, observed zero and missing `\N`.
The historical [audit](../reports/data_audit.md) records duration availability.
This documentation supports playtime-based labels where durations are observed
and relative training thresholds exist; it does not imply every test target is
labelable. No current test records or raw test bytes were read or revalidated
for this task. No timestamps are documented, so no temporal claim follows.

Before access: student reviews/freezes this protocol, unresolved iALS scope,
exact configs/code and execution command. Pass metric/alignment/empty/cold,
lambda0=W2, masking, installed-package and privacy checks; verify private
artifact availability. Use bounded120s/1792MiB workers with RAM preflight, or
approve a uniformly revised budget before runs. Then evaluate once under
separate explicit authorization, recording failures and aligned private outputs.
No tuning, label selection, refitting or opportunistic reruns on test results.
