# Historical result metadata maintenance — December 6, 2026

This maintenance follows scientific commit `d62fa88`. It contains no new model
execution, tuning, changed mathematics or held-out test access. Numerical
measurements, parameters, seeds, execution timestamps, input hashes and executed
source identities are preserved. Original JSON and per-file hashes are retained
privately outside Git.

## Exact metadata changes and provenance

Fourteen historical Day3 result files contained an absolute dataset location:
12 files under `results/day3_primary_comparison_1792mib_runs/` and two under
`results/day3_primary_comparison_2048mib_runs/`.

For each, the only field changes are:

| Field | Correction |
|---|---|
| `requested_configuration.data_dir` | Replace the machine-specific absolute location with `data/raw/cpgrec_steam`. |
| `requested_configuration_path_base` | Add `repository_root`, explicitly declaring the portable value's base. |
| `configuration_sha256` | Recompute the digest of the corrected public configuration using the existing serializer's sorted-key JSON convention. |

Resolution was checked against `gamerel.paths.resolve_data_dir` and
`public_configuration`: the relative value resolves from the repository root to
the same actual local directory. No dataset bytes were opened. Ordinary input
configuration files still resolve relative to their configuration-file directory;
the result metadata's explicit base must be honored when reconstructing a run.
This corrects public metadata at rest, not the historical execution. No replacement
timestamp or invented historical command/configuration was added.

The existing schema has no declared redaction-note field, so the separate
[maintenance manifest](../results/path_metadata_maintenance_2026_12_06.json)
records every corrected file, exact field-level changes, original/final SHA256
mapping and an invariant payload digest. Old path values are represented only by
their type and digest, never reproduced. The original local configuration digests
and paths remain in the external private originals. Original newline conventions
are preserved so maintenance does not silently change historical file formatting.

Six dependent public JSON files also change, strictly for integrity references
or relocated private-artifact references:

- `results/day3_primary_comparison_1792mib.json`
- `results/day3_primary_comparison_2048mib.json`
- `results/dec04_analysis.json`
- `results/dec04_rq1_paired.json`
- `results/day2_cost_benchmark_enriched.json`
- `results/day2_integration_smoke.json`

All original dataset/input, source, mapping, cohort and private-artifact byte
hashes are unchanged. The manifest lists only the public configuration/file
digests that must change. Both original failed Day3 attempts remain recorded,
including the zero-run preflight refusal and the two-completed-run2048MiB attempt.

## Additional private-artifact finding

Three previously committed Day2 files contained indexed per-user Recall/NDCG
arrays. They are preserved byte-for-byte under ignored
`results/private/historical_day2/`, with public references updated and original
artifact hashes retained. Their old tracked locations are proposed deletions;
include all three deletions when the student stages this maintenance. The index
has deliberately not been edited by the implementation agent.

The privacy scanner now inspects historical and new JSON/text under the same
path rules; neither old JSON nor old `_users` directories receive exemptions.
It also rejects user-metric arrays hidden in an otherwise ordinary JSON filename.
The compatibility `historical_paths` keyword grants no waiver. Text detection
distinguishes ordinary relative paths, neutral environment references, arithmetic
and path operators from path literals. Tests cover Windows/Unix paths, nested
JSON, serializer output, all14 corrected records and dependent file hashes.
The CLI reports the proposed working-tree file set, omitting pending deletions;
it does not certify that the unchanged index or historical Git objects are clean.

## Git history and documentation boundary

The14 original paths are present in these reachable commits:
`70f6fd1`, `40d57c3`, `8468317`, `14983db`, `5413a50`, `d62fa88`.
This maintenance does not rewrite those commits. Old paths and previously
committed user arrays remain recoverable from history; a future history-cleanup
decision requires separate authorization.

`docs/INTERMEDIATE_REPORT_CORRECTIONS.md` was reviewed and retained unchanged:
it contains substantive scientific tables, denominators, interpretation limits
and evidence links, not only agent operational notes. Its original is also
preserved externally. `docs/PROTOCOL_LOCK_DRAFT.md`, submitted Proposal v5,
manuscript source/PDF and AI-assistance provenance remain unchanged. Internal
execution logs, backups and verification records stay outside Git.

## Verification

| Check | Measured result |
|---|---|
| Full development suite | 291 passed,31.35s |
| Non-editable isolated installed-package suite, source injection disabled | 291 passed,46.78s |
| Installed dependency consistency and package import location | Passed; imported from the environment's site-packages |
| Hardened privacy scan | 198 proposed public files, zero findings |
| Independent credential scan and integrity references | Zero credential findings;319 references checked |
| Private preservation | 63 prior artifacts unchanged;3 relocated byte-identically and ignored |
| Scientific preservation | All numerical fields, input/source hashes, parameters, execution times and both failed attempts preserved |
| Protected files | Proposal v5, manuscript source/PDF, protocol-lock draft, model mathematics, fixture bytes and Git attributes unchanged |
| Git boundary | HEAD/index unchanged; no staging, commit, push or history rewrite |

Verification used only repository/result metadata and saved private result files,
not raw dataset contents. Exact primary commands from the repository root:

```powershell
.\.venv-clean\Scripts\python.exe -B -m pytest -p no:cacheprovider
.\.venv-verify\Scripts\python.exe -I -B -m pip install --no-build-isolation --no-deps .
.\.venv-verify\Scripts\python.exe -I -B -m pytest -p no:cacheprovider -o pythonpath=
.\.venv-verify\Scripts\python.exe -I -B -m pip check
.\.venv-clean\Scripts\python.exe -B -m gamerel.privacy
git --no-optional-locks diff --check
```

The new tests include all14 corrected records, nested historical JSON/text,
Windows/Unix paths, portable placeholders, serializer output and manifest hashes.
No recommender was run on real data during this maintenance.
