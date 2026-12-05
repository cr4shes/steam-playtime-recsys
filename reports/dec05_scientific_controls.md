# December5 spectral diagnosis and percentile controls

All results below are local measurements. No held-out test input, broad tuning,
manuscript rewrite or replacement of accepted model mathematics occurred.

Base HEAD: `8468317`. Full configurations, source/input hashes, solver settings,
all2473 eigenvalues per graph, private artifact hashes and measured resource
gates are linked by [the evidence registry](../results/dec05_evidence.json).

## Full training-item spectra

W0/W2; power1 and second-order filtering. Popularity correlations use the same
canonical first256 warm validation users, without scoring other users.

| Weight | Alpha | Maximum eigenvalue | Eigenvalues >2 | f(maximum) | Popularity/mean eligible score Spearman |
|---|---:|---:|---:|---:|---:|
| W0 | 0.3 | 0.849717491 | 0 | 0.977415167 | 0.984152 |
| W0 | 0.5 | 1.000000000 | 0 | 1.000000000 | 0.961754 |
| W0 | 0.7 | 22.329152830 | 9 | -453.932760457 | -0.963650 |
| W2 | 0.3 | 0.811106472 | 0 | 0.964319235 | 0.982571 |
| W2 | 0.5 | 1.000000000 | 0 | 1.000000000 | 0.964468 |
| W2 | 0.7 | 22.526051728 | 10 | -462.370903009 | -0.964145 |

Alpha0.5 has spectral radius1 for both nonempty weighted graphs under
D_U^(-1/2) R D_I^(-1/2). This degree normalization differs from explicitly
dividing P by its measured spectral radius. Original Turbo-CF does not apply
that extra operation. At alpha0.7, f(t)=2t-t^2 is negative on9/10 modes
above2. Local W0 maxima0.849717/1/22.329153 agree with the approximate
independent reference0.85/1/22.33; no material deviation was found at that
reported precision. No external run/configuration hashes were supplied.
A universal alpha restriction is not established by these dataset-specific spectra.

## Full-validation causal diagnostic controls

All50000 warm users,2473 training-catalog candidates,116314 relevant targets,
binary seen masking, stable catalog-order ties, batch256, K10/20. Ten cold
targets remain misses. Alpha0.7 and W0 are fixed in this table.

| Variant | Recall@20 | NDCG@20 | Coverage@20 | Tail Share@20 |
|---|---:|---:|---:|---:|
| Original second-order (preserved) | 0.017207 | 0.015412 | 0.737161 | 0.989848 |
| original_linear | 0.631136 | 0.444396 | 0.308532 | 0.000267 |
| spectral_rescale | 0.668723 | 0.471665 | 0.350586 | 0.000382 |

The rescaled variant uses f(P/lambda_max(P)), without changing the scoring
history or masks. It is a diagnostic counterfactual, not original Turbo-CF.
Original linear filtering also recovers much of the lost accuracy. Together
with the spectrum and previous256-user score diagnosis, this supports excessive
negative polynomial amplification as the mechanism. The near99% tail share is
a pathological filter outcome, not evidence of desirable long-tail quality.
Neither control exceeds original W0alpha0.5 NDCG0.514147. No tuning or new
significance inference was performed. Local NDCG values0.471665/0.444396 agree
with the rounded independent previews0.4717/0.4444.

## Finite global-percentile endpoint at alpha0.5

| Weight/control | Recall@20 | NDCG@20 | Coverage@20 | Tail Share@20 | Sparse/middle/dense hits@20 |
|---|---:|---:|---:|---:|---|
| W0 | 0.720465 | 0.514147 | 0.615042 | 0.002808 | 59/412/62014 |
| W1 | 0.684289 | 0.471099 | 0.669632 | 0.003652 | 47/275/56416 |
| W2 | 0.719309 | 0.508472 | 0.692681 | 0.003620 | 59/417/62074 |
| W3_GLOBAL_1E9 diagnostic | 0.701602 | 0.492056 | 0.623130 | 0.003023 | 50/332/58886 |

Group target denominators remain516/2395/113393, on273/485/1343 unique games;
10 cold targets are ungrouped misses. All groups rank the same full catalog.
At lambda1e9 the maximum weight deviation from a pure training global-midrank
reference is 1.358985901e-05, below the analytic bound
4.44265723e-05 plus1e-7 float32 rounding.
Missing durations remain exactly0.525; all ownership graph weights remain
positive/finite. This is a finite-lambda approximation, not an exactly infinite
control. Its0.492056 NDCG and50/332/58886 group hits reproduce the independent
preview locally. W2 exceeds this global endpoint in NDCG and group hits, but
still trails W0 overall. This supports a difference between local and global
percentile operationalizations under the fixed protocol. It does not prove
that precise duration-to-user assignment is useful: W2_SHUF preserves each
game weight multiset and gave higher NDCG than W2 in three prior seeds.
Weight shape/degree effects and assignment effects must remain distinct.

## Unrecovered played-only claim

No verified played-only W2-minus-W0 result could be recovered
from available prior scientific outputs/research records. Subgroup/target rules,
denominators, model settings, metrics and predeclared status remain unverified.
No substitute subgroup experiment was run; omit this claim from the manuscript.
Restricting relevance to positive-duration validation outcomes changes the
estimand and can change the user cohort. A post-hoc conditional result would
not establish full-validation RQ1 superiority.

## Reproduction and manuscript handoff

Exact execution commands (from the repository root):

```powershell
.\.venv-clean\Scripts\python.exe -B scripts/dec05_controls.py --config configs/dec05_spectral.json --output-dir results/dec05_spectra --private-dir results/private/dec05_controls --log-dir ../_internal_project_records/2026-12-05_spectral_controls/spectral_logs
.\.venv-clean\Scripts\python.exe -B scripts/dec05_controls.py --config configs/dec05_controls.json --output-dir results/dec05_controls --private-dir results/private/dec05_controls --log-dir ../_internal_project_records/2026-12-05_spectral_controls/control_logs
.\.venv-clean\Scripts\python.exe -B scripts/summarize_dec05.py
```

Do not overwrite populated output paths. The summary can be checked read-only
with `scripts/summarize_dec05.py --check`. Independent model replications must
choose fresh output/private/log directories. Six spectra
and three controls used120s/1792MiB per run with the existing available-RAM gate.
The student-facing [correction sheet](../docs/INTERMEDIATE_REPORT_CORRECTIONS.md)
and [schedule/protocol-lock checklist](../docs/RESEARCH_SCHEDULE_DEC05.md)
provide the next steps. The report source and five-page PDF remain unchanged.

## December5 verification

Development:248 tests passed in18.65s. Non-editable isolated installation,
source-path injection disabled:248 passed in23.61s; dependency check passed.
Privacy:162 public files, zero findings; additional credential/path checks
and all six private user/target artifact exclusions passed. Old result files,
model source, Proposal v5 and manuscript source/PDF remain byte-identical.
All nine guarded runs passed without experiment failures or retries; maximum
wall35.222s and peak private/working memory1518.36MiB. No test-split access.
