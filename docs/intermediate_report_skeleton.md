# Game-Relative Playtime Weighting for Steam Game Recommendation

Intermediate report draft - December 7, 2026. Student-review preview; provisional IEEE conference layout.

## Abstract

Cumulative playtime provides a richer interaction signal than game ownership,
but its scale varies across games. This project compares binary ownership (W0),
logarithmic duration (W1), within-game percentiles (W2), and percentiles shrunk
toward a global distribution (W3) within a common Turbo-CF pipeline. All
preprocessing and graph statistics use training data only. Original ownership
retrieval is the primary outcome; median-engaged retrieval is a post-hoc
secondary analysis. On {{data/valid_users::,d}} validation users, fixed-parameter
NDCG@20 is {{primary/W0/ndcg@20::.6f}} for W0 and
{{primary/W2/ndcg@20::.6f}} for W2, although W2 has wider catalog coverage.
Matched selection from alpha values {0.3,0.5,0.7} retains W0 as the accuracy
leader. No tested positive shrinkage improves sparse-item recall over W2.
An engaged-target comparison reverses the W2-W0 NDCG difference, but changes both
relevance and an outcome-defined cohort. Same-user disjoint targets clarify this
dependence without establishing causality. Spectral diagnostics and shuffled
assignment controls constrain interpretation. These preliminary validation
findings establish neither held-out test superiority nor a general benefit
of playtime weighting.

## Introduction

Game recommendation must infer interests from behavior that has several possible
interpretations. Owning a game indicates an interaction, while the recorded time
spent playing it describes an additional aspect of engagement. Neither directly
measures satisfaction. A short recorded duration may reflect limited available
time or an unfinished game, and absence of an interaction does not establish
dislike. The distinction between implicit observations and explicit preference is
central to confidence-based collaborative filtering [1]. It also motivates
evaluating the information in duration without treating minutes as ratings.

Raw durations present a further difficulty: the same number of minutes can occupy
different positions in different games' playtime distributions. A player may be
unusually engaged with one game while recording an ordinary duration in another.
SCGRec motivates game-specific dwelling-time percentiles for this reason [2].
However, a percentile estimated from a small set of observed durations can change
substantially when a few observations change. Missing durations further separate
the evidence that a game is owned from the evidence about how long it was played.
The present study therefore examines both game-relative weighting and a simple
shrinkage rule that reduces reliance on small local samples.

Two original research questions guide the comparison. Primary RQ1 asks whether
game-relative playtime weights improve held-out ownership recovery over binary and
logarithmic weights when the recommendation model and evaluation protocol are
held constant. RQ2 asks whether shrinking local percentiles toward the global
training distribution helps games with few observed playtimes. Accuracy is
considered alongside catalog coverage and tail share because recovering more
targets and distributing recommendation slots more broadly are different outcomes.
CPGRec provides a relevant game-recommendation setting for considering accuracy
and diversity together [3]. The post-hoc RQ1b secondary analysis asks how the
comparison changes when relevance requires game-relative engagement; it cannot
replace the primary ownership question or identify an independent user type.

The contribution is a controlled operationalization of these questions within
Turbo-CF [4], rather than a new graph architecture. The pipeline separates weighted
graph input from ownership masking, fits all duration transformations on training
data, and preserves the same full catalog and, within each stated target analysis, relevance definition
across arms.
The intermediate results concern the supplied validation split and recovery of
held-out interactions. They do not identify causal effects of playtime, predict
future playtime, or establish which recommendations players would enjoy.

## Related Work

Hu, Koren and Volinsky [1] distinguish binary preference indicators from the
confidence attached to implicit observations. Their implicit-feedback matrix
factorization minimizes a confidence-weighted squared-error objective over all
user-item pairs and uses alternating least squares. Confidence may grow linearly
with an observation or through a logarithmic transformation. This motivates
retaining a binary reference and a duration-sensitive reference. The present W1
is a logarithmic matrix-entry weight, however, rather than the complete
confidence-weighted ALS objective. The confidence multiplier in [1] and the
normalization exponent in Turbo-CF have different roles; they must not be
interpreted as the same hyperparameter.

Yang et al. [2] propose SCGRec for Steam recommendation by combining personalized
representations, game context and social information. Its time-aware aggregation
uses each duration's percentile within the corresponding game, then normalizes
these values across the user's engaged games. This is direct precedent for
interpreting duration relative to game context. Our W2 adopts the underlying
percentile idea with an explicitly defined empirical midrank and positive floor,
and inserts the resulting values into a Turbo-CF interaction matrix. It does not
implement SCGRec's user-normalized aggregation, learned representations, contextual
graphs or social attention. Consequently, a comparison among W0-W3 cannot be
reported as a benchmark comparison against the complete SCGRec method.

Li et al. [3] introduce CPGRec, a framework that combines accuracy-oriented game
connections with category-aware diversity and popularity-guided propagation.
Its combined module also reweights negative-sample scores to balance its
objectives. The authors release Steam data and code, making this work relevant to
the project's dataset setting as well as its attention to recommendation breadth.
Our tail-share measurement concerns item popularity, but W3 shrinks duration
percentiles according to observed sample size. It does not reproduce CPGRec's
category modeling, popularity-dependent graph updates or training objective.

Park, Shin and Shin [4] develop Turbo-CF using polynomial filters over a normalized
item-item graph, avoiding explicit matrix decomposition and learned embeddings.
This provides a compact setting in which input weighting can be varied while
retaining the scoring rule. The project follows the reference graph and filter
equations, with documented CPU execution, training-only construction and separate
binary masking. Published benchmark accuracy and timing are not transferred to
this Steam implementation.

Evaluation choices also affect the interpretation. Krichene and Rendle [5] show
that sampled ranking metrics can reverse comparisons made with exact metrics,
supporting full-catalog evaluation here. Cawley and Talbot [6] explain how selection
on finite validation data can bias subsequent performance claims. Accordingly,
paired analyses following validation-based filter selection remain exploratory.
Bootstrap resampling [7] estimates uncertainty in paired user means; signed-rank
analysis [8] addresses a different rank-based hypothesis and is supplementary.
These methodological distinctions help separate evidence about the weighting
signal, the chosen model configuration and the evaluation cohort, rather than
attributing every observed change to better preference measurement.

## Proposed Work

Let \(B_{ui}=1\) denote an owned training game and \(t_{ui}\) its duration in
minutes when observed. Weighted input is \(R_{ui}=B_{ui}w_{ui}\); unobserved
user-game pairs remain zero. Training alone defines user/item indices, the
catalog, duration statistics and graph degrees. An observed zero-minute duration
is distinct from a missing value. The four core schemes are

\[
\begin{aligned}
\mathrm{W0}:\quad&w_{ui}=1,\\
\mathrm{W1}:\quad&w_{ui}=\log(1+t_{ui}/60),\\
\mathrm{W2}:\quad&w_{ui}=0.05+0.95p_i(t_{ui}),\\
\mathrm{W3}:\quad&w_{ui}=0.05+0.95q_i(t_{ui}).
\end{aligned}
\]

For the multiset \(T_i\) of observed training durations of game \(i\), including
zeros, \(n_i=|T_i|\) and the midrank percentile is

\[
p_i(t)=\frac{L_i(t)+\tfrac12 E_i(t)}{n_i}.
\]

Here \(L_i(t)\) counts training durations strictly below \(t\), and \(E_i(t)\)
counts durations equal to \(t\); this is the empirical midrank, including ties.
W3 combines this local estimate with the corresponding midrank
\(p_{\mathrm{all}}(t)\) over all observed training durations:

\[
q_i(t)=\frac{n_i p_i(t)+\lambda p_{\mathrm{all}}(t)}{n_i+\lambda},
\qquad \lambda=15.
\]

Equations (1)-(3) keep the proposal's weighting definitions; the fixed floor is
epsilon=0.05. The local contribution increases with \(n_i\); large samples approach W2, while
small samples give more influence to the global distribution. This is the
project's shrinkage rule, without a claim of calibrated posterior uncertainty.
Missing durations receive percentile 0.5 in W2/W3, including games without observed
durations. W1 imputes the global observed training median before transforming;
observed zeros retain weight zero. If no duration is observed anywhere, W1 uses
its declared binary fallback. The separate sensitivity arm
\(\mathrm{W1\_EPS}=\max(\mathrm{W1},0.05)\) does not replace the core W1.

Turbo-CF [4] constructs

\[
\widetilde R=D_U^{-\alpha}RD_I^{\alpha-1},\qquad
P=(\widetilde R^\top\widetilde R)^{\circ s},\qquad
S=Rf(P),
\]

where degrees are weighted row/column sums, \(\circ s\) denotes elementwise
power, and \(S\) contains recommendation scores. The first comparison fixes
\(\alpha=0.5\) and \(s=1\), testing the same reference filters for every weight:

\[
f_1(P)=P,\quad f_2(P)=2P-P^2,\quad
f_3(P)=P+0.01(-P^3+10P^2-29P).
\]

Equations (4)-(5) specify the unchanged reference normalization and filters.
The graph diagonal is retained, and zero degrees are handled safely. The CPU
implementation uses sparse user input and batches scoring; only item-item
matrices are dense. Independent small-matrix calculations check these filters.
All owned games are excluded through \(B\), so a zero W1 entry cannot accidentally
make an owned game eligible for recommendation.

For each warm validation user \(u\) with held-out target set \(T_u\), all
unowned training-catalog games are ranked;
ties follow stable training-catalog order. Every held-out interaction is relevant
regardless of duration. Recall@K divides hits by that user's full target count.
Binary NDCG@K sums relevant-position discounts \(1/\log_2(r+1)\), divided by the
ideal sum for \(\min(K,|T_u|)\) targets. Macro means weight users equally.
Cold-item targets remain misses in both denominators. We report K=10 and 20,
with validation NDCG@20 selecting preliminary filters and lower order breaking
exact ties.

Coverage@20 is the fraction of catalog items recommended at least once. Tail
Share@20 is the fraction of actual recommendation slots assigned to the
least-popular \(\lceil|I|/3\rceil\) games, using binary training ownership
counts and catalog-order boundary ties. RQ2 groups use observed-duration counts
\(n_i<30\), \(30\le n_i<100\), and \(n_i\ge100\). Group recall uses relevant
interaction counts; group coverage uses group catalog size. Neither is macro
user NDCG. Stable per-user outputs permit paired comparisons and whole-user
bootstrap resampling [7]. These intervals hold preprocessing and models fixed;
they do not capture uncertainty from validation selection [6]. The complete
policies are specified in the [experiment protocol](EXPERIMENT_PROTOCOL.md).

The primary ownership definition retains every validation interaction, regardless
of duration. The post-hoc median-engaged definition instead requires positive
observed duration at least the game's observed training median (linear quantile,
including training zeros). Missing validation duration is not imputed. Cold games
and games without observed training thresholds cannot supply relative labels.
Estimand A averages users with nonempty engaged truth; estimand B retains all
original warm users with empty-truth Recall/NDCG zero. The same-user disjoint
analysis fixes A's users across engaged, observed below-median or zero, and
missing targets, assigning zero for empty subgroup truth. Their NDCGs have
different ideal denominators and do not add to ownership NDCG. Q75 and H60 are
separate descriptive sensitivities, not alternative primary outcomes.

Controls are distinct from the four proposal schemes. GLOBAL is the finite
W3 endpoint lambda=1e9, approximating global-percentile weights; its maximum
measured weight deviation from the pure global reference is
{{endpoint/measured_max_abs_weight_deviation::.3g}}. W2_SHUF permutes eligible
observed weights within each game, preserving the weight multiset and neutral
missing weights. GLOBAL_SHUF applies the same control to GLOBAL. Their fixed
permutation seeds are negative controls, not new recommenders or formal
permutation tests. W1_CAL remains a separately named scale control: positive
global rescaling cancels in the normalized graph and only scales scores in exact
arithmetic. Spectral rescaling, discussed below, changes the filter input and
is a diagnostic outside the primary Turbo-CF method.

## Experimental Results

**Dataset and integrity.** Table I describes model-development data. Released
training files terminate mid-record; only complete aligned game/time lines are
retained. Training has {{data/train_missing_durations::,d}} missing durations
and {{w1/zero_duration_interactions::,d}} observed zeros. The saved audit finds
no train/validation duplicates or overlapping pairs, invalid observed durations
or blank identifiers. All validation users are warm;
{{integrity/cold_item_interactions/valid::d}} targets on
{{integrity/cold_item_counts/valid::d}} unseen games remain ownership misses.
The full {{data/train_items::,d}}-item training catalog remains the candidate
universe. No held-out test evaluation is performed.

Table I. Development data; distinct games differ from interaction counts.

| Split | Users | Games | Interactions |
|---|---:|---:|---:|
| Train | {{data/train_users::,d}} | {{data/train_items::,d}} | {{data/train_interactions::,d}} |
| Validation | {{data/valid_users::,d}} | {{audit/valid/items::,d}} | {{data/valid_interactions::,d}} |

**Baselines and fixed-parameter RQ1.** Historical MostPopular gives Recall@20
{{baseline/mostpopular_W0/recall@20::.6f}} and NDCG@20
{{baseline/mostpopular_W0/ndcg@20::.6f}}. ItemKNN is a separate neighborhood
diagnostic, not the primary backbone. The matched linear/second-order/cubic
comparison selects second-order by validation NDCG@20 for every core weight at
alpha=0.5, power=1. Fig. 1 compares fixed-parameter accuracy and coverage;
Table II supplies complementary Recall and tail share. W2/W3 cover more items
but do not exceed W0 in ownership NDCG. GLOBAL is a control, not primary W3.

![Figure 1. Fixed second-order Turbo-CF, alpha=0.5, power=1: macro ownership NDCG@20 and catalog Coverage@20 on the same {{data/valid_users::,d}} users and {{data/valid_interactions::,d}} targets. GLOBAL is the finite lambda=1e9 endpoint control. Panels show descriptive validation means; no statistical-superiority claim is implied.](../reports/figures/report_primary_weighting.png)

Table II. Fixed alpha=0.5 Recall and Tail Share@20; NDCG and coverage are in Fig. 1.

| Weight | Recall@20 | Tail Share@20 |
|---|---:|---:|
| W0 | {{primary/W0/recall@20::.6f}} | {{primary/W0/tail_share@20::.6f}} |
| W1 | {{primary/W1/recall@20::.6f}} | {{primary/W1/tail_share@20::.6f}} |
| W2 | {{primary/W2/recall@20::.6f}} | {{primary/W2/tail_share@20::.6f}} |
| W3 | {{primary/W3/recall@20::.6f}} | {{primary/W3/tail_share@20::.6f}} |
| GLOBAL | {{primary/GLOBAL/recall@20::.6f}} | {{primary/GLOBAL/tail_share@20::.6f}} |

Original W1 gives {{w1/zero_duration_interactions::,d}} owned edges zero graph
weight, leaving {{w1/zero_weight_users::d}} zero-weight users and
{{w1/zero_weight_items::d}} zero-weight games. Binary ownership masking remains
intact. W1_EPS increases NDCG from {{primary/W1/ndcg@20::.6f}} to
{{eps/ndcg@20::.6f}}, but also changes positive durations below
{{eps/minutes::.3f}} minutes; it does not silently redefine W1.

**Matched alpha sensitivity.** Each core scheme receives the same grid
{0.3,0.5,0.7}, second-order filter, power=1, batch=256, epsilon=0.05 and
lambda=15. Validation ownership NDCG@20 is primary; Recall and coverage are
descriptive. Exact ties choose closest to 0.5, then lower. Prior alpha=0.5
results are reused only after matching input, implementation, settings, cohort
and artifact identities. No alpha-lambda joint optimization is performed.

All schemes select 0.3, only the best value within this three-value validation
grid (Table III), not a global optimum. Ordering changes from W0 > W2 > W3 > W1
at fixed alpha=0.5 to W0 > W3 > W2 > W1 after matched selection. W3-W2 is
{{alpha/selected-W3-minus-W2::.6f}} NDCG at selected alpha, without independent
confirmation. W0 remains highest in accuracy; W2 has the widest coverage among
these NDCG-selected configurations. Fixed-alpha intervals do not transfer here.

Table III. Best validation alpha within {0.3,0.5,0.7}: 0.3 for each scheme.

| Weight | Recall@20 | NDCG@20 | Coverage@20 |
|---|---:|---:|---:|
| W0 | {{alpha/e05_W0_a03/recall@20::.6f}} | {{alpha/e05_W0_a03/ndcg@20::.6f}} | {{alpha/e05_W0_a03/coverage_at_max_k::.6f}} |
| W1 | {{alpha/e05_W1_a03/recall@20::.6f}} | {{alpha/e05_W1_a03/ndcg@20::.6f}} | {{alpha/e05_W1_a03/coverage_at_max_k::.6f}} |
| W2 | {{alpha/e05_W2_a03/recall@20::.6f}} | {{alpha/e05_W2_a03/ndcg@20::.6f}} | {{alpha/e05_W2_a03/coverage_at_max_k::.6f}} |
| W3 | {{alpha/e05_W3_a03/recall@20::.6f}} | {{alpha/e05_W3_a03/ndcg@20::.6f}} | {{alpha/e05_W3_a03/coverage_at_max_k::.6f}} |

**Spectral diagnosis, not method replacement.** At W0 alpha=0.7 the maximum
graph eigenvalue is {{spectrum/W0/07/maximum_eigenvalue::.6f}}, with
{{spectrum/W0/07/eigenvalues_gt_2::d}} modes above 2. The second-order response
f(t)=2t-t^2 is negative above 2; its response at the maximum eigenvalue is
{{spectrum/W0/07/dominant_second_order_response::.6f}}. At alpha=0.5 the measured
radius is {{spectrum/W0/05/maximum_eigenvalue::.6f}}. Full-validation diagnostic
controls and fixed-batch score/rank diagnostics support excessive negative
polynomial amplification as an explanation of the alpha=0.7 collapse. They do
not establish a coding defect, a universal safe alpha range or a causal model
of user preference. Explicit division by the spectral radius is a separate
diagnostic operation, not an unreported correction to the original equations.

**RQ2: bounded shrinkage.** Hold alpha=0.5, second-order and power=1 fixed.
Lambda values {0,3.75,15,60} probe sensitivity separately from alpha tuning.
Lambda=0 gives identical W2 training weights and independently tested small-matrix
graphs, scores and metrics; the valid W2 observation is the anchor. The sparse
band has {{lambda-group/0/n_lt_30/catalog_items::d}} catalog games and
{{lambda-group/0/n_lt_30/relevant_interactions::d}} relevant target interactions
on {{lambda-group/0/n_lt_30/relevant_unique_items::d}} unique games. Middle/dense
bands have {{lambda-group/0/n_30_99/relevant_interactions::,d}}/
{{lambda-group/0/n_ge_100/relevant_interactions::,d}} targets. All arms retain
identical targets and the same full-catalog ranking universe.

Table IV. Shrinkage at fixed alpha=0.5; sparse recall divides hits by {{lambda-group/0/n_lt_30/relevant_interactions::d}}.

| Lambda | NDCG@20 | Coverage@20 | Sparse hits | Sparse recall |
|---|---:|---:|---:|---:|
| 0 (W2) | {{lambda/0/ndcg@20::.6f}} | {{lambda/0/coverage_at_max_k::.6f}} | {{lambda-group/0/n_lt_30/hits@20::d}} | {{lambda-group/0/n_lt_30/recall@20::.6f}} |
| 3.75 | {{lambda/1/ndcg@20::.6f}} | {{lambda/1/coverage_at_max_k::.6f}} | {{lambda-group/1/n_lt_30/hits@20::d}} | {{lambda-group/1/n_lt_30/recall@20::.6f}} |
| 15 | {{lambda/2/ndcg@20::.6f}} | {{lambda/2/coverage_at_max_k::.6f}} | {{lambda-group/2/n_lt_30/hits@20::d}} | {{lambda-group/2/n_lt_30/recall@20::.6f}} |
| 60 | {{lambda/3/ndcg@20::.6f}} | {{lambda/3/coverage_at_max_k::.6f}} | {{lambda-group/3/n_lt_30/hits@20::d}} | {{lambda-group/3/n_lt_30/recall@20::.6f}} |

No tested positive lambda improves sparse recall over W2 (Table IV). Smaller
positive shrinkage recovers a hit relative to lambda=15 while still losing hits
to W2. This is an exploratory negative result conditional on alpha=0.5, the
selected protocol and few sparse targets. Observed-duration count also reflects
missingness, so sparse playtime support is not identical to game popularity.

**Post-hoc RQ1b: target and cohort dependence.** Median-engaged relevance yields
{{target-count/median/eligible_targets::,d}} targets on
{{target-count/median/eligible_users::,d}} eligible users. W0/W2 NDCG is
{{engaged/W0/median/A/ndcg@20::.6f}}/{{engaged/W2/median/A/ndcg@20::.6f}}.
Fig. 2 contrasts the existing ownership W2-W0 difference with this secondary
estimand. Both relevance and users change: eligibility is outcome-defined by
validation labels. This comparison neither isolates an independent cohort
effect nor rescues the negative primary ownership result.

Across original validation truth, {{target-exclusion/median/missing_validation_duration::,d}}
durations are missing and {{target-exclusion/median/zero_validation_duration::,d}}
are observed zeros. Neither supplies an engaged label; the exclusions are not
evidence of disinterest or missing-at-random sampling.

![Figure 2. W2-W0 absolute NDCG@20 differences: full ownership uses {{data/valid_users::,d}} users and {{data/valid_interactions::,d}} targets; median-engaged evaluation uses {{target-count/median/eligible_users::,d}} eligible users and {{target-count/median/eligible_targets::,d}} targets. Fixed second-order Turbo-CF, alpha=0.5, power=1. Existing pointwise 95% paired user-bootstrap intervals are exploratory; target definitions and outcome-defined cohorts both differ.](../reports/figures/report_target_dependence.png)

**Same users, disjoint targets.** Fix the
{{target-count/median/eligible_users::,d}} median-eligible users for all three
subgroups in Fig. 3. Engaged, observed below-median or zero, and missing-duration
targets respectively contain
{{disjoint/engaged/fixed_user_metrics/ndcg@20/W0@targets::,d}},
{{disjoint/below_or_zero/fixed_user_metrics/ndcg@20/W0@targets::,d}} and
{{disjoint/missing/fixed_user_metrics/ndcg@20/W0@targets::,d}} interactions.
One additional observed-positive cold-item target has no training median and
is inapplicable to this partition; it remains an original ownership miss.
Both arms give zero for empty subgroup truth. These all-user means differ from
nonempty-user subgroup means, and subgroup NDCGs do not add to ownership NDCG.

![Figure 3. Same {{target-count/median/eligible_users::,d}} users for each disjoint target group, including empty-truth users with zero scores. W2-W0 absolute NDCG@20 differences and pointwise exploratory 95% user-bootstrap intervals; second-order Turbo-CF, alpha=0.5, power=1. Missing duration is unknown, not observed zero. Fixing users within the outcome-defined cohort does not remove its selection limitation.](../reports/figures/report_disjoint_targets.png)

The fixed-user W2-W0 NDCG differences are positive for engaged targets and
negative for below-median/zero and missing-duration targets. Direct target-rank
measurements record actual movement, not uniform promotion of whole categories.
For missing targets, aggregate hit counts increase while macro NDCG decreases;
user weighting and rank discounts differ. The graph scores are unchanged across
these relevance analyses. Q75 and H60 remain separate sensitivities: GLOBAL and
W1 exceed W2 on H60 eligible-user NDCG, unlike median engagement. Training-median
recommendation proxies and training-only observability strata are descriptive
associations; neither establishes intrinsic game length, causal missingness
effects or pre-existing user types.

**Paired uncertainty and assignment controls.** Existing intervals use 10,000
paired whole-user percentile bootstrap resamples, PCG64 seed 20261204, batch 16,
95% confidence and linear quantiles. The fixed-cohort disjoint groups share user
draws. Intervals are pointwise, not simultaneous, and hold training, items,
models and permutation seeds fixed. They do not remove post-hoc selection [6],[7].
Supplementary ownership Wilcoxon tests [8] are two-sided asymptotic,
zero_method=wilcox, without continuity correction, using average ties and
12-decimal rounding only for signed ranks. Holm uses one 12-test family across
six core pairs and both metrics; it does not make selected-validation inference confirmatory. No new
inference or post-tuning significance tests were run for this report integration.

Under ownership, W2_SHUF seeds 0/1/2 give NDCG
{{engaged/W2_SHUF0/ownership/B/ndcg@20::.6f}}/
{{engaged/W2_SHUF1/ownership/B/ndcg@20::.6f}}/
{{engaged/W2_SHUF2/ownership/B/ndcg@20::.6f}}, above unshuffled W2 but below W0.
GLOBAL_SHUF0 similarly exceeds GLOBAL. On median-engaged targets, unshuffled W2
exceeds all three W2 shuffles, and GLOBAL exceeds its shuffle. Per-item weight
multisets remain fixed, but assignments change weighted user histories, degrees
and graph structure. Thus item means alone do not explain these outcomes;
mechanism attribution remains incomplete. Few fixed seeds do not establish that
playtime is useless, harmful or generally beneficial.

**Reproducibility and limitations.** The
[verified evidence index](../reports/report_numbers.md) links every empirical
number to saved JSON fields, exact configurations, source/data hashes and user/
target definitions. Full candidate catalogs, binary masking and stable ties are
shared within matched analyses. The input files are truncated releases; duration
missingness is substantial and missing-at-random is not established. Engaged
labels cannot recover unknown duration or measure satisfaction. Cumulative data
do not justify temporal, completion-time or causal claims. Evidence is conditional
on one validation split, fixed training and limited grids. iALS, protocol approval
and final held-out evaluation remain unfinished.

## Conclusion

The reproducible pipeline compares proposal W0-W3 under common full-catalog
ranking and binary ownership masking. W2/W3 increase fixed-parameter catalog
coverage but do not exceed W0 in primary ownership NDCG. Matched three-value
alpha selection retains W0 as the accuracy leader; positive shrinkage has no
demonstrated sparse-item recall benefit at alpha=0.5. Post-hoc median-engaged
results favor W2 over W0 within an outcome-defined cohort, while same-user
disjoint targets show different outcomes for observed low-duration and unknown
duration targets. These secondary results do not establish general preference
improvement. Spectral and shuffled controls clarify some behavior but leave
assignment, normalization and missingness effects incompletely explained.

The intermediate contribution is a controlled implementation and preliminary
evidence, including negative findings. Student revision, a frozen protocol and
the planned second backbone remain necessary before broader claims or separately
authorized final evaluation.

**Draft provenance.** AI tools assisted software, analysis, drafting and layout.
This integrated preview has not yet received final student verification. The
student must review the arguments, numerical definitions, citations and disclosure
under the actual course policy before taking responsibility for submission.

## References

1. Y. Hu, Y. Koren and C. Volinsky, “Collaborative Filtering for Implicit Feedback
   Datasets,” in *Proc. IEEE Int. Conf. Data Mining (ICDM)*, 2008, pp. 263-272,
   doi: [10.1109/ICDM.2008.22](https://doi.org/10.1109/ICDM.2008.22).
2. L. Yang, Z. Liu, Y. Wang, C. Wang, Z. Fan and P. S. Yu, “Large-scale
   Personalized Video Game Recommendation via Social-aware Contextualized Graph
   Neural Network,” in *Proc. ACM Web Conf. (WWW)*, 2022, pp. 3376-3386,
   doi: [10.1145/3485447.3512273](https://doi.org/10.1145/3485447.3512273).
3. X. Li, J. Ma, K. Liu, S. Feng, H. Zhang and Y. Wang, “Category-based and
   Popularity-guided Video Game Recommendation: A Balance-oriented Framework,”
   in *Proc. ACM Web Conf. (WWW)*, 2024, pp. 3734-3744,
   doi: [10.1145/3589334.3645573](https://doi.org/10.1145/3589334.3645573).
4. J.-D. Park, Y.-M. Shin and W.-Y. Shin, “Turbo-CF: Matrix Decomposition-Free
   Graph Filtering for Fast Recommendation,” in *Proc. Int. ACM SIGIR Conf.
   Research and Development in Information Retrieval*, 2024, pp. 2672-2676,
   doi: [10.1145/3626772.3657916](https://doi.org/10.1145/3626772.3657916).
5. W. Krichene and S. Rendle, “On Sampled Metrics for Item Recommendation,” in
   *Proc. ACM SIGKDD Int. Conf. Knowledge Discovery and Data Mining*, 2020, pp. 1748-1757,
   doi: [10.1145/3394486.3403226](https://doi.org/10.1145/3394486.3403226).
6. G. C. Cawley and N. L. C. Talbot, “On Over-fitting in Model Selection and
   Subsequent Selection Bias in Performance Evaluation,” *J. Mach. Learn. Res.*,
   vol. 11, pp. 2079-2107, 2010.
   [Journal article](https://jmlr.org/papers/v11/cawley10a.html).
7. B. Efron, “Bootstrap Methods: Another Look at the Jackknife,” *Ann. Statist.*,
   vol. 7, no. 1, pp. 1-26, 1979,
   doi: [10.1214/aos/1176344552](https://doi.org/10.1214/aos/1176344552).
8. F. Wilcoxon, “Individual Comparisons by Ranking Methods,” *Biometrics Bulletin*,
   vol. 1, no. 6, pp. 80-83, 1945,
   doi: [10.2307/3001968](https://doi.org/10.2307/3001968).
