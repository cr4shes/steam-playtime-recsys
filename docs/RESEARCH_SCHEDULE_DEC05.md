# Research schedule and final-evaluation lock checklist

Planning date: December5,2026. Intermediate report December11; code/demo December23.
This is a proposed student-review plan, not authorization to inspect the test split.

| Dates | Deliverable and stopping point |
|---|---|
| Dec5–6 | Review reproduced spectra/controls and global endpoint; accept the correction sheet. Omit the unverified played-only claim. Preserve all negative results and diagnostic labels. |
| Dec7–8 | Student revises Introduction/Methods/Results/Conclusion using verified evidence; distinguish fixed comparisons from selected-alpha sensitivity. Check citations and disclosure against actual course instructions. |
| Dec9–10 | Apply official IEEE template, reconcile every table/caption, fit required5–6 pages, render and inspect every page. Independent factual review; student final edit. |
| Dec11 | Student submits intermediate report. Validation findings only; no need to unlock the held-out test for this deadline. |
| Dec12–16 | Prioritize the proposal's remaining iALS binary/log baselines and W0–W3 confidence comparison, with independent arithmetic tests, an equal predeclared validation budget and three seeds. Profile before selecting the bounded budget. An inability to complete this is an unmet proposal deliverable requiring explicit scope review, not an automatic optional omission. |
| Dec17–20 | Complete chosen backbone checks, reproducibility/package verification, private-artifact recovery checks and a demo using synthetic/pseudonymous inputs. Freeze scope if optional work threatens December23. |
| Dec21–22 | Student approves the final protocol and exact configurations; validate hashes, paired alignment, tests, privacy and demo. Keep test data unopened until that approval. |
| Dec23 | Deliver implementation/demo and source through student-managed Git workflow. Any first test evaluation requires the separately approved lock below; the calendar date alone is not permission. |

## Exact proposed lock before any held-out test evaluation

- **Primary scientific arms:** original W0 binary, W1 log(1+t/60), W2 local
  midrank+epsilon and proposal W3 local/global shrinkage. Keep epsilon0.05,
  W3lambda15, missing/zero policies and independent binary ownership masking
  fixed. W1_EPS, W1_CAL, W2_SHUF, GLOBAL_1E9 and spectral rescaling remain labelled
  controls/sensitivities, outside the core primary-method family. Proposal iALS
  uses confidence c_ui=1+beta*w_ui, including binary/log baselines and all four
  weight schemes as a second-backbone check. Its implementation remains missing.
  Do not claim the full proposal is completed until it is tested and reported
  over three seeds, or the student explicitly approves a documented scope change.
- **Primary matched comparison:** second-order Turbo-CF, power1, alpha0.5 for all
  core arms, batch256. **Separately reported validation-selected comparison:**
  alpha chosen solely by validation NDCG@20 from the same {0.3,0.5,0.7} grid for
  each arm; current choice0.3 for all. Exact ties choose closest to0.5 then lower.
  Freeze these as two distinct tables. Do not reselect after seeing test results.
  For iALS, validation NDCG@20 is likewise the selection criterion with the same
  bounded factors/regularization/beta/iteration budget per arm, declared after a
  representative cost profile and before any search. Exact solver settings,
  factor count, regularization, beta, iterations, stopping rule and three seeds
  (proposed0/1/2) must be frozen before test access. These values are currently
  unresolved and therefore prevent claiming a complete final protocol lock.
- **Primary metric:** macro warm-user NDCG@20. Secondary/descriptive: Recall@20,
  Recall/NDCG@10, Coverage@20, Tail Share@20 and training-derived group target
  Recall@20/coverage. Keep sparse/middle/dense observed-duration bands<30,
  30–99,>=100, and the least-popular ceil(catalog/3) ownership-based tail with
  stable catalog-order ties. Do not choose winners through secondary metrics.
- **Training/fitting policy:** preserve the current training-only fitted mappings,
  transforms, imputation statistics, graphs and masks for the first final
  comparison; no train+validation refit unless explicitly changed and frozen
  before test access. Lock code revision, source/configuration hashes, training
  input hashes, environment, numerical dtypes and stable ranking policy.
- **Evaluation policy:** full training catalog; all held-out interactions relevant
  regardless of duration; binary seen masking; stable catalog-order score ties.
  Exclude/report cold users, retain cold-item targets of evaluated users as
  misses in Recall/NDCG denominators. Save exact counts rather than silently
  dropping targets. Groups never restrict the candidate universe.
- **Inference family:** before test access, approve whether final inference is
  performed. Following the proposal, the proposed primary family is four
  NDCG@20 contrasts: W2-W0, W2-W1, W3-W0 and W3-W1 on the fixed-alpha table,
  Holm adjustment across four tests;
  validation-selected and control comparisons remain descriptive. Proposed
  intervals:10000 whole-user percentile bootstrap resamples, PCG64 seed20261223,
  batch16, confidence0.95 and linear quantiles. Proposed Wilcoxon settings:
  two-sided/asymptotic, zero_method=wilcox, no continuity correction, average
  ties and12-decimal rounding only for signed ranks. Record effect sizes and
  limitations; shared-item/training uncertainty is not resampled. Group intervals
  resample whole users and retain exact target denominators. These are proposed
  final settings, not already executed or approved confirmatory tests.
- **Remaining checks:** independent reference arithmetic for any new backbone;
  original W1 zeros plus binary masking; W3lambda0=W2; GLOBAL_1E9 approximation;
  cold/empty groups and exact denominators; unchanged input/cohort/catalog
  identities; installed-package tests; privacy/credential/path scans; intact
  private outputs; reproducible configs and120s/1792MiB gates (or a uniformly
  revised, approved resource plan before runs). No silent dropped configurations.
- **Test access procedure:** student approves the frozen artifact bundle and
  execution command. Run the approved evaluation once; save full provenance and
  aligned private metrics. Do not tune, change target definitions, choose a new
  alpha/filter/lambda or selectively rerun based on test outcomes. Record and
  review any technical failure before resuming. This document grants no such
  execution approval.
