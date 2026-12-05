# Early December 5 sensitivity milestone

Execution began on December 4, 2026. Base commit `40d57c3`, clean `main` matching
`origin/main`; December 4 paired/path-portability changes and 200-test record
were verified before edits. No timestamps, branches or history were altered.

## Protocol and reuse

Validation only; second-order filter, power=1, batch=256, c=60 minutes,
epsilon=0.05. Alpha grid {0.3,0.5,0.7} for all four core weights. Lambda=15
in the alpha study. Lambda grid {0,3.75,15,60} holds alpha=0.5 fixed.
No joint tuning, test evaluation or new significance testing was performed.
Primary selection is validation NDCG@20; Recall and coverage are descriptive.
Exact ties choose the alpha closest to 0.5, then the lower alpha.

Four verified alpha=0.5 observations are reused. Scientific module hashes,
four on-disk train/validation hashes, settings, policies, cohort and private
artifacts match. Intervening source differences only affect metadata/CLI.
W3(lambda=0) and W2 have byte-identical float32 weights on all 3,608,947
training edges, so lambda=0 reuses W2 as an explicitly labelled equivalent
anchor. Lambda=15 reuses W3. Ten new model runs were required, each guarded
at 120 seconds/1792 MiB with available-RAM preflight. Original execution times,
code revisions and source hashes remain attached to reused observations.

Full configurations, input/mapping/source hashes, timings, memory, policies,
and artifact references: [consolidated JSON](../results/early_dec05_sensitivity.json).
Independent reuse/weight proof: [reuse checks](../results/early_dec05_reuse.json).

## All 12 alpha configurations

| Weight | Alpha | Recall@10 | Recall@20 | NDCG@10 | NDCG@20 | Coverage@20 | Tail Share@20 | Wall s | Peak working/private MiB | Origin |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| W0 | 0.3 | 0.660644 | 0.734023 | 0.512239 | 0.533654 | 0.877477 | 0.016580 | 30.119 | 737.99 / 1451.20 | new |
| W0 | 0.5 | 0.643904 | 0.720465 | 0.491248 | 0.514147 | 0.615042 | 0.002808 | 32.738 | 737.20 / 1450.65 | reused |
| W0 | 0.7 | 0.016950 | 0.017207 | 0.015377 | 0.015412 | 0.737161 | 0.989848 | 30.381 | 736.81 / 1452.28 | new |
| W1 | 0.3 | 0.612911 | 0.696073 | 0.450309 | 0.475083 | 0.899717 | 0.017777 | 28.377 | 737.33 / 1450.17 | new |
| W1 | 0.5 | 0.606189 | 0.684289 | 0.447882 | 0.471099 | 0.669632 | 0.003652 | 34.094 | 738.02 / 1449.68 | reused |
| W1 | 0.7 | 0.009853 | 0.010231 | 0.008453 | 0.008532 | 0.818439 | 0.990335 | 28.080 | 736.96 / 1450.21 | new |
| W2 | 0.3 | 0.648790 | 0.724471 | 0.496253 | 0.518384 | 0.933279 | 0.020345 | 29.797 | 776.12 / 1487.02 | new |
| W2 | 0.5 | 0.641350 | 0.719309 | 0.485231 | 0.508472 | 0.692681 | 0.003620 | 33.872 | 777.42 / 1488.51 | reused |
| W2 | 0.7 | 0.015553 | 0.015962 | 0.013784 | 0.013851 | 0.808734 | 0.988787 | 29.422 | 776.66 / 1487.63 | new |
| W3 | 0.3 | 0.649229 | 0.724807 | 0.496711 | 0.518803 | 0.922766 | 0.019221 | 29.826 | 784.87 / 1486.49 | new |
| W3 | 0.5 | 0.641002 | 0.719156 | 0.485022 | 0.508310 | 0.681359 | 0.003399 | 33.647 | 783.59 / 1485.96 | reused |
| W3 | 0.7 | 0.015326 | 0.015776 | 0.013619 | 0.013697 | 0.810352 | 0.988807 | 29.561 | 784.29 / 1486.90 | new |

## A. Fixed alpha=0.5

| Weight | Alpha | Recall@20 | NDCG@20 | Coverage@20 | Tail Share@20 |
|---|---:|---:|---:|---:|---:|
| W0 | 0.5 | 0.720465 | 0.514147 | 0.615042 | 0.002808 |
| W1 | 0.5 | 0.684289 | 0.471099 | 0.669632 | 0.003652 |
| W2 | 0.5 | 0.719309 | 0.508472 | 0.692681 | 0.003620 |
| W3 | 0.5 | 0.719156 | 0.508310 | 0.681359 | 0.003399 |

## B. Best validation alpha in the matched grid

| Weight | Alpha | Recall@20 | NDCG@20 | Coverage@20 | Tail Share@20 |
|---|---:|---:|---:|---:|---:|
| W0 | 0.3 | 0.734023 | 0.533654 | 0.877477 | 0.016580 |
| W1 | 0.3 | 0.696073 | 0.475083 | 0.899717 | 0.017777 |
| W2 | 0.3 | 0.724471 | 0.518384 | 0.933279 | 0.020345 |
| W3 | 0.3 | 0.724807 | 0.518803 | 0.922766 | 0.019221 |

![Alpha sensitivity](figures/early_dec05_alpha.png)

## W3 shrinkage sensitivity at alpha=0.5

The implemented proposal equation is q=(n*p_local+lambda*p_global)/(n+lambda)
and w=0.05+0.95*q. Missing durations stay at q=0.5. No model mathematics changed.
All conditions use identical 116,314 relevant targets, including ten ungrouped
cold misses. The sparse band has 516 target interactions on 273 unique games;
middle/high bands have 2,395/113,393 targets on 485/1,343 unique games.

| Lambda | Recall@20 | NDCG@20 | Coverage@20 | Tail Share@20 | n<30 Recall (hits/516) | 30<=n<100 Recall | n>=100 Recall | Wall s | Origin |
|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| 0 | 0.719309 | 0.508472 | 0.692681 | 0.003620 | 0.114341 (59/516) | 0.174113 | 0.547424 | 33.872 | W2 equivalent anchor |
| 3.75 | 0.719274 | 0.508446 | 0.686211 | 0.003492 | 0.106589 (55/516) | 0.173278 | 0.547388 | 29.881 | new W3 |
| 15 | 0.719156 | 0.508310 | 0.681359 | 0.003399 | 0.104651 (54/516) | 0.169937 | 0.547282 | 33.647 | reused W3 baseline |
| 60 | 0.718866 | 0.507826 | 0.670441 | 0.003338 | 0.104651 (54/516) | 0.163674 | 0.546762 | 35.674 | new W3 |

![Lambda sensitivity](figures/early_dec05_lambda.png)

## Research questions

1. **Ordering:** fixed alpha=0.5: W0 > W2 > W3 > W1; matched-grid selections: W0 > W3 > W2 > W1. These are validation rankings, not test superiority.
2. **Coverage:** among each arm's NDCG-selected configurations, W2 has the highest coverage (0.933279). Coverage must be distinguished from tail share and relevant-target recall.
   This advantage is not universal across the full grid: W1 has the highest coverage at alpha=0.7, where every arm has severe accuracy loss.
3. **Sparse recall:** positive lambdas improving over the W2 anchor in this grid: none. This is a small, selected-validation sensitivity analysis, not confirmation of RQ2.
4. **Tradeoffs:** all four NDCG-selected alpha=0.3 configurations improve accuracy and breadth over their own alpha=0.5 baselines. Selected W2/W3 still exchange lower NDCG/Recall than W0 for higher coverage/tail share. Alpha=0.7 raises tail share to approximately 99% while accuracy collapses. Lambda=3.75 improves slightly over lambda=15, but every positive lambda loses overall NDCG and sparse hits against the lambda-zero W2 anchor. Secondary metrics never replace the primary selection criterion.
5. **Permutation control:** the prior three within-game W2_SHUF seeds gave NDCG@20 0.510462, 0.510891 and 0.509862 at alpha=0.5, above W2 0.508472 but below W0 0.514147. Preserved item weight multisets do not identify whether graph normalization, weight distribution, or duration assignment causes this pattern. Three seeds do not show playtime is useless or harmful; they were not retuned here.
6. **Scope:** filter, alpha and lambda choices all use this validation split. Existing bootstrap/Wilcoxon evidence remains exploratory; no post-tuning confirmatory test or new interval is reported. Generalization, missingness effects, sparse-group precision and selection bias remain unresolved.

## Report and verification evidence

The existing [IEEE report draft](../docs/intermediate_report_skeleton.md) is
developed in place with verified primary citations; the proposal is unchanged.
Exact execution commands and measured test/privacy closeout results are in
[reproducibility evidence](../docs/REPRODUCIBILITY.md#early-december-5-sensitivity-evidence-executed-december-4).
Private user/target arrays stay ignored under results/private/early_dec05.
The accompanying verification checks original file bytes, numerical reuse,
public path/privacy exclusions and unexpected file sizes. Runtime observations
are single local measurements, not portable/repeated hardware benchmarks.
