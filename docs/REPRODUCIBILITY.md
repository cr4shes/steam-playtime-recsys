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

The existing suite contains 45 tests, including parsing, leakage/duplicates,
weight definitions, exact metric calculations, independent ownership masking,
privacy checks, an installed CLI invocation from a temporary directory, and 12
Turbo-CF parameter/reference cases. Dataset-like test files are small synthetic
fixtures; they are not the held-out CPGRec test split.

## Experiment records

The three committed result registries are:

- [Baseline and neighborhood comparison](../results/day1_validation.json).
- [Scale controls](../results/scale_controls.json).
- [Linear Turbo-CF smoke comparison](../results/turbocf_smoke.json).

Each saves requested and effective settings, four raw train/validation file
hashes, source hashes, ordered mapping digests, environment versions, cohort and
cold-target counts, weight distributions, metrics and phase timings. Weight-cache
reuse is recorded. Configuration data paths are relative to the configuration file.
Scientific definitions are centralized in [the protocol](EXPERIMENT_PROTOCOL.md).

These are existing measured validation results, not a tuned final study. Their
wall times were not isolated hardware benchmarks, and peak memory was not measured.
The historical data audit includes all-split integrity statistics; the validation
runner opens only training and validation files and offers no test-split option.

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
Other operating systems/Python versions, published benchmark replication, peak
memory, iALS, group/sensitivity analyses and significance remain unverified work.
