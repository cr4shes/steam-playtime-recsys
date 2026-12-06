# Student correction and evidence sheet — December6 workload

Prepared early on December5,2026, using actual recorded execution timestamps.
This is a targeted student editing handoff, not a manuscript rewrite. The report
source, five-page review PDF and submitted Proposal v5 are preserved. All findings
below are **validation-only, post-hoc and exploratory**, not held-out performance
or causal conclusions. The student remains the final academic author/editor.

## 1. Preserve the original question and the negative ownership result

At fixed second-order Turbo-CF, alpha0.5, power1, W0 ownership NDCG@20 is
0.514147 versus W2 0.508472 and W3 0.508310 (50,000 warm users,116,314 targets).
Median-engaged relevance is a new secondary outcome, discovered post-hoc:
34,106 targets on21,223 eligible users; W0 NDCG0.356341 versus W2 0.368568.
Label original ownership H1/RQ1 primary and game-relative median engagement
H1b/RQ1b secondary; Q75 and H60 are sensitivities. Do not substitute engaged
performance for a successful primary H1 result or call it measured preference.
See [target protocol](evaluation_targets.md) and [engaged results](../reports/engaged_validation.md).
The historical unrecovered played-only claim remains unverified; these newly
specified, hashed analyses do not retroactively establish its provenance.

## 2. Same users: disjoint targets and direct movement

The [mechanism evidence](../reports/dec06_mechanism.md) retains the same21,223
median-eligible users. Empty category truth gets Recall/NDCG=0 in the primary
means. The independent preview's below/zero and missing differences used
nonempty-user averaging; do not put them in a table claiming fixed users.

| Category | Targets | Nonempty users / fixed21,223 | Fixed-user delta N20 [95% CI] | Nonempty-user delta N20 | Direct net hits20 |
|---|---:|---:|---|---:|---:|
| Positive observed >= training median | 34,106 | 21,223 | +0.012227 [0.010511,0.013938] | +0.012227 | +580 |
| Below median or observed zero | 20,717 | 7,733 | -0.004021 [-0.004867,-0.003203] | -0.011035 | -268 |
| Missing duration | 21,463 | 6,349 | -0.001684 [-0.002430,-0.000937] | -0.005628 | +73 |

A/B/C partition76,286 applicable targets; one additional observed-positive cold
item has no training median/rank. All76,287 selected-user targets are accounted
for. It remains an ownership miss. For each arm all21,223 top20 lists exactly
match prior caches. New full-catalog target ranks show improved/worse/tied counts
16,995/8,643/8,468;9,026/8,958/2,733;9,354/8,141/3,968. All three median rank
changes are0; full quantiles and top20 gains/losses are in the linked evidence.
These counts support actual rank movement, not uniform promotion/demotion of
entire categories. Missing targets gain73 aggregate hits yet lose macro NDCG;
there is no contradiction because user averaging and rank discounts differ.
Subgroup NDCGs have different ideal denominators and do not sum to ownership NDCG.

## 3. Correct the cohort interpretation

Replace any wording like 'cohort selection matters independently of target
relevance' with: **The engaged cohort is outcome-defined by observed validation
duration labels. Conditioning on that subset also changes ownership comparisons;
it does not identify an independent cohort effect or a pre-existing user type.**
For example, ownership W2-W0 NDCG is+0.005478 within median-eligible users but
-0.005676 in all50,000 users. This is descriptive outcome conditioning, not a
causal decomposition. Same-user disjoint-target comparisons control their user
denominator, not the selection of those21,223 users from the population.

## 4. Training-only observability: association, not exclusive cause

Observed training-duration share includes recorded zeros as observed. The
exhaustive strata <=50%,(50%,90%],>90% contain17,208/19,501/13,291 users.
Ownership W2-W0 NDCG differences are-0.001110[-0.002674,0.000436],
+0.000030[-0.001727,0.001802],-0.019959[-0.023008,-0.016952]. Median training
history sizes are7/15/8 interactions. These strata use training only, but activity,
item composition and missingness mechanisms may also differ. Do not attribute
the differences exclusively to observability or infer causal user types.

## 5. H60 and the recommendation-playtime proxy

On H60 eligible users GLOBAL NDCG0.385415 and W1 0.383225 exceed W2 0.374489;
median/Q75 favor W2/W3. Across all50,000 users' top20 slots, the training-item
median proxy exp(mean(log1p(median minutes)))-1 is W0 236.244, W2 230.093,
GLOBAL299.357 and W1 342.082 minutes. The unit is a recommendation slot, not a
unique game. Exclude/count undefined training medians:21/28/22/24 slots out of
1,000,000 respectively; do not impute zero. Exact formula/values take precedence
over approximate external previews (238/231/301/344), whose calculation artifacts
were not supplied. This observational association is compatible with task-dependent
recommendation composition; it does not prove intrinsic game length or a causal
explanation of H60. Do not overwrite original H60 measurements.

## 6. Missingness remains a major limitation

Validation has42,129 missing-duration targets and4,898 observed zeros; missing
is never zero. There are13,721 users with every validation duration missing.
Median-eligible/empty-user groups have mean validation missing shares0.123284/
0.518167 and mean training missing shares0.261314/0.416473. No missing-at-random
assumption is established. Engaged outcomes omit unobserved labels and therefore
cannot estimate preference for every ownership interaction. Training-item
thresholds and recommendation proxies include observed zeros; all fitting uses
training alone. No temporal or completion-time interpretation is justified.

## 7. Assignment controls: retain negative-control status

Under full ownership W2_SHUF seeds0/1/2 give NDCG0.510462/0.510891/0.509862,
above W2 0.508472 but below W0. GLOBAL_SHUF0 0.495526 exceeds GLOBAL0.492056.
On median-engaged users W2 0.368568 exceeds its shuffled0.350325/0.350266/
0.349894, and GLOBAL0.360877 exceeds GLOBAL_SHUF0 0.352288. Each shuffle
preserves ownership edges, per-item weight multisets/means and missing weights.
W2 item means are approximately0.525; GLOBAL means vary0.062314–0.971682.
Assignment changes user-weighted histories/degrees and graph structure even when
item means are fixed. Outcome conditioning is also present. Thus per-item means
alone do not explain shuffle differences; exact causal mechanisms remain open.
These are negative controls, not new recommenders, formal permutation tests or
proof that playtime is useless. Three W2 seeds/one GLOBAL seed do not estimate
general shuffle variability. Source: [engaged evidence](../results/engaged_evidence.json).

## 8. Spectral alpha0.7 diagnosis: update obsolete uncertainty

Replace the draft page3 sentence saying the cause was not isolated. At W0
alpha0.7 maximum graph eigenvalue22.329153 and nine modes>2 meet second-order
f(t)=2t-t², negative above2: f(max)=-453.932760. W2 has ten modes>2. In the
fixed256-user diagnosis popularity–mean eligible-score association changes
+0.961754 to-0.963650 and typical popular relevant rank12 to2375. Full-validation
W0 NDCG changes0.015412 to0.471665 under diagnostic P/lambda_max(P), while
original linear alpha0.7 gives0.444396. These measurements support excessive
negative polynomial amplification, not a proven coding defect or desirable
99% tail share. Spectral rescaling is a diagnostic outside the original method.
Alpha0.5 radius1 under weighted degree normalization is a distinct operation.
No universal safe alpha range is established. [Spectral controls](../reports/dec05_scientific_controls.md).

## 9. Fixed, selected-alpha and shrinkage findings must stay separate

Fixed alpha0.5 ordering is W0>W2>W3>W1; best of {0.3,0.5,0.7} is0.3 for all
arms, ordering W0>W3>W2>W1. W3-W2 at selected0.3 is only0.000419 NDCG, with no
independent significance established. Never call0.3 globally optimal or attach
fixed-alpha intervals to selected results. W2's selected coverage0.933279 is
highest among NDCG-selected configurations, not a universal claim over the grid.
At fixed alpha0.5 lambda0/3.75/15/60 gives sparse hits59/55/54/54 on the same
516 targets/273 unique games; no positive lambda improves over W2. Global
lambda1e9 gives50 sparse hits, NDCG0.492056 and coverage0.623130 vs W2's
0.508472/0.692681; it approximates the global reference within1.36e-5 and is not
primary W3. Keep these exploratory lambda findings conditional on alpha0.5,
power1 and the selected protocol. Coverage, tail share and sparse recall are
separate outcomes. [Sensitivity evidence](../reports/early_dec05_sensitivity.md).

## 10. Inference, manuscript edits and remaining work

New mechanism intervals:10,000 paired whole-user percentile bootstrap resamples,
PCG64 seed20261204,batch16,95%,linear quantiles. Fixed-cohort category draws are
shared; nonempty groups/observability strata resample within their stated user
population. They are pointwise exploratory intervals, not multiplicity-adjusted
or independent confirmation after validation selection. No new Wilcoxon test.
User bootstrap fixes training/items/models/seeds; those uncertainties remain.
Do not describe confidence intervals excluding zero as proof of a causal effect.

The old Abstract's 'These matched alpha grid selects0.3...' should become 'The
matched three-value alpha grid selects0.3 for every scheme on validation.' Fit
new material selectively into the existing required sections; link complete
records instead of crowding the5–6 pages. Apply the actual course IEEE template,
student author/affiliation, readable equations/tables, citations/DOIs and inspect
every final PDF page. The preserved review layout is not certified official
formatting. No course AI-use policy has been verified; review actual instructions.
A factual disclosure, if appropriate: 'AI tools supported software, analysis and
drafting; the author verified and revised the submitted work.' Do not claim
student verification already occurred or imply unassisted authorship.

The [protocol-lock draft](PROTOCOL_LOCK_DRAFT.md) keeps ownership primary,
median engagement secondary and Q75/H60 descriptive, with explicit cold/empty
policies and proposed inference. Existing documentation supports held-out duration
labels where observed; no test records were read. iALS/three seeds remain an
unmet proposal deliverable. The [schedule](RESEARCH_SCHEDULE_DEC05.md) prioritizes
student report revision through December11 and implementation/demo through
December23. This sheet certifies neither final manuscript readiness nor test access.
