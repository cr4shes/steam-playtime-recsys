# iALS campaign resource-policy decision and authorization design

> December 16 update: the 150/120 policy is accepted for implementation and
> synthetic testing of a separate research purpose. The original December 15
> decision below is retained as dated context. The implementation contract at the
> end records what now exists; no real campaign or approved manifest is created.

Status: **PROPOSED recommendation; not approved or implemented.** Review date:
December 15, 2026. Baseline HEAD: ac3140b0640d46fa32985e1b790cb74c80b6d42a.
No experiment, rerun, candidate selection or held-out access is authorized here.

## Preserved evidence and decision boundary

The [W3 checkpoint](../results/ials_W3_ten_iteration_feasibility.json) completed
under its original 120 s /1792 MiB guard. Its parent time 102.2308988 s exceeds
the original **100 s** readiness target by 2.2308988 s. Its original
readiness remains **NO-GO**. Status=completed, validation_result_valid=true and
selection_eligible=false remain unchanged. The actual created_utc is
2026-12-14T18:54:30.858303+00:00; this review does not alter execution timestamps.

Committed result Git-blob SHA-256:
`68c4d75aaac7aa6e4a300c863504138b138df1e844757a6cde44199adac01153`.
The checkout's CRLF bytes have a different hash; both identify the same saved JSON
values. The original source/config/input identities remain in the result.

The [16-candidate manifest](../configs/ials_equal_budget_proposed.json) remains
PROPOSED, execution_authorized=false, with ten iterations and unchanged W0-W3
candidates. Resource recommendations below are prospective alternatives, not
edits to that manifest or historical results. No feasibility NDCG, Recall,
coverage or sparse-item metric is used to choose this policy.

## Measured costs and reproducible arithmetic

Source fields: benchmark.resource_gate.parent_wall_seconds,
benchmark.worker_wall_seconds, benchmark.phase_seconds,
runs[0].timings_seconds and runs[0].ials_diagnostics. All times below are saved
measurements of this one W3 configuration unless labelled conditional.

| Component | Seconds |
|---|---:|
| Parent / worker wall | 102.2309 / 99.0034 |
| Load/check/binary matrix | 10.6069 |
| Percentile/weight and matrix preparation together | 2.2165 |
| Fit, including objective diagnostics | 69.9893 |
| User / item updates, ten iterations total | 41.3296 / 5.4977 |
| Objective diagnostics, eleven calls | 22.9651 |
| Scoring / evaluation excluding scoring | 0.2363 / 14.7712 |
| Initial aggregate and sidecar writing | 0.3356 |

Objective diagnostics account for 22.46% of parent wall time and
32.81% of fit. Parent/worker and fit/subphase values overlap;
do not sum them as independent costs. Final metadata-only writing is excluded
from the writing timer. No saved timings isolate individual percentile kernels.

Peak working set/private commit were 783.67/
781.23 MiB, both below the unchanged
1433.6-MiB readiness target and 1792-MiB hard limit. These are sampled safeguards
with lifetime OS peak counters, not hard OS allocation quotas or future guarantees.

The earlier W0-based 84.01/99.06 s ten-iteration projections underestimated this
102.23 s W3 observation. They were conditional arithmetic, not confidence bounds.
Different preparation, load, update and evaluation costs are observed; these runs
also differ in weight, iteration count and execution conditions, so do not assign
the entire difference causally to W3.

## Alternatives and recommendation

| Alternative | Quantified evidence | Limitation / decision |
|---|---|---|
| 1. Prospective uniform 150 s hard /120 s readiness | Comparing the saved duration arithmetically gives 47.77 s to the proposed hard cap and 17.77 s to the proposed readiness target. Sixteen hard budgets total 40 minutes, versus 32 minutes at 120 s. | **Recommended for independent approval**, with unchanged ten-iteration science. This is not a retrospective PASS or proof that all candidates fit. Current code rejects a 150 s iALS request. |
| 2. Retain 120/100 and optimize diagnostic overhead | Need at least 2.2309 s reduction, equivalent to 9.71% of measured objective time if all savings came there. Eleven objective calls average 2.087740 s. | No speedup is measured. Requires independently tested numerical equivalence, retained diagnostics and resource measurement; cannot approve the campaign on a hoped-for saving. |
| 3. Uniformly fewer fixed iterations | Update pass average u=4.682739 s; objective pass average o=2.087740 s. Conditional T9=T10-(u+o)=95.4604 s; T8=T10-2*(u+o)=88.6899 s. | Last resort only if alternatives 1/2 are unsuitable. These are not measurements; fewer iterations alter fitted outputs and can affect arms differently. Any revision needs a new approved manifest for every arm. |

Recommend **one prospective uniform campaign policy: 150 s hard wall, 120 s
readiness, 1792 MiB hard memory, 1433.6 MiB readiness for both peak counters**.
Keep rank16, ten fixed iterations, seed0, mean_observed, batch256 and the existing
16 candidates and tie rules. This recommendation is **not adopted by this task**.
All current runtime caps, feasibility approvals and the original 120/100 result
remain unchanged. No new executable budget or campaign configuration is created.

Use one isolated worker and OMP/OpenBLAS/MKL=1/1/1. Require per-run RAM preflight:
1792 MiB <=half available RAM (at least 3.5 GiB); prefer at least 5 GiB. Refuse
unavailable monitoring, insufficient RAM or output collisions. Apply identical
limits and admission checks to all arms; never grant a slow arm extra iterations,
time, retries or a different stopping rule. Historical W0/W3 feasibility records
remain ineligible and cannot substitute for approved research members.

If every candidate took this saved W3 duration, the 16 runs would take
27.26 minutes. That is a conditional illustration, not a validated
campaign forecast; other weights and regularization/beta pairs are unmeasured.
Preflight, orchestration and failure cleanup add overhead. Memory is a per-process
peak, not the sum of 16 sequential runs. No rerun or checkpoint is scheduled here;
any further real-data execution still requires separate explicit authorization.

### Diagnostic-optimization boundary

Current ials.py _objective evaluates rank-sized Grams and an ordered per-user
sparse correction loop initially and after each update. Safe candidates to
investigate later are caching immutable CSR row metadata or reusing an identical,
still-valid rank-sized Gram already computed during updates. Their individual
costs are not measured; do not promise they save the required 2.23 s.

Keep all eleven objective values, checks, accumulation order, float64 arithmetic,
factors, scores and evaluator results. Do not reduce diagnostic frequency, skip
finite/monotonic checks, change BLAS threads, introduce lower precision or modify
ranking/masking. Any proposed implementation must prove synthetic factor/score/
objective equivalence first; changed reduction order may change numerical values.
Removing all diagnostics would remove 22.97 s arithmetically, but violates
this option's diagnostic/guard contract and is not an allowed optimization.

Avoid unbounded all-edge factor gathers: 3,608,947 edges *16 factors *8 bytes is
440.55 MiB for one gathered array. Two simultaneous arrays add
about 881.09 MiB before products/workspaces. This allocation
arithmetic is not a measured peak; it shows why vectorization may spend memory
headroom. Do not trade the existing sparse solver for a dense confidence matrix.
An optimization that preserves algebra but changes numerical outputs does not
meet this option without a separately reviewed change to the requirement.

## Narrow future campaign authorization design

This is a **design specification**, not implemented functionality or permission
to run. Reuse benchmark.py's supervisor/worker, validation.py's loader/evaluator/
private writer and sweep.py's sequential checkpoint/fingerprint logic. Keep the
original proposed manifest immutable. Create a separate reviewed approved
campaign manifest only after the resource and execution policy are approved.

### Approval and membership contract

The approved manifest must freeze the 16 fully expanded candidates, resource and
readiness policy, evaluation settings, four train/valid input hashes, training
maps/cohort, item groups/tail definition, reviewed source revision/hashes and
numerical environment. Preserve primary mean_observed, training-only calibration,
owned W1-zero preferences, binary seen masking, full-catalog ranking, cold-item
misses and stable catalog ties. Ownership NDCG@20 remains the sole selector;
RQ2 stays parameter-matched and separate, engagement analyses exploratory.

Require status=APPROVED and execution_authorized=true in that separate future
manifest, together with independent human approval of its exact hash; those
fields alone cannot grant execution. The original PROPOSED manifest is not edited.
Pin the approved manifest's exact raw-file SHA-256 in the explicit approval
record/launch contract; do not place a self-referential hash inside the manifest.
A boolean in an arbitrary JSON file or a run ID is not approval. Record the
human-approved hash and approval scope; this is misuse prevention, not a security
boundary against a privileged person rewriting Python and control files.

The parent verifies approval and exact membership before loading data or launching
workers. A member's id and full scientific/evaluation configuration must match;
unknown/defaulted/changed parameters, duplicate candidates and the feasibility
checkpoint id are rejected. Verify the runtime resolved data path agrees with
its approved portable identity; temporary absolute paths never enter public
metadata. Keep three digests distinct: approved-manifest raw SHA, execution-config
raw SHA and the existing normalized public-configuration SHA.

### Purpose-bound lifecycle and eligibility

1. Add a mutually exclusive research entry point with purpose
   **ials_research_validation**. The reviewed policy table permits prospective
   150/120 only for that purpose if approved. Existing training_only and
   ials_validation retain their current <=120 s and <=1792 MiB boundaries and
   selection exclusion. Do not globally change their constants or accept a
   research ticket on a feasibility route.
2. After exact approval/member checks, preflight and first successful process
   monitoring, bind the startup ticket to actual worker/live supervisor PIDs,
   exact purpose, manifest/member identity, raw config hash, exact resource
   limits and RAM snapshot. Supervisor PID must differ from worker PID. Retain
   fail-closed handshake timeout and nonfinite/type/bound checks.
3. Extend the existing scoped single-use capability, not a public bypass flag.
   Preserve purpose and approved manifest/member identity in its private context;
   recheck config bytes, parsed config, base/resolved dataset path and live
   supervisor before loader entry. Consuming/revoking a token prevents reuse.
   The current hardcoded ials_validation return must not silently relabel research.
4. The worker reuses run_validation and writes pending, selection-ineligible
   output. Keep all objectives and separate phase times. The parent independently
   verifies resource, readiness, approval and source/data/cohort/policy/private
   artifact gates before setting selection_eligible=true. Worker assertions alone
   never grant eligibility.
5. Preserve orthogonal outcomes. A completed numerically valid future run that
   misses its predeclared readiness target can retain valid completed measurements
   but stays ineligible and stops the campaign. Do not falsify resource_gate.passed
   to describe a provenance/readiness failure. Numeric/resource/provenance failure,
   missing/partial output, approval mismatch or orphan sidecars fail closed with
   an explicit reason and no successful selectable entry.
6. Sequentially checkpoint each verified member, preserving artifact references/
   hashes and completed evidence. Fresh exclusive destinations, one worker,
   no automatic retries, stop on first failure/headroom miss. Compare source,
   environment, input, map, cohort, group/tail and evaluation fingerprints for
   every member. Do not open test files for any check.
7. Full-grid selection additionally requires a complete verified registry: all
   16 unique members, four per arm, no failure/pending entry. Earlier completed
   members survive a later failure, but partial grids cannot support a winner
   table. Existing Turbo-CF's 15-run limit and 4096-MiB helper default remain
   unchanged; add only the reviewed 16-member iALS route rather than unchecked
   split sweeps or a broad default increase.

### Implementation review units and synthetic acceptance tests

| Future review unit | Existing files | Acceptance tests required before real execution |
|---|---|---|
| Purpose/policy/approval | src/gamerel/benchmark.py; tests/test_guarded_validation.py; tests/test_training_profile.py | Reject missing/unapproved/altered manifest/hash, nonmember/duplicate/changed config, cross-purpose tickets, wrong worker/supervisor, dead/same supervisor, wrong limits, insufficient RAM and handshake timeout. Legacy modes still reject 150 s. |
| Scoped capability and canonical evaluation | src/gamerel/validation.py; tests/test_guarded_validation.py; tests/test_ials.py | Single-use/revocation and mutation checks; instrument actual fixture opens (train/valid permitted, test forbidden); retain exact fixture fingerprints/Git-less fallback. Compare factors/objectives/scores/masking/ties/cold misses to the existing independent references. |
| Parent outcome/artifact gates | src/gamerel/benchmark.py; tests/test_benchmark.py; tests/test_guarded_validation.py | Worker cannot promote eligibility; nonzero exit, missing/partial result, NaN objective, timeout, both memory breaches, private hash/cohort/source/input mismatch and soft-readiness miss stop safely. Use deterministic process/time mocks, not real 150-second sleeps. |
| Serial registry | src/gamerel/sweep.py; tests/test_sweep.py | Mock 16 members with exact four-per-arm membership and private hashes; failure at member j prevents j+1 launch and retains earlier checkpoints. Reject partial selection, altered fingerprints, output collisions and orphan artifacts; keep Turbo-CF behavior intact. |

Test exact boundary behavior for the prospective 120 s readiness and 150 s hard
caps and 1433.6/1792 MiB memory boundaries, including bool/NaN/Infinity rejection.
A successful research fixture must carry the approved manifest/member hashes,
full provenance, private aligned metrics and parent-only final eligibility. A
training/feasibility fixture can never produce research eligibility. All tests
use synthetic fixtures/mocks; no real candidate or hidden test split is needed.

## Remaining decisions and risks

Approve or reject the prospective resource policy independently; this document
has not changed executable limits. Approve/review the narrow implementation and
its synthetic failures before creating a frozen approved campaign manifest or
issuing separate real-execution authorization. No new checkpoint is implicitly
authorized. Original W3 readiness remains NO-GO throughout this review.

One W3 point cannot bound every candidate or future system load. Ten iterations
are a fixed budget, not global convergence; confidence distributions and per-user/
item strength differ even after equal mean excess confidence. Objective magnitudes
across different confidence matrices are not ranking-quality comparisons.
Validation-selected conclusions remain exploratory; H1 ownership, separate RQ2
and the unapproved final protocol/test-isolation requirements are unchanged.

## December 16 implementation contract — synthetic only

Implementation is ready for independent code review, not real execution approval.
The original PROPOSED manifest, candidate combinations, calibration, ten fixed
iterations, ownership selection/tie rules and W3 NO-GO remain unchanged.
No live Steam approval/scope record is generated. All test approvals identify
synthetic_fixture and the exact existing tests/fixtures path/content.

### Narrow source boundaries

- research.py: pinned manifest/scope parsing, scientific membership, source/input/
  environment checks, loaded-data/mapping fingerprints, private-artifact admission
  and resource/readiness outcome verification. It contains no solver or evaluator.
- benchmark.py: the existing supervisor has a mutually exclusive
  --ials-research-validation route. It passes exact approval identities to its one
  isolated worker and checks parent-only eligibility. Legacy purposes retain their
  previous caps and forced selection exclusion.
- validation.py: the existing single-use private capability now has separate
  feasibility and research issuers. Research rechecks a live supervisor, exact
  config and approval identities before the canonical loader, verifies loaded
  provenance before ALS, then reuses the original evaluator and writer.
- sweep.py: execute_research reuses sequential atomic checkpointing and stops on
  the first failed admission. select_research independently verifies all 16 exact
  approved members/public/private hashes before producing a winner table. Existing
  Turbo-CF limits and its helper defaults remain unchanged.

### Approval schema and four distinct digests

A future independently reviewed manifest needs schema_version=1,
status=APPROVED, execution_authorized=true, purpose=ials_research_validation,
safe campaign_id, dataset_class, configuration_base, the 16 full candidates,
the exact research policy and provenance. dataset_class is synthetic_fixture or
cpgrec_train_valid; real approval additionally requires an identified reviewed
Git revision. Synthetic grants cannot resolve to another dataset even if its
bytes are copied. All four exact fixture fingerprints are retained.

configuration_base contains data_dir and the original full evaluation settings.
provenance freezes input_files, source_sha256, environment, data, mapping,
evaluation, item_group_definition, tail_definition, code_head and cohort. Mean
calibration still includes every owned training edge, including zero weights.
The original W0-W3 weight definitions and numerical ALS objective are unchanged.

The separate private execution scope needs safe scope_id, purpose, explicit
execution_authorized=true, manifest_sha256, dataset_class, the ordered exact
candidate_ids, registry_file and private_directory. Both output fields must be
absolute paths, so relocating the scope file cannot change their meaning. The
scope is outside Git or in an
ignored private directory. It pins the exact registry and deterministic member
output/private paths; a fresh path cannot silently reuse the same scope. Existing
files cause refusal, and no automatic retry exists.

The CLI requires --approved-manifest plus --manifest-sha256 and --execution-scope
plus --scope-sha256 for an individual research member. The serial route uses
--research-manifest and additionally requires --execute. The schema booleans and
run IDs cannot independently authorize execution. Hashes must be independently
reviewed/pinned; deliberately forging every local control file is outside this
misuse-protection contract.

Keep these digests distinct: manifest raw bytes, private scope raw bytes, actual
execution-config raw bytes and existing normalized portable public configuration.
Startup tickets bind both approval digests/member identity, actual worker/live
supervisor PIDs, exact purpose, config digest, 150 s/1792 MiB and RAM preflight.
The worker's initially pending result is never selectable. Parent checks then
produce orthogonal hard-resource, provenance and readiness outcomes. A completed
valid soft-readiness miss remains preserved/ineligible and stops the registry.
Nonfinite/malformed worker output is retained as ignored .partial diagnosis and
cannot leave a misleading successful public record.

Research wall time includes worker supervision plus parent admission checks;
both components are recorded. Preflight is before the timer and final metadata
writing after it. This does not redefine historical feasibility timing. Worker
peak monitoring remains sampled, not a hard OS quota or total-machine memory cap.

### Synthetic verification and remaining execution gate

tests/test_research_campaign.py exercises fixture-bound approvals, mutation and
cross-purpose rejection, single-use capabilities, process/resource mocks,
parent-only eligibility, readiness/hard-limit boundaries, nonfinite/missing/
malformed/private-corrupt artifacts, actual train/valid file-open tracing and
complete versus interrupted 16-member registries. No real dataset is opened.

Before freezing a real APPROVED manifest: independently review/commit the exact
implementation, verify the source revision/hashes and numerical environment,
reconcile the four committed train/valid input identities, maps/cohort/groups/tail
and full expanded configurations, and review the private output namespace. Only
then can a separately hash-pinned manifest/scope be approved and real execution
explicitly authorized. Dates and passing synthetic tests grant no data access.
