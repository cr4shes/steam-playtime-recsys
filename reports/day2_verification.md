# December 3 experimental infrastructure verification

Intermediate-report deadline: **December 11, 2026**. The submitted Proposal v5 is unchanged.
These are benchmark and integration checks, not a completed filter/weight tuning study.

## Automated verification

- Development environment: **76 passed**, no final failures (7.25 s on the final development run).
- Rebuilt non-editable package, isolated mode and pytest source-path injection disabled: **76 passed** (12.96 s).
- `pip check`: no broken requirements. No new third-party dependency was introduced.
- Tests cover W1_EPS zero/missing policies, stable user indices, group denominators/empty groups, cache reuse/invalidation, scalar Turbo-CF references and resource-monitor failure paths.
- Source/input hashes, user means and alignment were independently checked against the saved JSON arrays.
- Original result JSON, figures, parser fixtures, data audit, dependency files and proposal checksums remain unchanged.

## Local W3 cubic benchmark

Effective settings: W3, alpha=0.5, power=1, filter=3, batch=256, c=60 minutes, lambda=15, epsilon=0.05.
Only the four train/validation files were loaded. The enriched run also saves per-user metrics and RQ2 groups.

| Measurement | Observed value |
|---|---:|
| Worker wall time | 30.979 s |
| Launch-inclusive wall time | 34.046 s |
| Graph construction | 1.162 s |
| Polynomial filtering | 0.451 s |
| Batch scoring | 1.328 s |
| Evaluation excluding scoring | 15.092 s |
| OS peak working set | 854,712,320 bytes (815.12 MiB) |
| Sampled peak private memory | 1,595,527,168 bytes (1521.61 MiB) |

Resource gate passed: 120 s limit and 4 GiB ceiling. Windows GetProcessMemoryInfo measures the actual worker, not its launcher.
Absolute peak working set and private committed memory are different measurements. Sampling interval is 50 ms.
The approximately 28 s/851 MB external figure is an unverified reference, not the local result.

Records: [current enriched benchmark](../results/day2_cost_benchmark_enriched.json),
[corrected pre-extension benchmark](../results/day2_cost_benchmark_verified.json), and
[initial diagnostic](../results/day2_cost_benchmark.json). The initial record retains its observed numbers
but explicitly flags its launcher-based sampled-private-memory field as invalid. Worker-reported wall/OS peak values remain recorded.

## W1 and user-level output

Original W1 remains log(1+t/c), including exact zero graph weights for zero durations.
W1_EPS is the separate sensitivity max(W1, w1_floor), default 0.05. Both impute missing durations
from the global observed training median before transformation; ownership masking is independently binary.
The real W1_EPS smoke retains all **3,608,947** interactions, including **59,483** observed zero-minute records and **1,314,514** missing durations.

Three metric sidecars each contain 50,000 evaluation indices plus Recall@20/NDCG@20 arrays.
All have the same cohort digest and four input hashes; their means exactly equal the aggregate metrics.
They contain no raw Steam IDs or lookup tables. They are pseudonymous numerical evidence, not irreversible anonymization.

| Targeted run | Recall@20 | NDCG@20 |
|---|---:|---:|
| day2_W3_cubic_enriched | 0.67775229 | 0.47649040 |
| day2_mostpopular_W0 | 0.45804508 | 0.22326503 |
| day2_turbocf_W1_EPS_linear | 0.65308030 | 0.44674164 |

The two-model smoke is in [its complete registry](../results/day2_integration_smoke.json).
Different filters/weights here are not an equal-budget efficacy comparison.

## RQ2 infrastructure

| Observed training durations | Catalog items | Warm validation targets |
|---|---:|---:|
| n_lt_30 | 599 | 516 |
| n_30_99 | 530 | 2395 |
| n_ge_100 | 1344 | 113393 |

Ten cold-item validation targets are ungrouped for RQ2 and remain misses overall.
Every group uses the same full-catalog rankings. Group recall is micro relevant-item recall;
coverage uses the group catalog size. These are separate from overall macro user NDCG.

## Sweep preparation and pending work

The planning command declares 3 filters for each W0/W1/W2/W3 arm plus W1_EPS: 15 configurations.
It loads no dataset and runs no model. W1_CAL is excluded because pure positive scaling is redundant for Turbo-CF.
The runner loads data once and reuses one active matrix/immutable graph/polynomial cache, with explicit key invalidation.
Grid execution remains disabled until per-run timeout/memory enforcement is integrated. **No full grid was launched.**
Pending: controlled filter comparison, broader tuning, iALS, paired significance, group-effect interpretation and final test evaluation.
The [intermediate-report skeleton](../docs/intermediate_report_skeleton.md) has evidence links and pending labels.

## Exact reproduction and verification commands

```powershell
.\.venv-clean\Scripts\python.exe -B -m gamerel.benchmark --config configs/day2_cost_benchmark.json --output results/day2_cost_benchmark.json
.\.venv-clean\Scripts\python.exe -B -m gamerel.benchmark --config configs/day2_cost_benchmark.json --output results/day2_cost_benchmark_verified.json
.\.venv-clean\Scripts\python.exe -B -m gamerel.benchmark --config configs/day2_cost_benchmark_enriched.json --output results/day2_cost_benchmark_enriched.json
.\.venv-clean\Scripts\python.exe -B -m gamerel.validation --config configs/day2_integration_smoke.json --output results/day2_integration_smoke.json
.\.venv-clean\Scripts\python.exe -B -m gamerel.sweep --config configs/day2_filter_sweep.json
.\.venv-clean\Scripts\python.exe -B -m pytest -p no:cacheprovider
.\.venv-verify\Scripts\python.exe -B -m pip install --no-build-isolation --no-deps .
.\.venv-verify\Scripts\python.exe -I -B -m pytest -p no:cacheprovider -o pythonpath=
.\.venv-verify\Scripts\python.exe -I -B -m pip check
.\.venv-clean\Scripts\python.exe -B -m gamerel.privacy
```

Outputs are preserved and the runner refuses overwriting; choose a fresh output path when reproducing.
The first two benchmarks describe earlier measured code snapshots; the enriched record identifies the current source hashes.
