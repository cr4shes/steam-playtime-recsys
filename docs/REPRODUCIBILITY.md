# Reproducibility and verification

The package operates independently of external starter projects or working notes.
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

The current suite contains 200 tests, including parsing, leakage/duplicates,
weight definitions, exact metric calculations, independent ownership masking,
privacy checks, aligned per-user output, RQ2 denominators, cache invalidation,
benchmark timeout/private-peak/startup cleanup paths, bounded comparison identity
checks, planning-only grids and independent Turbo-CF calculations.
Dataset-like test files are small synthetic
fixtures; they are not the held-out CPGRec test split.

## Experiment records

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
