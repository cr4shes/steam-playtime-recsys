# Game-Relative Playtime Weighting for Steam Game Recommendation

Intermediate-report skeleton. Deadline: December 11, 2026. AI assistance was used
in development and documentation; recorded evidence determines completed work.
This is a report structure, not a completed IEEE manuscript. Proposal v5 remains
unchanged: [approved submission](proposal_v5_submitted.pdf).

## Abstract

The project studies game-relative playtime weights for recovering held-out Steam
interactions with Turbo-CF. The implemented pipeline includes training-only
preprocessing, full-catalog evaluation, W0-W3 weights and explicit log-weight
sensitivity controls. **Pending:** concise final abstract after the controlled
validation comparison; no improvement or significance claim is established here.

## Introduction

The same cumulative playtime may occupy different within-game percentiles.
RQ1 asks whether these weights improve held-out recommendation relative to binary
and logarithmic weights. RQ2 asks whether shrinkage helps sparsely observed games.
The task is interaction recovery, not satisfaction or future-playtime prediction.
Motivation: [existing data analysis and figures](../reports/data_audit.md).

## Related Work

The approved proposal identifies implicit ALS [1], SCGRec [2], CPGRec [3] and
Turbo-CF [4] as the principal references. W2 is an existing relative-playtime
transform; the project isolates weighting and investigates shrinkage.
**Pending:** reviewed synthesis and precise comparison to each original method.
No published benchmark reproduction is claimed.

## Proposed Work

Use the existing Turbo-CF CPU implementation, with independent binary seen-item
masking and batch scoring. Three reference filters are checked by independent
small-matrix calculations. W1 retains log(1+t/c); W1_EPS=max(W1,0.05) is a separate
sensitivity arm, and W1_CAL remains a labelled scale control. Training-median
imputation precedes the log/floor transform. Zero-weight ownership is still masked.
Full equations and policies: [experiment protocol](EXPERIMENT_PROTOCOL.md).

The infrastructure saves stable-index per-user metrics for paired comparisons and
defines training-only observed-playtime groups n<30, 30<=n<100 and n>=100. Group
recall/coverage uses the same full ranking universe, separately from user NDCG.

## Experimental Results

**Dataset, verified release snapshot**

| Split | Users | Distinct items | Interactions |
|---|---:|---:|---:|
| Usable train | 149,377 | 2,473 | 3,608,947 |
| Validation | 50,000 | 2,110 | 116,314 |

Training has 1,314,514 missing durations and 59,483 zero-minute interactions.
The training catalog defines candidates. Validation contains ten cold-item targets,
retained as misses; no cold validation users were found. Hashes and parser details
are recorded in the [audit](../reports/data_audit.json) and result registries.
No real held-out test evaluation is performed in this report preparation.

**Existing measured evidence**

- [Historical baseline and linear-filter results](../reports/validation_reconciliation.md).
- [Local cubic W3 benchmark with corrected worker-memory sampling](../results/day2_cost_benchmark_verified.json).
- Benchmark configuration: alpha=0.5, power=1, filter=3, batch=256, lambda=15,
  epsilon=0.05. The corrected pre-extension run measured 30.33 s worker wall time,
  33.12 s including launch, and 908,161,024 bytes peak working set. An external
  approximately 28 s/851 MB report is not local ground truth.
- [Controlled 12-run RQ1 preliminary table](../reports/rq1_preliminary.md): W0–W3
  each receive three filters at fixed alpha=0.5/power=1. Second-order has the highest
  NDCG@20 for each scheme; W0 has the highest NDCG@20 and W2 the highest coverage.
  These are validation observations, with no significance claim.
- [Comparison verification](../reports/day3_verification.md) records resource
  limits, preserved diagnostic attempts and aligned external metric artifacts.
- [Research fact sheet](../reports/dec04_fact_sheet.md) adds all six core paired
  comparisons, user bootstrap intervals, exploratory Wilcoxon/effects, matched RQ2
  target comparisons, three within-game shuffle controls, one W1_EPS sensitivity
  and the explicitly approved least-popular-tercile Tail Share. All new arrays
  remain private; aggregate evidence and artifact hashes are recorded.
- Automated tests cover weights, metric denominators, output alignment, training
  group assignment, caching and small-reference filter calculations.

**Pending:** confirmatory inference under a separately locked protocol, broader
group-effect generalization, iALS comparison and final interpretation. Exploratory
paired analysis, fixed-setting groups and a matched W1_EPS sensitivity are recorded
in the fact sheet. The
[primary declaration](../configs/day3_primary_sweep.json) has completed 12 runs;
the earlier optional 15-configuration plan was not used for the primary table.
Integration smoke results remain separate software checks. No broad search or
held-out test model selection has been performed.

## Conclusion

The current evidence supports a reproducible evaluation and weighting prototype.
It does not yet establish that W3 improves the main method. **Pending:** a conclusion
based on the controlled comparison, limitations and completed RQ2 analyses.
Planned work: [research plan](RESEARCH_PLAN.md).

## References

1. Hu, Koren and Volinsky, “Collaborative Filtering for Implicit Feedback Datasets,”
   ICDM 2008. DOI: [10.1109/ICDM.2008.22](https://doi.org/10.1109/ICDM.2008.22).
2. Yang et al., “Large-Scale Personalized Video Game Recommendation via Social-Aware
   Contextualized Graph Neural Network,” WWW 2022.
   DOI: [10.1145/3485447.3512273](https://doi.org/10.1145/3485447.3512273).
3. Li et al., “Category-based and Popularity-guided Video Game Recommendation:
   A Balance-oriented Framework,” WWW 2024.
   DOI: [10.1145/3589334.3645573](https://doi.org/10.1145/3589334.3645573).
4. Park, Shin and Shin, “Turbo-CF: Matrix Decomposition-Free Graph Filtering for
   Fast Recommendation,” SIGIR 2024.
   DOI: [10.1145/3626772.3657916](https://doi.org/10.1145/3626772.3657916).

Bibliographic entries originate from the approved proposal; the literature synthesis
and final IEEE formatting remain pending.
