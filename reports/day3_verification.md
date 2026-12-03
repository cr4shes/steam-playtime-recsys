# Controlled Turbo-CF comparison verification

Scope: 12 primary validation configurations, W0/W1/W2/W3 × linear/second-order/cubic.
No real held-out test split, broad optimization or iALS was used. The submitted
proposal and existing model/evaluation/weight implementations remain unchanged.

## Measured results

[RQ1 table](rq1_preliminary.md) and
[complete registry](../results/day3_primary_comparison_1792mib.json).
All four schemes achieve their highest validation NDCG@20 with the second-order
filter. W0 has the highest NDCG@20 (0.5141474068902654); W2 has the highest
Coverage@20 (0.6926809543065103). No statistical significance is claimed.

The complete batch took 388.182 seconds; individual launch-inclusive runs took
26.138–43.501 seconds. Maximum OS peak working set was 856,051,712 bytes
(816.39 MiB); maximum private commit was 1,597,181,952 bytes (1523.19 MiB).
Every primary run passed the same 120-second/1792 MiB gate. Windows peak pagefile
usage catches private-memory peaks between samples; startup failure cleanup covers
the venv launcher's interpreter before the worker PID handshake. Monitoring uses
50 ms polling, not an OS allocation quota.

The initial 4096 MiB preflight refused to launch. The 2048 MiB diagnostic attempt
completed two W0 runs before a later available-RAM preflight refused the third.
Both registries and both completed diagnostic runs are preserved. The primary
batch restarted all 12 configurations under one uniform smaller ceiling; these
diagnostics are excluded from the RQ1 table. Model/weight settings never changed.

## Reproducibility checks

- All 12 public run records have identical four-file train/validation hashes,
  source digests, mappings, environment, evaluation policy and cohort metadata.
- Source/config hashes match the pre-launch snapshot. Code revision is based on
  `937a59f0350e0a1f8921857e16ad33a998f7836b` with uncommitted changes;
  saved module hashes identify the executed implementation.
- All 12 external primary sidecars were checked against their public SHA-256
  references. Each contains the same evaluation indices 0..49,999, and both
  per-user metric means match aggregate values within 1e-12. No raw user IDs or
  raw-ID lookup tables are exported. Two diagnostic sidecars are also preserved.
- New sidecars live outside Git in the external Day03 records. Existing Day2
  indexed numerical results stay byte-for-byte unchanged.
- 39 protected historical files (previous results/reports/configurations,
  synthetic fixtures, core model/evaluator/weights, proposal, dependency metadata
  and attributes) match their initial hashes. Git HEAD and index are unchanged.

Original W1 retains exact log(1+t/60): 59,483 zero-duration interactions have zero
graph weight. Binary ownership masking remains complete; 38 zero-weight users and
nine zero-weight items remain in the shared mappings/catalog. Missing durations
use the observed training median. W1_EPS is separate and was not included in the
12 primary configurations.

## Automated checks

- Editable environment: **93 passed**, zero failures, 15.66 seconds.
- Non-editable installed package with isolated mode and pytest source-path
  injection disabled: **93 passed**, zero failures, 14.88 seconds.
- Wheel build/local install succeeded in the verification virtual environment;
  `pip check` found no broken requirements. No new dependency was introduced.
- Git-visible privacy scan: **93 files**, zero identifier/path findings.
  Additional credential-prefix/private-key scan: zero findings. Scans are
  heuristic; raw data, environments and internal records are excluded from Git.
- `git diff --check` passed. No staged changes; parser fixture byte-preservation
  rules in `.gitattributes` are unchanged.

Commands, run configurations and output policies are described in the
[README](../README.md), [protocol](../docs/EXPERIMENT_PROTOCOL.md) and
[reproducibility guide](../docs/REPRODUCIBILITY.md). The RQ1 table is regenerated
from saved public JSON with `python -B scripts/summarize_day3.py`; it loads no data
or private sidecars and runs no model.

## Remaining research

1. Paired uncertainty/significance analysis is pending; aggregate differences
   cannot support significance claims.
2. A matched W1_EPS sensitivity comparison is needed to examine the original
   logarithm's support limitation, separately from the primary W1 baseline.
3. RQ2 group-effect analysis and any later broader tuning remain separate work.
   The present comparison applies only to fixed alpha=0.5/power=1.
4. Runtime/memory observations are single runs on a shared local Windows host,
   not repeated or portable hardware benchmarks. Private paired analysis requires
   retaining the external sidecars and their recorded hashes.
