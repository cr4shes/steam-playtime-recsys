# RQ1 preliminary controlled Turbo-CF comparison

Public registry: [day3_primary_comparison_1792mib.json](../results/day3_primary_comparison_1792mib.json).
Validation only; no statistical significance is claimed.

Fixed alpha=0.5, power=1, c=60 minutes, lambda=15, epsilon=0.05,
batch size=256 and K={10,20}. Each W0–W3 arm receives three filters.
All runs use identical source/input/mapping hashes, 50,000 warm validation
users, 2,473 training-catalog candidates, independent binary ownership
masking and stable training-catalog tie breaking. Cold-item targets remain
misses. Coverage@20 is distinct recommended items / 2,473.

Wall time includes fresh-process startup, data loading and output. Peak
working set and peak private commit are different Windows memory measures.
Private peak below is the maximum of sampled private memory and OS peak
pagefile usage, including the final worker snapshot.

| Weight | Filter | Recall@20 | NDCG@20 | Coverage@20 | Wall s | Peak working set MiB | Peak private MiB |
|---|---|---:|---:|---:|---:|---:|---:|
| W0 | linear | 0.683700 | 0.485360 | 0.520016 | 31.440 | 723.43 | 1451.08 |
| W0 | second-order | 0.720465 | 0.514147 | 0.615042 | 26.491 | 733.54 | 1451.90 |
| W0 | cubic | 0.677239 | 0.480076 | 0.500202 | 26.728 | 815.67 | 1522.56 |
| W1 | linear | 0.651869 | 0.445695 | 0.560049 | 32.594 | 721.06 | 1450.83 |
| W1 | second-order | 0.684289 | 0.471099 | 0.669632 | 26.138 | 733.26 | 1451.17 |
| W1 | cubic | 0.646276 | 0.441117 | 0.533360 | 27.630 | 816.39 | 1523.19 |
| W2 | linear | 0.684225 | 0.481636 | 0.576223 | 33.130 | 776.09 | 1486.59 |
| W2 | second-order | 0.719309 | 0.508472 | 0.692681 | 29.015 | 776.03 | 1487.37 |
| W2 | cubic | 0.677845 | 0.476662 | 0.560453 | 28.804 | 815.10 | 1521.52 |
| W3 | linear | 0.683862 | 0.481394 | 0.567732 | 43.501 | 783.48 | 1485.94 |
| W3 | second-order | 0.719156 | 0.508310 | 0.681359 | 39.192 | 783.30 | 1485.54 |
| W3 | cubic | 0.677752 | 0.476490 | 0.549131 | 42.466 | 814.80 | 1521.43 |

## Strongest filter within each arm

Selection uses validation NDCG@20; an exact tie chooses the lower filter order.

| Weight | Filter | Recall@20 | NDCG@20 | Coverage@20 |
|---|---|---:|---:|---:|
| W0 | second-order | 0.720465 | 0.514147 | 0.615042 |
| W1 | second-order | 0.684289 | 0.471099 | 0.669632 |
| W2 | second-order | 0.719309 | 0.508472 | 0.692681 |
| W3 | second-order | 0.719156 | 0.508310 | 0.681359 |

The highest observed NDCG@20 is W0 with the second-order filter. This describes this fixed-parameter validation comparison only.

## Interpretation and limitations

W1 remains the original log(1+t/60) baseline. Its 59,483 zero-minute
interactions receive zero graph weight: 3,549,464 of 3,608,947 observed
training interactions enter its weighted graph. Binary seen-item masking
still includes every owned training item. The 1,314,514 missing durations
use the observed global training median before the log transform.
W1 leaves 38 training users and 9 training items with zero total weight;
these stay in the common mapping/catalog rather than being removed.
W0/W2/W3 retain all observed training interactions. W1_EPS=max(W1,0.05)
is a separate sensitivity variant; it was not run in this primary comparison.
The W1 comparison therefore includes a support difference as well as a
weight-shape difference. W1_CAL is omitted as a redundant global scale arm.

Each primary run has a 120-second and 1792 MiB ceiling. The initial 4096 MiB
[preflight](../results/day3_primary_comparison.json) was refused before
data loading because it exceeded half the available physical RAM;
its zero-run record is preserved. A subsequent
[2048 MiB attempt](../results/day3_primary_comparison_2048mib.json) passed
two W0 runs before the same available-RAM preflight blocked the third.
Both diagnostic runs remain saved and are excluded from this table.
The complete primary batch was restarted with the same 1792 MiB limit
for all 12 configurations; no model or weight parameters changed.

Full configurations, four train/validation file hashes, environment,
phase timings and source digests are in the registry and referenced run JSON.
User-aligned sidecars remain outside Git under
`_internal_project_records/Day03/paired_metrics/primary_1792mib/`; public records contain
relative references, SHA-256 hashes and one shared cohort digest.

No real held-out test data, broad hyperparameter search, iALS or paired
significance analysis was used. Runtime numbers are single local observations,
not repeated hardware benchmarks. RQ2 group effects and W1_EPS comparisons
remain separate follow-up work.
