# Game-Relative Playtime Weighting for Steam Game Recommendation

M.Sc. term project, Recommendation Systems (Asst. Prof. Resul Tugay), Atatürk University.
Author: Dinç Çelik.

Development of the scaffold, code and documentation used AI assistance. Automated
tests and saved validation records document the verified behavior.

Total Steam playtime is an implicit-feedback signal, but the same number of hours means different
things in different games: in the released data, ten hours sits at about the **87th percentile for
Portal** but the **14th for Skyrim**. This project tests whether turning playtime into a
**within-game percentile** (and a shrinkage-stabilized version of it) is a better input weight for
the training-free graph-filtering recommender **Turbo-CF** (SIGIR 2024) than binary or globally
log-scaled weights.

- **RQ1.** Do game-relative percentile weights improve top-K held-out game recommendation over
  binary and globally log-scaled weights?
- **RQ2.** Does shrinkage help games with few observed durations, and how do effects vary with
  popularity and median playtime?

| scheme | input weight |
|---|---|
| W0 | binary interaction (1) |
| W1 | globally log-scaled playtime |
| W2 | game-relative mid-rank percentile (as in SCGRec, WWW 2022) |
| W3 | shrinkage-stabilized game-relative percentile (proposed) |

Sensitivity variant `W1_EPS` applies a declared positive floor to original W1.
Original W1 remains the primary logarithmic baseline. `W1_CAL` remains a separate
scale control; it is excluded from the Turbo-CF filter sweep because a constant
positive rescaling leaves the normalized graph/rankings unchanged in exact arithmetic.

Baselines: MostPop, binary Turbo-CF, implicit ALS. Metrics: Recall@10/20 and NDCG@10/20 over the
full catalog with a binary seen-item mask, plus coverage, tail share and paired significance tests.

## Status

Experimental methods are specified in [`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md).
Planned research is described in [`docs/RESEARCH_PLAN.md`](docs/RESEARCH_PLAN.md).

| component | status |
|---|---|
| Data download and parser (cut-off training files, `\N` durations) | implemented |
| Data contract checks: duplicates, leakage, negative durations ([`docs/DATA_CONTRACT.md`](docs/DATA_CONTRACT.md)) | implemented and tested |
| Data audit reproducing key dataset statistics in the proposal ([`reports/data_audit.md`](reports/data_audit.md)) | recorded |
| Full-catalog evaluator, MostPopular and ItemKNN | implemented; train/validation-only runner |
| W0–W3, W1_EPS sensitivity and separate W1_CAL scale control | implemented and tested |
| Turbo-CF | CPU equations and three filters independently checked; validation smoke configuration available |
| Per-user metrics and observed-playtime item groups | implemented; pseudonymous indices and full-catalog group metrics |
| Controlled filter comparison | fixed alpha/power, three filters per primary scheme; isolated per-run resource guards |
| Paired analysis, RQ2, W2_SHUF and W1_EPS | matched second-order validation evidence; exploratory intervals/tests and private target alignment |
| Matched alpha and W3 lambda sensitivity | bounded grids completed; verified reuse, negative outcomes and two scientific figures |
| iALS baseline and second-backbone check | W0/W3 feasibility records preserved; W3 completed but missed runtime headroom; campaign remains NO-GO pending policy/guard review |
| Sensitivity analyses, significance tests, demo | planned |

## Data

Public Steam files released with CPGRec (WWW 2024), derived from the 2013–2014 crawl of
O'Neill et al. (IMC 2016). The data is not stored in this repository.

| split | users | games | interactions | > 0 min | 0 min | missing |
|---|---:|---:|---:|---:|---:|---:|
| train | 149,377 | 2,473 | 3,608,947 | 61.9% | 1.6% | 36.4% |
| valid | 50,000 | 2,110 | 116,314 | 59.6% | 4.2% | 36.2% |
| test | 50,000 | 2,115 | 116,314 | 59.6% | 4.2% | 36.2% |

The released training files are cut off at a fixed size; only users whose game and time lines are
both complete are used. See the audit for joins, sparsity, popularity and duration details.

![Ten hours: high for Portal, low for Skyrim](reports/figures/game_relative_playtime_example.png)

## Quick start (Windows PowerShell, CPython 3.13)

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip install --no-build-isolation --no-deps -e .
.\.venv\Scripts\python.exe -B -m pytest -p no:cacheprovider
.\.venv\Scripts\python.exe -B -m gamerel.privacy
.\.venv\Scripts\python.exe -B -m gamerel.validation --config configs/day1_validation.json --output results/day1_validation.json
```

Use the environment executable directly; activation and execution-policy changes
are unnecessary. No system-wide packages are required. The lock records the validated Windows
CPython 3.13 environment; other platforms/Python versions are not yet verified.

The validation runner requires the four existing train/validation files under
`data/raw/cpgrec_steam`. It does not open or require test files. Dataset download
is a separate, explicit setup step (`scripts/download_data.py`), not part of
reproduction. `scripts/run_audit.py` is an **all-split integrity audit**, separate
from the train/validation development runner.

Every result records effective parameters, source/input/mapping hashes, environment
versions, weight distributions and execution times. Config data paths are relative
to the config file. Models are deterministic; ties follow training catalog order.
See [`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md),
[`reports/validation_reconciliation.md`](reports/validation_reconciliation.md) and
[`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md).

MostPopular is binary interaction count. ItemKNN is an additional diagnostic
baseline, not Turbo-CF. W1 is the proposal's original `log(1 + minutes/c)`;
`W1_CAL` is a separately named training-mean calibration. Neither adds epsilon to W1.
`W1_EPS` uses `max(log(1 + minutes/c), w1_floor)` with default floor 0.05.
Zero-duration graph weights are zero under W1 and positive under W1_EPS; both use
the same separate binary ownership mask and training-median missing-duration policy.

New validation configs may set `save_per_user` and `item_groups` in `evaluation`.
Indexed metric sidecars contain no raw user identifiers; pair models only after
checking identical cohort and input hashes. New sidecars must stay untracked;
pass `--private-dir` when saving them. Ignored `results/private/` is also supported
for new research outputs; forced tracking is rejected. Historical committed sidecars are preserved.
See [the protocol](docs/EXPERIMENT_PROTOCOL.md).
The planning command performs no data loading or experiments:

```powershell
.\.venv\Scripts\python.exe -B -m gamerel.sweep --config configs/day2_filter_sweep.json
```

The Day 3 primary comparison uses 12 configurations (W0–W3, three filters each)
and no sensitivity arm. To reproduce it, choose a new output name and an external
private directory, preserving existing results:

```powershell
.\.venv\Scripts\python.exe -B -m gamerel.sweep --config configs/day3_primary_sweep.json --execute --output results/day3_reproduction.json --private-dir ..\_internal_project_records\Day03\reproduction_metrics --timeout-seconds 120 --memory-limit-mib 1792
```

Execution permits only one alpha and power with all three filters. Each run uses
a fresh guarded process, includes loading, and stops the comparison on failure.
The fixed memory budget must also fit within half the available physical RAM.

The December 4 analysis uses the existing second-order user metrics and a matched
eight-run batch for item groups, Tail Share, W1_EPS and three W2_SHUF controls:

```powershell
.\.venv\Scripts\python.exe -B -m gamerel.research_analysis --config configs/dec04_analysis.json --rq1-only --output results/reproduction_rq1.json
.\.venv\Scripts\python.exe -B -m gamerel.sweep --validation-config configs/dec04_validation.json --execute --output results/reproduction_dec04.json --private-dir results/private/reproduction_dec04 --timeout-seconds 120 --memory-limit-mib 1792
```

For full paired/RQ2 reproduction, copy the analysis config and point its research
registry to the new output (paths resolve relative to the config). Run
`gamerel.research_analysis` without `--rq1-only`, supplying a new `--output` and
`--private-dir results/private/...`. Existing outputs are never overwritten.
Settings, results, uncertainty and limitations: [research fact sheet](reports/dec04_fact_sheet.md).

## iALS development slice

The submitted intermediate report is closed. The separate second-backbone work
uses Hu--Koren--Volinsky implicit ALS: binary ownership supplies preference,
duration weights supply confidence, and unobserved pairs remain in the objective.
The float64 direct solver and runner integration have independent small-matrix
tests. One rank-16/two-iteration full-training W0 profile passed its resource gate;
other settings, convergence and validation accuracy remain unverified. No new
dependency is required. See [the contract](docs/EXPERIMENT_PROTOCOL.md) and
[the December 12--16 plan](docs/RESEARCH_PLAN.md).

This configuration uses **synthetic fixtures only**. Choose a new output filename
if an earlier smoke output exists:

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests/test_ials.py
.\.venv\Scripts\python.exe -B -m gamerel.validation --config configs/ials_toy.json --output outputs/ials_toy.json --private-dir results/private/ials_toy
```

The existing benchmark supports `--training-only` iALS profiling with a supervised
startup channel, train-only loader and fixed 120 s / 1792 MiB limits. It never
scores validation. Unsupervised real-data iALS validation is blocked; the normal
runner only permits the verified bundled synthetic fixture without a guard.
Git-less source ZIPs use a checked source-layout fallback and the same exact
fixture hashes; arbitrary dataset paths receive no exemption. Memory monitoring
is sampled termination protection, not a hard OS allocation quota.
The primary iALS comparison is mean_observed confidence calibration; none remains
a separate fixed-setting sensitivity. iALS rejects W1_CAL and weight_scale!=1.
See the protocol for the predeclared policy and run this profile only when a new
bounded measurement is explicitly intended (existing outputs are never overwritten):

```powershell
.\.venv\Scripts\python.exe -B -m gamerel.benchmark --training-only --config configs/ials_training_profile.json --output results/ials_training_profile_dec12.json --timeout-seconds 120 --memory-limit-mib 1792
```

No test access or W0--W3 tuning campaign is authorized by this profile.
The December 12 milestone label is distinct from its actual December 11 policy
declaration/execution timestamps; the original records remain unchanged.

The same supervisor also supports explicit `--ials-validation` with a distinct
purpose-bound approval and a single-use internal capability. Its isolated
end-to-end check uses only the tiny bundled fixture:

```powershell
.\.venv\Scripts\python.exe -B -m gamerel.benchmark --ials-validation --config configs/ials_guarded_toy.json --output outputs/guarded_validation/synthetic_validation.json --private-dir results/private/guarded_validation_toy --timeout-seconds 120 --memory-limit-mib 1792
```

Choose unused output/private artifact names for a repetition. Only records with
`status=completed`, `validation_result_valid=true` and a passing resource gate
are complete. `selection_eligible=false`: these are feasibility runs, excluded
from model selection. Pending/failed outputs and their private sidecars must not
be consumed as successful comparisons.
The authorized Steam W0 smoke completed on December 14, 2026; its original
configuration is `configs/ials_validation_smoke.json` and its public record is
[`results/ials_validation_smoke_W0.json`](results/ials_validation_smoke_W0.json).
Its two-iteration metrics remain excluded from model selection.
The [ten-iteration W3 checkpoint](results/ials_W3_ten_iteration_feasibility.json)
also completed, but its 102.2309 s parent time missed the original 100 s readiness
target. That readiness failure remains **NO-GO**, with selection_eligible=false.
[`configs/ials_equal_budget_proposed.json`](configs/ials_equal_budget_proposed.json)
is a **PROPOSED, non-executable design manifest**, not execution approval.
The [research plan](docs/RESEARCH_PLAN.md#december-14-equal-budget-ials-design--proposed)
defines the unchanged 16-candidate grid. The
[resource-policy decision and campaign design](docs/IALS_CAMPAIGN_DECISION.md)
compares prospective alternatives; its 150/120-second recommendation is not
approved or implemented. A reviewed research-campaign guard purpose is still
required for selection-eligible runs. No campaign has been executed.

## Repository layout

```
src/gamerel/      parsing, integrity, weights, models, evaluation, Turbo-CF, validation runner, privacy
scripts/          optional download and all-split audit entry points
configs/          declared baseline, scale-control and Turbo-CF smoke experiments
tests/            unit/integration/reference tests with synthetic fixture files
results/          aggregate validation JSON; raw/private outputs excluded
reports/          historical data audit, figures and validation reconciliation
docs/             approved proposal, data contract, protocol, reproduction guide, research plan and reference provenance
```

## Course timeline

The [early December 5 study](reports/early_dec05_sensitivity.md) was executed on
December 4. It preserves fixed-alpha comparisons separately from matched-grid
selections. The canonical intermediate-report manuscript is
[report/main.tex](report/main.tex), with its
[build and presentation guide](report/README.md) and
[student academic-revision checklist](report/STUDENT_REVISION.md).
The earlier [Markdown manuscript](docs/intermediate_report_skeleton.md) and
[ReportLab PDF](docs/intermediate_report_draft.pdf) are preserved
historical/provisional fallbacks; edit the canonical LaTeX source for current work.

Proposal Nov 4 · Intermediate report December 11, 2026 · Demo, presentation
and all code Dec 23 · Presentations Dec 23–30 · Final report Jan 2.

## References

Hu, Koren, Volinsky, ICDM 2008 (implicit ALS) · Yang et al., WWW 2022 (SCGRec) ·
Li et al., WWW 2024 (CPGRec) and TOIS 2026 (CPGRec+) · Park, Shin, Shin, SIGIR 2024 (Turbo-CF) ·
Krichene and Rendle, KDD 2020 (sampled metrics) · O'Neill et al., IMC 2016 (Condensing Steam).
