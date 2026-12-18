# JSON bytes and history-free inspection snapshot

## Future artifacts

`gamerel.jsonio` serializes JSON before opening a destination: UTF-8 encoding,
ASCII-escaped Unicode, sorted object keys, unchanged numeric precision, finite
values only and one final LF. Binary writes prevent Windows newline conversion.
Public results, private sidecars, benchmark outcomes and registry checkpoints use
this contract. Exclusive creation, atomic registry replacement and exact SHA-256
verification remain in place. Readers never normalize bytes to excuse a bad hash.

Root `.gitattributes` specifies LF for future JSON. Fixture `-text` rules and
unmodified IEEEtran class/style bytes retain priority. The December 17 private
checkout correction adds exact per-path CRLF exceptions for 93 historical JSONs;
17 historical JSONs were already LF and remain so. Configuration digests keep
their existing definitions; a raw execution-file hash is distinct from a normalized
configuration digest. No model, objective, confidence or evaluation equation changes.

## December 17: private faculty checkout correction

The chosen solution is `text eol=crlf` for the 93 actual CRLF paths, retaining
stored LF blobs and leaving all 17 original LF paths on the default LF rule.
Applying CRLF to all 110 paths would produce only 93 matching historical hashes.
The disposable `-text` plus renormalization alternative matches all 110 hashes
but changes 93 blob identities; only its 17 LF blobs remain identical. No such
renormalization, staging or historical-file rewrite was performed in the live repo.

Both positive strategies were tested on the exact 110 project files under
Windows-style (`core.autocrlf=true`) and Linux-style (`core.autocrlf=false`,
`core.eol=lf`) settings on Windows. Each gives 110/110 recorded SHA-256 matches,
110/110 equal parsed JSON values and LF for newly generated JSON. The selected
per-file EOL strategy preserves 110/110 historical Git blob identities. A Linux-style
Git configuration on Windows is not an actual Linux runtime; Claude's native Linux
recheck remains pending. Raw Git archives/blobs bypass checkout conversion and
remain a different representation, so their historical byte hashes can still fail.

The supervisor now uses the Windows no-window constant when available, otherwise
zero creation flags. Existing PID, purpose, timeout, memory, eligibility and cleanup
command behavior is retained. The memory/termination backend is still Windows-only;
this scoped fix enables the mocked cross-platform supervisor regression path, not
real Linux profiling. Independent Linux verification must run without a compatibility
shim. Floating-point display, rendered-PDF byte portability, snapshot `.git`
handling, Git-less privacy CLI and runtime-cache issues remain separate follow-ups.

## Historical inventory and earlier snapshot options

[The generated, unapproved migration proposal](../reports/evidence_byte_migration_proposal.json)
records all affected public `{file, sha256}` dependencies, old raw and canonical-LF
hashes, dependency-aware hypothetical hashes, classifications and equivalence
proofs. Generate it to an unused destination using `scripts/plan_evidence_bytes.py`.
It reads aggregate JSON only and writes no authoritative source. Dataset hashes,
private artifact references and earlier maintenance-ledger hashes remain separate
classes, never blanket replacement targets.

| Option | Evidence behavior | Scope/limitations |
|---|---|---|
| Byte-exact compatibility archive — used for this dry-run | Copy existing historical JSON bytes unchanged; explicit per-file `-text` snapshot rules preserve their raw hashes through future Git checkouts. | No historic hash/value/configuration changes. The source snapshot has no original Git history. Private paired analyses cannot be recomputed from aggregates. |
| Metadata-only LF migration — proposed, not applied | Normalize line endings and update only declared public-reference hash fields in dependency order; produce a new migration ledger. | Requires separate approval, a retained original-byte archive, version-aware interpretation of old immutable maintenance ledgers and regeneration of affected evidence metadata. Submitted reports and scientific measurements must remain preserved. |

For each affected file, parsed JSON is equal before/after newline-only conversion.
The hypothetical dependency-aware calculation restores only declared public hash
fields before asserting whole-payload equality, array-length equality and unchanged
configuration identities. This proves equivalence for the design; it does not
authorize applying it. Original historical JSONs and the private repository's
history remain unchanged and unsuitable for direct public visibility. The December
17 private-checkout fix above does not apply this earlier migration proposal.

## Snapshot preparation and verification

`configs/public_snapshot_files.json` is an explicit file allowlist. It pins reviewed
binary/fixture/template bytes and historical JSON bytes. The exporter checks paths,
privacy/credentials and approval/scope exclusion before creating an unused external
directory. It never copies `.git`, private sidecars, datasets, environments or logs.

```powershell
.\.venv-clean\Scripts\python.exe -B scripts/prepare_public_snapshot.py --output-dir ..\public-release-dry-run
.\.venv-clean\Scripts\python.exe -B scripts/prepare_public_snapshot.py --verify ..\public-release-dry-run
```

Choose a fresh external directory; existing output is never overwritten. The
snapshot's `snapshot_manifest.json` records every exported hash, source hash and
transformation. Ordinary text is normalized to LF in the copy; pinned historical
JSON, fixtures, binaries and upstream class/style files remain byte-exact. Snapshot
Git attributes preserve both groups. No private history is forked or mirrored.

The manifest's publication authorization remains false: preparation is not a remote
creation, visibility change or permission to publish. Original-code licensing and
the eventual repository URL remain author decisions. No dataset redistribution
permission is inferred; no raw or individual-level Steam data is included.

Without Git metadata, use explicit aggregate-only report checks:

```powershell
.\.venv\Scripts\python.exe -B scripts/build_report_evidence.py --aggregate-only --check
.\.venv\Scripts\python.exe -B scripts/build_ieeetran_report.py --aggregate-only --check
.\.venv\Scripts\python.exe -B scripts/prepare_public_snapshot.py --verify .
```

These verify saved aggregate bytes, relationships, figures and numerical macros;
they do not claim access to private artifacts, reproduce Steam model fitting or
verify the absent original Git history. The ordinary Git-backed check stays strict.
Synthetic tests remain data-free. Two Git-attribute/filter tests require Git
metadata and explicitly skip in an extracted source directory; byte, masking,
guard, metric and exact-content-mutation tests still execute.

Source distributions retain a privacy boundary even without Git: user sidecars
require an external directory or the reserved `results/private/` subtree with the
explicit root ignore rule and no non-fixture unignore exceptions. Default adjacent
sidecars inside the source tree are rejected. This does not invent a Git revision
or weaken the independent fixture-content/data-access guard.
