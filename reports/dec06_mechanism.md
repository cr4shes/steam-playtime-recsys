# December 6 workload: mechanism verification

All results are **post-hoc, exploratory and validation-only**. This workload
began early on December 5; JSON UTC timestamps retain the actual execution date.
No held-out test evaluation, new tuning or change to model mathematics occurred.

Exact settings, source/input/cohort hashes, timings and private-artifact hashes:
[evidence registry](../results/dec06_evidence.json). Full aggregate precision:
[analysis record](../results/dec06_analysis.json).

## 1. Same users, disjoint targets

Turbo-CF second-order, alpha=0.5, power=1, epsilon=0.05, batch=256;
full 2,473-item training catalog, independent binary seen-item mask and stable
catalog-order score ties. W0/W2 top-20 caches are reused for metrics. Minimal
bounded full scoring supplies target ranks for these 21,223 users only;
every top-20 list agrees exactly with the prior cache in both arms.

A: observed positive validation duration >= observed training item median.
B: observed below that median, or observed zero. C: missing duration.
Training medians include observed zeros and use linear quantiles; validation
durations are never imputed. A/B/C are disjoint and cover 76,286 applicable
targets. One additional observed-positive cold-item target has no training
median, is inapplicable to this relative partition and has no catalog rank.
Thus all 76,287 targets of the fixed cohort are accounted for. No selected
known-item positive target lacks a training threshold. The cold target remains
a miss in original ownership evaluation; it is not given a fictitious rank.

**Primary means use all 21,223 users, with Recall/NDCG=0 for empty subgroup
truth.** Nonempty-user means below are a different averaging policy.

| Targets | Interactions | Nonempty / fixed users | W0 R20 | W2 R20 | Delta R20 [95% CI] | W0 N20 | W2 N20 | Delta N20 [95% CI] |
|---|---:|---:|---:|---:|---|---:|---:|---|
| engaged | 34106 | 21223 / 21223 | 0.569988 | 0.585865 | +0.015877 [+0.013400, +0.018326] | 0.356341 | 0.368568 | +0.012227 [+0.010511, +0.013938] |
| below_or_zero | 20717 | 7733 / 21223 | 0.153964 | 0.149126 | -0.004838 [-0.006280, -0.003393] | 0.085510 | 0.081489 | -0.004021 [-0.004867, -0.003203] |
| missing | 21463 | 6349 / 21223 | 0.168305 | 0.168358 | +0.000053 [-0.001105, +0.001215] | 0.105435 | 0.103751 | -0.001684 [-0.002430, -0.000937] |

### Nonempty-user means (separate estimand)

| Targets | Users | W0 R20 | W2 R20 | Delta R20 [95% CI] | W0 N20 | W2 N20 | Delta N20 [95% CI] |
|---|---:|---:|---:|---|---:|---:|---|
| engaged | 21223 | 0.569988 | 0.585865 | +0.015877 [+0.013400, +0.018326] | 0.356341 | 0.368568 | +0.012227 [+0.010511, +0.013938] |
| below_or_zero | 7733 | 0.422550 | 0.409273 | -0.013276 [-0.017230, -0.009306] | 0.234680 | 0.223645 | -0.011035 [-0.013303, -0.008790] |
| missing | 6349 | 0.562599 | 0.562777 | +0.000177 [-0.003837, +0.004077] | 0.352440 | 0.346811 | -0.005628 [-0.008071, -0.003129] |

### Direct target-rank movement

Ranks are 1-based among all unseen training-catalog items, before truncating
to top-20. Delta = W2 rank minus W0 rank; negative means improvement.
These are target interaction counts, not independent users or unique games.

| Targets | Improved / worse / tied | Delta rank min / p10 / p25 / median / p75 / p90 / max | W0 / W2 hits20 | Gained / lost | Net hits |
|---|---:|---|---:|---:|---:|
| engaged | 16995 / 8643 / 8468 | -838 / -28 / -7 / 0 / 1 / 7 / 1450 | 16587 / 17167 | 988 / 408 | +580 |
| below_or_zero | 9026 / 8958 / 2733 | -539 / -23 / -6 / 0 / 5 / 25 / 731 | 7417 / 7149 | 392 / 660 | -268 |
| missing | 9354 / 8141 / 3968 | -380 / -15 / -4 / 0 / 3 / 14 / 536 | 8843 / 8916 | 448 / 375 | +73 |

Full W0/W2 rank distributions (including medians) are in the analysis JSON.
Physical rank movement and changed top-20 hits are measured directly; NDCG
alone is not used to infer promotion/demotion. Subgroup NDCGs have different
ideal DCG denominators and do not add to ownership NDCG. Fixed-user means
and nonempty-user means likewise must not be mixed.

The cohort is **outcome-defined**: inclusion depends on observed validation
engagement. Keeping users identical across A/B/C removes changing-user
denominators within this comparison, but does not make the cohort independent
of relevance or establish a pre-existing user type or causal mechanism.

## 2. Recommended-item training-playtime proxy

Across each arm's original 50,000 users and 1,000,000 top-20 slots, pool
log1p(m_i), where m_i is that game's observed training median in minutes.
Report exp(mean(log1p(m_i)))-1. This is a recommendation-slot-weighted
geometric-scale quantity in minutes, including zero medians. Undefined
medians are excluded and counted, never replaced by zero. All 23 games
without observed training medians remain candidate items. The JSON also
reports a separately labelled user-weighted mean for reproducibility.

| Arm | Mean log1p(minutes) | Geometric-scale minutes | Valid slots | Excluded slots |
|---|---:|---:|---:|---:|
| W0 | 5.469089 | 236.244 | 999979 | 21 |
| W1 | 5.837968 | 342.082 | 999976 | 24 |
| W2 | 5.442819 | 230.093 | 999972 | 28 |
| GLOBAL | 5.704971 | 299.357 | 999978 | 22 |

This is an observational training-playtime proxy, not intrinsic game length,
completion time or causal evidence for H60. Original H60 results are preserved.

## 3. Training-only observability strata

For each original warm validation user, observed training durations / all
observed training ownership interactions defines these exhaustive, disjoint
bands. Recorded zero counts as observed; missing duration does not. Original
ownership relevance, all 50,000 users and the same W0/W2 rankings are retained.

| Training observability | Users | W0 ownership N20 | W2 ownership N20 | Delta N20 [95% CI] | Median training history size |
|---|---:|---:|---:|---|---:|
| observed_fraction<=0.5 | 17208 | 0.639216 | 0.638107 | -0.001110 [-0.002674, +0.000436] | 7 |
| 0.5<observed_fraction<=0.9 | 19501 | 0.459074 | 0.459105 | +0.000030 [-0.001727, +0.001802] | 15 |
| observed_fraction>0.9 | 13291 | 0.433025 | 0.413065 | -0.019959 [-0.023008, -0.016952] | 8 |

Strata use training only, but differences remain associations: history size,
item composition and missingness mechanisms can also vary. This does not
attribute a causal effect exclusively to observability.

## Bootstrap settings and limits

10,000 whole-user paired percentile bootstrap resamples, PCG64 seed20261204,
batch16, 95% pointwise intervals, linear quantiles. Fixed-cohort subgroup
draws are shared across all three categories/arms/metrics; empty users remain.
Nonempty categories and training strata resample users within their own
reported population, using the same declared RNG settings. Models, training,
item thresholds and rankings are fixed; shared-item, training and shuffle-seed
uncertainty are not estimated. No new Wilcoxon tests or adjusted p-values are
computed. These post-hoc validation intervals are not confirmatory or
simultaneous, and do not repair filter/target selection bias.

## Reproduction and student handoff

The four guarded jobs (prepare, W0 full ranks, W2 full ranks, analysis) use
120s / 1792MiB limits with the existing available-RAM preflight. Timings
include reading/checking saved inputs; they are not isolated speed benchmarks.

| Job | Worker seconds | Parent wall seconds | Peak private / working-set MiB |
|---|---:|---:|---:|
| prepare | 20.898 | 27.525 | 1451.71 / 668.41 |
| W0 | 39.555 | 46.317 | 1454.63 / 712.73 |
| W2 | 42.237 | 48.984 | 1487.10 / 780.49 |
| analysis | 17.822 | 24.572 | 200.00 / 187.07 |

Commands from the repository root:

```powershell
.\.venv-clean\Scripts\python.exe -B scripts/dec06_mechanism.py --config configs/dec06_mechanism.json --phase prepare --private-dir results/private/dec06_mechanism --log-dir ../_internal_project_records/2026-12-06_mechanism/logs
.\.venv-clean\Scripts\python.exe -B scripts/dec06_mechanism.py --config configs/dec06_mechanism.json --phase ranks --private-dir results/private/dec06_mechanism --log-dir ../_internal_project_records/2026-12-06_mechanism/logs
.\.venv-clean\Scripts\python.exe -B scripts/dec06_mechanism.py --config configs/dec06_mechanism.json --phase analysis --private-dir results/private/dec06_mechanism --log-dir ../_internal_project_records/2026-12-06_mechanism/logs
.\.venv-clean\Scripts\python.exe -B scripts/summarize_dec06.py --check
```

Output names are exclusive and populated: do not overwrite them. Public
summary regeneration uses `scripts/summarize_dec06.py --render-only` and
requires only the committed aggregate JSON, not raw data or private sidecars.
Indexed per-user metrics and per-target ranks remain ignored under
`results/private/dec06_mechanism/`.

Student edits: [correction/evidence sheet](../docs/INTERMEDIATE_REPORT_CORRECTIONS.md).
Final-test choices remain a [draft lock](../docs/PROTOCOL_LOCK_DRAFT.md);
[schedule](../docs/RESEARCH_SCHEDULE_DEC05.md). No test access is authorized.
