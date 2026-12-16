# December 30, 2026 — Research presentation outline

Author: Hacı Dinç Çelik, Computer Engineering, Atatürk University.
The submitted intermediate report is a closed milestone. This outline uses saved
validation evidence; update the status slide only when later work is verified.
No completed equal-budget iALS campaign or held-out performance is claimed.

| Paper-style section | Technical message and evidence |
|---|---|
| Problem | Binary ownership records interaction, while identical playtime can mean different things across games. Duration is an engagement proxy, not demonstrated satisfaction. Use the Portal/Skyrim training-distribution example. |
| Research questions | Primary RQ1: ownership retrieval with W0-W3. Separate RQ2: whether shrinkage helps items with few observed training durations. Engaged retrieval is a post-hoc secondary analysis. |
| Method | Define original W0, logarithmic W1, local percentile W2 and shrunken W3. Explain observed zero versus missing, train-only fitting and the lambda=0/W2 invariant. GLOBAL, W1_EPS and shuffles are separately labelled controls. |
| Architecture | Shared loader, weights, ownership matrix and evaluator; separate Turbo-CF graph filter and iALS preference/confidence objectives. Show manifest/supervisor admission without presenting it as a model innovation. |
| Dataset | CPGRec released Steam splits; 149,377 training users, 2,473 games and 3,608,947 interactions; 50,000 validation users and 116,314 targets. Explain truncated training lines and missing durations. Raw records are not presentation material. |
| Experimental protocol | Full training catalog, independent binary seen mask, stable catalog ties; cold-item targets retained as misses. Ownership macro NDCG@20 is primary; Recall, coverage, tail share and sparse-target recall are distinct. Training fits statistics; validation tuning/inference is exploratory. Final-test access requires explicit authorization. |
| Results | At fixed second-order alpha=0.5/power=1, W0 leads ownership NDCG; W2 increases coverage. Within duration alternatives W2 exceeds GLOBAL and W1. Read exact values and denominators from the evidence index, not copied slide numbers. |
| Ablations | Separate fixed alpha from best-of-three validation alpha; retain negative bounded shrinkage results. Contrast ownership and post-hoc engaged targets, then the fixed-21,223-user disjoint analysis. Shuffles are negative controls; spectral rescaling is a diagnostic outside the original method. |
| Limitations | Missing labels, outcome-defined engaged cohort, fixed training/item uncertainty, validation selection and small shuffle-seed budget. Higher coverage alone does not establish sparse-item accuracy. Ten iALS iterations do not establish convergence. |
| Conclusion | Current evidence does not establish W2/W3 overall ownership superiority or a positive sparse-item shrinkage benefit at the evaluated fixed setting. Engaged retrieval warrants cautious secondary interpretation. State second-backbone/protocol status truthfully. |
| Demo | Planned read-only cached W0/W2 Turbo-CF top-10 recommendations for three anonymous validation users chosen by the predeclared training-history quantile rule. No live retraining/test data. Show verified game titles only if the mapping exists; otherwise stable item IDs. |

## Evidence to bring

- [Canonical submitted manuscript](../report/main.tex) and [PDF](../report/main.pdf).
- [Authoritative numbers and source fields](../reports/report_numbers.md),
  [fixed weighting figure](../reports/figures/report_primary_weighting.pdf),
  [target/cohort comparison](../reports/figures/report_target_dependence.pdf), and
  [same-user disjoint comparison](../reports/figures/report_disjoint_targets.pdf).
- [Matched alpha/shrinkage study](../reports/early_dec05_sensitivity.md),
  [negative controls](../reports/engaged_validation.md) and
  [mechanism limitations](../reports/dec06_mechanism.md).
- iALS feasibility: [W0 two-iteration smoke](../results/ials_validation_smoke_W0.json)
  and [W3 ten-iteration checkpoint](../results/ials_W3_ten_iteration_feasibility.json).
  Both remain selection-ineligible. W3's original 102.2309-second time missed the
  original 100-second readiness target; the later prospective policy does not
  change that NO-GO. The [16-candidate design](../configs/ials_equal_budget_proposed.json)
  remains PROPOSED and unexecuted. Synthetic research-guard acceptance is engineering
  evidence, not an iALS performance comparison.

## Three diagrams worth preparing

1. **Method contrast:** one game's observed playtime distribution, W1 versus
   local percentile, and W3's local/global blend. Show zeros, missing neutrality
   and lambda=0. Reuse the existing Portal/Skyrim figure for motivation.
2. **Scientific/execution architecture:** expand the README pipeline with a
   supervisor/manifest boundary around iALS, then public aggregates versus ignored
   private alignment artifacts. Keep ownership masking separate from weights.
3. **Evidence and estimands:** reuse the existing ownership-versus-engaged figure
   beside the fixed-cohort disjoint figure. Label both cohort sizes and the
   zero-filled versus conditional averaging conventions; no causal reversal claim.

## Code entry points to explain live

| File / symbol | What to explain and independent check |
|---|---|
| `src/gamerel/data.py`: `load_validation`, `matrix_from_train` | Four train/validation inputs, stable index order, integrity checks, sparse matrices. Guard tests trace actual fixture opens and forbid test input. |
| `src/gamerel/weighting.py`: `weights` | Mid-ranks, train-only statistics, zero/missing policies, W3 blending; `tests/test_shrinkage.py` checks lambda=0. |
| `src/gamerel/turbocf.py`: `build_graph`, `fit_from_graph`, `predict` | Degree normalization, three polynomial filters and batch scoring; scalar-reference tests in `tests/test_turbocf.py`. |
| `src/gamerel/ials.py`: `build_confidence`, `_solve_rows`, `_objective`, `ImplicitALS.fit` | Independent binary preference, observed confidence plus all-pair baseline, linear solves and objective diagnostics. `tests/test_ials.py` checks dense/augmented least-squares references. |
| `src/gamerel/evaluation.py`: `evaluate` | Full catalog, binary mask, deterministic ties, macro Recall/NDCG, cold misses, group/tail denominators. |
| `src/gamerel/validation.py`: `run_validation`, `save_validation_result` | Shared scientific path, hashes/configuration and private aligned outputs; no separate iALS evaluator. |
| `src/gamerel/research.py`: `load_approval`, `verify_result`, `finalize_result`, `verify_completed` | Pinned manifests/scopes, exact membership, pending worker output, parent-only eligibility and artifact verification. This candidate implementation awaits its own reviewed commit. |
| `src/gamerel/benchmark.py`: `_await_guard`, `main`; `src/gamerel/sweep.py`: `execute_research`, `select_research` | Live process/resource checks, one sequential orchestrator, stop-on-failure and no winner until all 16 members verify. Sampled termination is not an OS memory quota. |

## Preparation checkpoints

- Complete the independent code/public-history review before public visibility.
  Choose licensing and any history-remediation procedure separately.
- Before real iALS research: commit/review the exact implementation, freeze source,
  inputs, environment, cohort and member configurations, approve manifest/scope
  hashes and separately authorize execution. Passing synthetic tests grants no run.
- Aim to prepare the cached, read-only demo by December 23; finalize slide evidence
  and rehearse before the confirmed December 30 presentation. Do not announce
  missing experiments as completed to meet a date.
- Retain factual AI-assistance and third-party attribution. The student should be
  able to explain each result's target, denominator, control and limitation.
