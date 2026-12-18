# Game-Relative Playtime Weighting for Steam Game Recommendation

M.Sc. term project, Recommendation Systems (Asst. Prof. Resul Tugay), Atatürk University.
Author: **Hacı Dinç Çelik**, Computer Engineering, Atatürk University.

AI tools assisted software development, experimental analysis, manuscript drafting
and language editing. Automated tests and saved validation records document checked
behavior; they do not substitute for the author's academic review.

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
| W1 | original logarithmic playtime transformation |
| W2 | game-relative mid-rank percentile, motivated by SCGRec (WWW 2022) |
| W3 | shrinkage-stabilized game-relative percentile (proposed) |

For an owned training edge, let $h_{ui}$ be observed minutes, $n_i$ the number
of observed training durations for game $i$, $p_i(h)$ its empirical mid-rank
percentile, and $p_{\mathrm{all}}(h)$ the pooled training percentile. The definitions are

$$
w^{(0)}_{ui}=1,\qquad w^{(1)}_{ui}=\log(1+h_{ui}/c),\qquad
w^{(2)}_{ui}=\epsilon+(1-\epsilon)p_i(h_{ui}),
$$

$$
q_{ui}=\frac{n_i p_i(h_{ui})+\lambda p_{\mathrm{all}}(h_{ui})}{n_i+\lambda},\qquad
w^{(3)}_{ui}=\epsilon+(1-\epsilon)q_{ui}.
$$

Defaults are $c=60$ minutes, $\epsilon=0.05$, $\lambda=15$. Observed zeros
participate in percentile statistics. Missing durations remain unknown: W1
imputes the observed training median; W2/W3 assign neutral percentile 0.5.
The all-missing W1 fallback is weight 1. Original W1 gives observed zero minutes
weight 0; independent binary ownership still supplies preferences and masking.
All statistics are fitted on training only; $\lambda=0$ reproduces W2.
See [weight construction](src/gamerel/weighting.py) for tied ranks and edge cases.

Sensitivity variant `W1_EPS` applies a declared positive floor to original W1.
Original W1 remains the primary logarithmic baseline. `W1_CAL` remains a separate
scale control; it is excluded from the Turbo-CF filter sweep because a constant
positive rescaling leaves the normalized graph/rankings unchanged in exact arithmetic.

Backbones/baselines: MostPopular, diagnostic ItemKNN, Turbo-CF and developing
implicit ALS. Metrics: Recall@10/20 and NDCG@10/20 over the full training catalog
with a binary seen-item mask, plus coverage and tail share. Saved validation
bootstrap/Wilcoxon analyses are exploratory, including after model selection.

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
| iALS baseline and second-backbone check | W0/W3 feasibility preserved; separate research guard implemented for synthetic review; no real campaign approval/execution; original W3 readiness remains NO-GO |
| Validation sensitivity and paired inference | recorded; exploratory, with negative findings retained |
| Final protocol, held-out evaluation and read-only demo | pending separate review/authorization; no final-test performance claim |

## Data

Public Steam files released with CPGRec (WWW 2024), derived from the 2013–2014 crawl of
O'Neill et al. (IMC 2016). The data is not stored in this repository.

The [upstream CPGRec repository](https://github.com/CPGRec2024/CPGRec) does not
provide a verified dataset redistribution license in its root documentation.
Public availability is not permission to redistribute. Obtain appropriate rights
before sharing raw files or individual-level derivatives. The commands below need
only bundled synthetic fixtures; no Steam download is needed.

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
.\.venv\Scripts\python.exe -B -m gamerel.validation --config configs/ials_toy.json --output outputs/instructor_toy.json --private-dir results/private/instructor_toy
```

Use the environment executable directly; activation and execution-policy changes
are unnecessary. No system-wide packages are required. The lock records the validated Windows
CPython 3.13 environment; other platforms/Python versions are not yet verified.

**Byte contract:** future JSON results/sidecars/registries use explicit UTF-8/LF
binary writes and exact SHA-256 checks. The 110 frozen historical JSONs comprise
93 CRLF files and 17 LF files. Explicit `text eol=crlf` rules restore only the 93
CRLF checkout representations; the other paths retain LF. Disposable Windows
checkouts under Windows-style and Linux-style Git settings pass all 110 recorded
hashes and preserve all 110 existing Git blob identities. No historical JSON,
recorded hash or scientific value was migrated, and no live renormalization is needed.

**Remaining reproducibility limits:** a raw blob/Git archive export can still
contain stored LF bytes rather than the required historical checkout bytes; use a
normal Git clone/checkout for faculty review. Native Linux rechecking is pending
independent review. Report-derived floating-point display and Matplotlib PDF-byte
portability are separate unresolved follow-ups. The resource-monitoring backend
remains Windows-specific; portable launch flags do not authorize Linux real-data
profiling. See [the byte guide](docs/BYTE_STABILITY.md). The original repository and
history will remain private for authorized collaborator inspection; public-release
and previous snapshot-verifier issues are outside this correction.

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
for new research outputs; forced tracking is rejected. Historical per-user sidecars
were removed from HEAD; old commits still require a separate public-release review.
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
tests. The W0 two-iteration validation smoke and W3 ten-iteration checkpoint are
feasibility evidence only, excluded from selection; no equal-budget iALS accuracy
comparison has been executed. Ten fixed iterations do not establish convergence. No new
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
With binary ownership $B$, $p_{ui}=B_{ui}$ and owned confidence is
$1+\beta w_{ui}/\overline{w}_{\mathrm{owned}}$; unobserved pairs have $p=0,c=1$.
The mean includes owned zero-weight edges. An owned W1 zero therefore has $p=1,c=1$.
Equal mean excess confidence controls scale, not confidence shape or causality.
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
preserves the December 15 alternatives and specifies the December 16 synthetic-only
implementation. The 150/120-second policy is accepted for this separate research
mode; real execution still requires independently reviewed pinned manifest and
private scope hashes. No live approval artifacts or campaign execution are supplied.

`ials_research_validation` reuses the same supervisor, canonical evaluator and
private writer. Workers always save pending, non-selectable output; only the parent
can admit a completed member after hard-resource, readiness, source/data/cohort and
private-artifact checks. The approved scope pins the exact output namespace, so a
new path cannot silently reuse execution approval. `sweep.select_research` verifies
all 16 unique members and their artifacts before producing any winner table.
The existing Turbo-CF limits and both iALS feasibility purposes remain unchanged.
See `tests/test_research_campaign.py` for temporary fixture-only approval examples;
these are not Steam approvals or permission to run a campaign.

## Scientific architecture and evidence

```mermaid
flowchart LR
    T[Training interactions] --> L[Parser and integrity checks]
    V[Validation interactions] --> L
    L -->|training only| B[Binary ownership and stable catalog]
    L -->|training only| W[Train-fitted W0-W3 weights]
    L -->|validation targets| E[Full-catalog evaluator]
    W --> G[Turbo-CF graph filters]
    W --> C[iALS confidence construction]
    B --> C
    C --> A[Sparse implicit ALS]
    G --> E
    A --> E
    B --> E
    E --> R[Public aggregate results]
    E --> P[Ignored aligned private artifacts]
```

The supervisor/manifest gates surround iALS execution; they reuse this scientific
pipeline. Test data is outside development. Start with the
[verified numerical evidence index](reports/report_numbers.md) and its source-field
links. Fixed second-order Turbo-CF at alpha=0.5 retains W0's ownership NDCG advantage;
W2 increases catalog coverage. Positive shrinkage did not improve the measured
sparse-target recall in the bounded fixed-alpha analysis. Median-engaged findings
are post-hoc and use an outcome-defined validation cohort; they do not replace
ownership RQ1. GLOBAL is a separate endpoint control, and shuffles are negative
controls, not new proposed methods.

The [December 30 presentation outline](docs/PRESENTATION_OUTLINE.md) links evidence,
diagrams, explainable code entry points and the pending demo. Public aggregate
evidence can be checked without private data using the report reproduction
commands in [report/README.md](report/README.md); model reruns require separate data
setup and resource/execution approval.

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

Submitted intermediate report: December 11, 2026 (closed milestone).
Read-only demo preparation target: December 23. Confirmed final project
presentation: **December 30, 2026**. Remaining protocol/campaign gates are in
[the research plan](docs/RESEARCH_PLAN.md).

## Citation and rights

Use [CITATION.cff](CITATION.cff) to cite this research software.
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) records upstream method/template
attribution. A license for this project's original code has not yet been chosen;
third-party notices do not license the whole repository or the Steam dataset.

If `snapshot_manifest.json` is present, this is the prepared history-free inspection
copy. It contains reviewed source/tests, scientific documentation and aggregate
evidence; original private history and user-level artifacts are absent. Verify it
with `scripts/prepare_public_snapshot.py --verify .`. In a Git-less extraction,
use that command instead of the Git-index-based `gamerel.privacy` command above,
and use the explicit aggregate-only report checks in the byte-stability guide.
The software citation still identifies the originating project; the author will
confirm the separate public repository URL before release. No real campaign or
held-out evaluation is authorized by downloading or testing this snapshot.

## References

Hu, Koren, Volinsky, ICDM 2008 (implicit ALS) · Yang et al., WWW 2022 (SCGRec) ·
Li et al., WWW 2024 (CPGRec) and TOIS 2026 (CPGRec+) · Park, Shin, Shin, SIGIR 2024 (Turbo-CF) ·
Krichene and Rendle, KDD 2020 (sampled metrics) · O'Neill et al., IMC 2016 (Condensing Steam).
