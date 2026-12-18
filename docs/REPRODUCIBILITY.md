# Reproducibility and verification

The package operates independently of external starter projects or working notes.
Future JSON byte rules and the history-free inspection export are specified in
[BYTE_STABILITY.md](BYTE_STABILITY.md). Earlier counts and maintenance-stage wording
below are dated verification history, not a current public-release clearance.
Installation and the standard validation invocation are in [README](../README.md).
Use each virtual environment's Python executable directly; activation and Windows
execution-policy changes are unnecessary.

## Clean installation check

The dependency lock describes the verified Windows CPython 3.13 environment.
This recipe installs a non-editable package and disables source-path injection
during testing:

```powershell
py -3.13 -m venv .venv-check
.\.venv-check\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv-check\Scripts\python.exe -m pip install --no-build-isolation --no-deps .
.\.venv-check\Scripts\python.exe -I -B -m pytest -p no:cacheprovider -o pythonpath=
.\.venv-check\Scripts\python.exe -I -B -m pip check
```

The December 6 suite contained 291 tests, including parsing, leakage/duplicates,
weight definitions, exact metric calculations, independent ownership masking,
privacy checks, aligned per-user output, RQ2 denominators, cache invalidation,
benchmark timeout/private-peak/startup cleanup paths, bounded comparison identity
checks, planning-only grids and independent Turbo-CF calculations.
Dataset-like test files are small synthetic
fixtures; they are not the held-out CPGRec test split.

## Experiment records

December6 [metadata maintenance](PATH_METADATA_MAINTENANCE.md) corrects14
historical dataset paths and reconciles six dependent JSON files, with every
old/new hash and field-level change in a separate public manifest. No experiments
were rerun. Three historical Day2 user-metric files move byte-exactly to ignored
private storage; their old tracked locations are pending deletions for the
student's maintenance commit. Historical Git objects are not rewritten.
All prior measurements, parameters, execution timestamps, input/source hashes,
failed attempts and63 existing private artifacts are preserved. Historical
JSON/text and private `_users` paths no longer receive scanner exemptions.
Verification:291 development tests in31.35s;291 isolated installed-package tests
in46.78s; dependency consistency passed. Privacy checks198 proposed public files
with zero findings; independent credentials and319 integrity-reference checks
passed. This supersedes the unresolved14-path issue recorded in the earlier
scientific milestone below. The unchanged index still includes the old files
until the student stages their deletions. Historical Git objects retain the
original files even after the maintenance commit; no history cleanup is implied.

Historical committed result registries include:

- [Baseline and neighborhood comparison](../results/day1_validation.json).
- [Scale controls](../results/scale_controls.json).
- [Linear Turbo-CF smoke comparison](../results/turbocf_smoke.json).

Each saves requested and effective settings, four raw train/validation file
hashes, source hashes, ordered mapping digests, environment versions, cohort and
cold-target counts, weight distributions, metrics and phase timings. Weight-cache
reuse is recorded. Configuration data paths are relative to the configuration file.
Scientific definitions are centralized in [the protocol](EXPERIMENT_PROTOCOL.md).

Public `requested_configuration.data_dir` metadata is distinct from the runtime
dataset location. In-repository locations use a repository-relative path and
`requested_configuration_path_base="repository_root"`. External locations use
`${CPGREC_DATA_DIR}`; set that environment variable to the actual dataset directory
before executing a configuration that uses it. Normal input config paths still
resolve relative to their config file. Temporary worker inputs may use absolute
paths internally; public validation, sweep and failure records do not export them.

The eight December 4 run records received a metadata-only portability correction:
`data/raw/cpgrec_steam` denotes the actual repository-local input location. Their
portable configuration digests and dependent run/registry references were updated.
Original local records/digests remain in external private project records. All
measurements, model parameters, seeds, input hashes, executed-source hashes and
private artifact bytes/digests are preserved. No experiments were rerun. Saved
source hashes identify the original experiment code, not the later serializer fix.
The fact sheet's 189-test timings describe verification before this amendment;
the additional path regressions cover Windows/Unix serialization, environment
resolution, sweep/failure records and privacy detection.

## Early December 5 sensitivity evidence (executed December 4)

The [consolidated study](../reports/early_dec05_sensitivity.md) covers the matched
12-cell alpha grid and four lambda conditions. Four alpha=0.5 observations and
the lambda=15 baseline retain their original execution provenance. The lambda=0
anchor is the previous W2 run, supported by byte-identical full-training weights
and independent synthetic equality tests; it is not presented as a new W3 run.
Eight missing alpha cells and two positive-lambda settings use the existing
120-second/1792 MiB guarded runner and ignored `results/private/early_dec05/`.

The recorded execution commands were:

```powershell
.\.venv-clean\Scripts\python.exe -B scripts/prepare_sensitivity.py
.\.venv-clean\Scripts\python.exe -B -m gamerel.sweep --validation-config configs/early_dec05_alpha.json --execute --output results/early_dec05_alpha_new.json --private-dir results/private/early_dec05/alpha --timeout-seconds 120 --memory-limit-mib 1792
.\.venv-clean\Scripts\python.exe -B -m gamerel.sweep --validation-config configs/early_dec05_lambda.json --execute --output results/early_dec05_lambda_new.json --private-dir results/private/early_dec05/lambda --timeout-seconds 120 --memory-limit-mib 1792
.\.venv-clean\Scripts\python.exe -B scripts/summarize_sensitivity.py
```

These immutable output names are already populated. For a new numerical
replication choose new output/private directories and compare input/settings
hashes; do not overwrite recorded runs. To regenerate just the two plots and
scientific summary from the committed aggregate evidence:

```powershell
.\.venv-clean\Scripts\python.exe -B scripts/summarize_sensitivity.py --render-only
```

The canonical intermediate-report manuscript is now
[report/main.tex](../report/main.tex). Its
[build guide](../report/README.md) describes evidence-number regeneration,
the built-in editor's complete-project compiler and the optional separate supplement.
The earlier [Markdown source](intermediate_report_skeleton.md) and derived
[IEEE-style ReportLab PDF](intermediate_report_draft.pdf) are preserved
historical/provisional fallbacks. Their historical rendering workflow
uses `scripts/report_math.py` with the locked Matplotlib environment, followed by
`scripts/render_intermediate_report.py` with optional document tooling
(ReportLab/Pillow and the STIX fonts distributed with Matplotlib). The bundled
document runtime was used; these are not new dependencies of the recommendation
package. Equation caches and rendered QA pages remain outside the public file set.
The fallback PDF requires student review and course-template checks before any reuse.
The earlier December 8 report-integration workload updated that source/PDF to a
six-page provisional conference preview, with three unchanged verified figures,
evidence-reference numerical resolution and a
[section-by-section student revision checklist](INTERMEDIATE_REPORT_REVIEW.md).
That checklist documents the historical preparation/render commands; resolved prose,
equation caches and reconciliation records remain under ignored `outputs/`.
No course-specific template compliance or completed student verification is claimed.

December 4 closeout verification measured:

| Check | Result |
|---|---|
| Development environment | 242 passed, 15.48 seconds |
| Fresh non-editable install in isolated environment, source path disabled | 242 passed, 16.24 seconds |
| Installed dependency consistency | No broken requirements |
| Public privacy scan | 144 files; zero findings |
| Additional identifier/credential/new-metadata path checks | Zero findings |
| Original experiment results, proposal and 17 private sidecars | Byte-identical |
| New private artifacts | 20 ignored user/target sidecars; exact alignment checked |
| New model runs | 10 passed; no failures or retries |
| Maximum new-run wall time / private committed peak / working-set peak | 35.674 seconds / 1487.96 MiB / 784.87 MiB |

The 39 new shrinkage tests cover independent scalar calculations, lambda-zero
equality through weighting/graphs/scores/metrics, and zero/missing/tied durations.
Three additional tests bound the authorized alpha execution path. Document-only
rendering had a font-cache permission warning and an unsupported math-text syntax
error; ignored cache placement and a supported fraction command resolved them.
Neither required a model rerun. Equation renderings, PDF inspection images,
execution notes and full changed-file hashes are retained privately outside Git.

## Historical experiment records

The [December6 mechanism handoff](../reports/dec06_mechanism.md), executed early
on December5, reuses saved validation top20 rankings for disjoint-target,
recommendation-playtime and training-observability analyses. Only W0/W2 on the
21,223 original median-eligible users needed additional full-catalog scoring
for direct target ranks. Both arms matched every prior top20 exactly. The four
jobs passed120s/1792MiB guards: maximum wall48.984s, peak private1487.10MiB.
All previous result JSON, model mathematics, proposal, report source/PDF and
59 existing private artifacts remain byte-identical. Four new indexed private
files stay ignored; public aggregates contain no individual records.

Verification measured264 development tests in43.34s and264 isolated non-editable
installed-package tests in43.12s, with source-path injection disabled. Dependency
consistency passed. Eight new tests cover disjoint targets/undefined thresholds,
rank movement/cold rankability, length-slot weighting and missing medians, and
exact training-observability boundaries. Independent full-rank-to-metric joins
reconstruct all six category/arm arrays; a direct index-gather bootstrap matches
the count-weighted below/zero interval to1e-14. Independent length calculation
and stratum-weighted ownership reconciliation pass. The Git-visible privacy
scanner checks198 files with zero findings, but exempts already committed JSON
from path rejection. A stricter full-result scan finds14 unchanged Day3 records
with absolute paths in requested_configuration.data_dir (12 in the1792MiB run
directory, two in the2048MiB directory). These historical records were preserved;
their metadata needs a separate portability correction with dependent hash
updates before claiming repository-wide path cleanliness. Today's18 changed
files contain no absolute local paths; identifier/credential checks pass.
Detailed scan evidence stays private. Source/config/input/artifact hashes are linked in the new evidence
registry. No model job failed or required a retry. The initial external reference
check used float32 log2 on compact int16 ranks, differing by at most2.21e-8;
explicit float64 reference arithmetic resolved it without changing saved results
or relaxing the assertion tolerance. Operational evidence stays outside Git.
All inference remains validation-only, post-hoc, pointwise and exploratory.

The student [correction/evidence sheet](INTERMEDIATE_REPORT_CORRECTIONS.md),
[protocol-lock draft](PROTOCOL_LOCK_DRAFT.md) and [schedule](RESEARCH_SCHEDULE_DEC05.md)
support revision rather than replacing the manuscript. Cohort wording in the
engaged summary/generator now explicitly identifies validation-outcome-defined
conditioning; its historical numerical results and registry are unchanged.

The later December5 [secondary target analysis](evaluation_targets.md) preserves
the original ownership evaluation and adds fixed post-hoc Median/Q75/H60 labels,
both eligible-user and original-user estimands, and a GLOBAL_SHUF assignment
control. Its [results summary](../reports/engaged_validation.md) links all numeric
records and hashes. New ordered top20 caches and per-user metrics remain ignored;
all three definitions reuse the same rankings per arm. Bootstrap intervals are
user-clustered, pointwise and exploratory, with the declared PCG64 seed policy.
They do not establish independent confirmation or causal preference effects.

December5 full-spectrum and global-percentile controls are recorded separately
in [the scientific summary](../reports/dec05_scientific_controls.md). Six full
2473-item spectra and three full-validation controls passed the existing
120-second/1792 MiB guards. Spectral rescaling is explicitly diagnostic; original
Turbo-CF mathematics and proposal W3 remain unchanged. The lambda1e9 endpoint is
a checked finite approximation with the declared neutral missing-duration policy.
Development/isolated-installed suites passed248 tests in18.65/23.61 seconds;
privacy checked162 public files with no findings. The prior242-test results
above remain historical measurements. The report source/PDF are preserved;
student edits are specified in the separate correction sheet.

These are historical measured validation results, not a tuned final study. Their
wall times were not isolated hardware benchmarks and their source hashes identify
the earlier implementation. Preserve them rather than silently replacing them
after source changes. New December 3 benchmark records are separate artifacts.
The historical data audit includes all-split integrity statistics; the validation
runner opens only training and validation files and offers no test-split option.

The Day 3 primary registry is
[`day3_primary_comparison_1792mib.json`](../results/day3_primary_comparison_1792mib.json).
It references 12 guarded public run records and external private user-metric
sidecars. The preserved 4096/2048 MiB attempts are diagnostics, excluded from the
primary table. Every primary run uses the same 120-second/1792 MiB ceiling.
Reproduction requires sufficient available RAM for the half-available-memory
preflight; it never relaxes limits silently. Run commands are in the README.

Regenerate the RQ1 table without raw data, private sidecars or model execution:

```powershell
.\.venv\Scripts\python.exe -B scripts/summarize_day3.py
```

The public registry records relative private-artifact references, file hashes and
cohort metadata. User indices align only when cohort/input/mapping hashes agree.
All new sidecars stay untracked, either externally or in ignored `results/private/`;
retain them locally for later paired analysis. The private-output preflight rejects
tracked files; the privacy scanner rejects even forcibly staged private paths.
Previously committed Day 2 sidecars remain unchanged. Public summaries can be
reproduced without private files; independent paired analysis requires them.

The report can be regenerated from saved JSON without loading datasets or fitting
models:

```powershell
.\.venv\Scripts\python.exe -B scripts/summarize_validation.py
```

The report builder checks that saved source, input, mapping and evaluation
identities agree. It does not rerun experiments or alter result JSON.

## Repository checks

```powershell
.\.venv\Scripts\python.exe -B -m gamerel.privacy
git --no-optional-locks status --short --branch
git --no-optional-locks diff --check
```

Privacy scanning is heuristic and does not replace reviewing staged content.
Raw data, environments, private outputs, credentials and internal working records
are excluded from the public file set. Parser fixtures use `tests/fixtures/** -text`
to preserve exact bytes, including deliberately missing final newlines; Python,
Markdown and TOML use explicit LF rules.

The submitted proposal is retained unchanged; its checksum and pinned Turbo-CF
reference provenance are specified in the protocol and `turbocf_reference.json`.
Other operating systems/Python versions, published benchmark replication, broad
parameter sweeps, iALS, generalization of group/sensitivity effects and confirmatory significance remain
unverified work. The Windows cost profiler measures actual worker peak working
set and samples private memory; units and scope are recorded in each result.
