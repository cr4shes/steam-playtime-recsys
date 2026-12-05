# Game-Relative Playtime Weighting for Steam Game Recommendation

Intermediate report draft - December 4, 2026. Preliminary validation evidence.

## Abstract

Cumulative playtime provides a richer interaction signal than game ownership,
but its scale varies across games. This project investigates whether interpreting
playtime relative to each game's observed distribution improves recovery of
held-out Steam interactions. Four weighting schemes are compared within the same
Turbo-CF graph-filtering pipeline: binary ownership, logarithmic duration,
within-game percentiles, and percentiles shrunk toward a global duration
distribution. All mappings, imputation statistics, percentile distributions and
graph normalization are fitted on training data. The usable training split
contains 149,377 users, 2,473 games and 3,608,947 interactions; validation contains
50,000 users and 116,314 interactions. Evaluation ranks the full training catalog
after independently masking owned games, and reports ranking accuracy, catalog
coverage and tail recommendation share. The intermediate study also examines
games with few observed durations and paired user-level uncertainty. These
matched alpha grid selects 0.3 for every scheme, with binary weighting retaining
the highest validation NDCG@20 (0.533654). W3 changes position relative to W2
after tuning, but no tested positive shrinkage improves sparse-item recall over
the W2 anchor. These selected-validation observations do not establish held-out
test performance or a general advantage for shrinkage.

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

Two research questions guide the comparison. RQ1 asks whether game-relative
playtime weights improve held-out interaction recovery over binary and
logarithmic weights when the recommendation model and evaluation protocol are
held constant. RQ2 asks whether shrinking local percentiles toward the global
training distribution helps games with few observed playtimes. Accuracy is
considered alongside catalog coverage and tail share because recovering more
targets and distributing recommendation slots more broadly are different outcomes.
CPGRec provides a relevant game-recommendation setting for considering accuracy
and diversity together [3].

The contribution is a controlled operationalization of these questions within
Turbo-CF [4], rather than a new graph architecture. The pipeline separates weighted
graph input from ownership masking, fits all duration transformations on training
data, and preserves the same full catalog and relevance definition across arms.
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
p_i(t)=\frac{|\{x\in T_i:x<t\}|+\tfrac12|\{x\in T_i:x=t\}|}{n_i}.
\]

W3 combines this local estimate with the corresponding midrank
\(p_{\mathrm{all}}(t)\) over all observed training durations:

\[
q_i(t)=\frac{n_i p_i(t)+\lambda p_{\mathrm{all}}(t)}{n_i+\lambda},
\qquad \lambda=15.
\]

The local contribution increases with \(n_i\); large samples approach W2, while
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
least-popular \(\lceil|I|/3\rceil=825\) games, using binary training ownership
counts and catalog-order boundary ties. RQ2 groups use observed-duration counts
\(n_i<30\), \(30\le n_i<100\), and \(n_i\ge100\). Group recall uses relevant
interaction counts; group coverage uses group catalog size. Neither is macro
user NDCG. Stable per-user outputs permit paired comparisons and whole-user
bootstrap resampling [7]. These intervals hold preprocessing and models fixed;
they do not capture uncertainty from validation selection [6]. The complete
policies are specified in the [experiment protocol](EXPERIMENT_PROTOCOL.md).

Two controls help interpret differences between weights. W2_SHUF permutes
observed-duration W2 assignments within each game while preserving its weight
multiset and leaving missing durations neutral. Three fixed shuffle seeds provide
diagnostic evidence about duration-to-user assignment; they are not a formal
permutation test. W1_CAL is a separately labelled global scale control. Under
Turbo-CF's weighted-degree normalization, a positive global multiplier cancels
from the normalized graph and only scales scores, preserving rankings in exact
arithmetic. Configuration records retain input, mapping, source and cohort hashes
with parameters and resource measurements. Paired comparisons require matching
evaluation indices and provenance. These controls and records support attribution
of differences while keeping the core W0-W3 definitions unchanged.

## Experimental Results

**Dataset and integrity.** The usable train/validation statistics are in Table I.
The released training files terminate mid-record; only complete, aligned game/time
lines are retained. Zero recorded duration is treated as observed ownership, not
as missing. There are 1,314,514 missing training durations and 59,483 zero-minute
interactions. Train/validation checks find no duplicate pairs, overlap, negative
or nonfinite observed durations, or blank identifiers. Ten targets on nine games
absent from training remain misses; all validation users are warm. The full
2,473-item training catalog remains the ranking universe. No held-out test data
is accessed in this study.

Table I. Dataset used for model development.

| Split | Users | Distinct games | Interactions |
|---|---:|---:|---:|
| Usable train | 149,377 | 2,473 | 3,608,947 |
| Validation | 50,000 | 2,110 | 116,314 |

**Baselines and filter choice.** Historical MostPopular validation results are
Recall@20=0.458045 and NDCG@20=0.223265. ItemKNN was also implemented as a diagnostic;
its neighborhood-size comparison is separate from the Turbo-CF study. A controlled
W0-W3 comparison of linear, second-order and cubic filters at alpha=0.5, power=1
selects second-order by validation NDCG@20 for every scheme. The fixed-alpha values
are retained in Table II. W2/W3 have wider coverage than binary W0 but lower NDCG.
W1's original logarithm gives 59,483 owned edges zero graph weight, leaving 38
zero-weight users and nine zero-weight games, while the binary mask remains intact.
Its separately labelled W1_EPS floor increases NDCG@20 from 0.471099 to 0.472344;
the floor also changes short positive durations below about 3.076 minutes.

Table II. Established fixed alpha=0.5, second-order results.

| Weight | Recall@20 | NDCG@20 | Coverage@20 | Tail Share@20 |
|---|---:|---:|---:|---:|
| W0 | 0.720465 | 0.514147 | 0.615042 | 0.002808 |
| W1 | 0.684289 | 0.471099 | 0.669632 | 0.003652 |
| W2 | 0.719309 | 0.508472 | 0.692681 | 0.003620 |
| W3 | 0.719156 | 0.508310 | 0.681359 | 0.003399 |

**Matched alpha sensitivity.** Every core scheme receives exactly the same
alpha choices {0.3,0.5,0.7}, with second-order filtering, power=1, batch=256,
epsilon=0.05 and lambda=15 fixed. The primary criterion is validation NDCG@20;
Recall and coverage are descriptive secondary outcomes. Exact ties would select
the alpha closest to 0.5, then the lower value. The four prior alpha=0.5 results
are reused only after matching input hashes, numerical implementation, settings,
cohort and artifacts. Eight new configurations complete the grid. No alpha-lambda
joint optimization is performed.

All four schemes select alpha=0.3 (Table III). The ranking changes from
W0 > W2 > W3 > W1 at alpha=0.5 to W0 > W3 > W2 > W1 after matched selection.
W0 remains highest in NDCG and Recall. W3's advantage over W2 at alpha=0.3 is
0.000419 NDCG, whereas it was lower at alpha=0.5. This reversal demonstrates
configuration dependence rather than an independently confirmed weighting gain.
All selected configurations improve both accuracy and coverage over their own
alpha=0.5 values. W2 retains the highest selected-config coverage, 0.933279,
compared with W0's 0.877477, at lower NDCG and Recall than W0.

Table III. NDCG-selected alpha from the identical three-value grid.

| Weight | Alpha | Recall@20 | NDCG@20 | Coverage@20 | Tail Share@20 |
|---|---:|---:|---:|---:|---:|
| W0 | 0.3 | 0.734023 | 0.533654 | 0.877477 | 0.016580 |
| W1 | 0.3 | 0.696073 | 0.475083 | 0.899717 | 0.017777 |
| W2 | 0.3 | 0.724471 | 0.518384 | 0.933279 | 0.020345 |
| W3 | 0.3 | 0.724807 | 0.518803 | 0.922766 | 0.019221 |

The negative alpha=0.7 outcomes are preserved: NDCG@20 ranges from 0.008532 to
0.015412, with Recall@20 from 0.010231 to 0.017207. Tail share approaches 99%,
which illustrates why maximizing a breadth measure is not a substitute for the
predeclared accuracy criterion. W2 is not the coverage leader at every alpha:
W1 has higher coverage at 0.7, despite severe accuracy loss. The cause of the
accuracy collapse is not isolated by this bounded study; no corrective change
to the reference graph/filter mathematics was introduced.

![Figure 1. Matched alpha sensitivity: NDCG and catalog coverage; no error bars or confirmatory inference.](../reports/figures/early_dec05_alpha.png)

**Bounded shrinkage sensitivity.** W3 uses the proposal's local/global percentile
mixture. Its positive baseline lambda=15 defines {0,3.75,15,60}; alpha=0.5,
second-order and power=1 remain fixed. Lambda=0 yields byte-identical W2 weights
on all 3,608,947 training interactions. Independent synthetic checks also match
matrices, graphs, scores and metrics, including tied/zero/missing durations.
Consequently, the W2 result is an explicitly equivalent lambda-zero anchor, not
a newly executed W3 run. The lambda=15 observation is reused; two new runs
measure 3.75 and 60.

The sparse band has 599 catalog games and 516 relevant target interactions on
273 unique games, matching prior evidence exactly. Middle/high bands contain
2,395/113,393 target interactions on 485/1,343 unique games. All lambda conditions
use the same 116,314 targets and rank against the full catalog. Table IV shows
that no positive lambda exceeds W2's 59 sparse hits. Reducing lambda from 15 to
3.75 recovers one sparse hit and improves NDCG slightly, yet still trails the
lambda-zero anchor. The tested rule therefore has no demonstrated sparse-item
recall benefit in this setting. Sparse target counts are limited, and observed
playtime counts also depend on missingness, so this is not a general rejection
of shrinkage or a pure popularity-group analysis.

Table IV. Shrinkage sensitivity at alpha=0.5; sparse denominator is 516 targets.

| Lambda | Recall@20 | NDCG@20 | Coverage@20 | Tail Share@20 | Sparse hits |
|---|---:|---:|---:|---:|---:|
| 0 (W2 anchor) | 0.719309 | 0.508472 | 0.692681 | 0.003620 | 59 |
| 3.75 | 0.719274 | 0.508446 | 0.686211 | 0.003492 | 55 |
| 15 | 0.719156 | 0.508310 | 0.681359 | 0.003399 | 54 |
| 60 | 0.718866 | 0.507826 | 0.670441 | 0.003338 | 54 |

![Figure 2. Lambda sensitivity at fixed alpha=0.5; sparse recall and exact hits over the shared 516 targets.](../reports/figures/early_dec05_lambda.png)

**Paired evidence and negative controls.** Earlier alpha=0.5 user-paired analyses
use 10,000 percentile bootstrap resamples, PCG64 seed 20261204, batch 16, and
whole-user clusters for group recall. Supplementary Wilcoxon tests use two-sided
asymptotic inference, zero_method=wilcox, no continuity correction and average
tied ranks, with differences rounded to 12 decimals only for ranking. Holm
adjustment covers six core pairs and both metrics. These analyses follow
validation-based filter selection and remain exploratory [6]-[8]. For example,
W2-W0 mean NDCG is -0.005676 with a 95% user-bootstrap interval
[-0.006870,-0.004497], while its Recall interval crosses zero. These intervals
are not transferred to the newly selected alpha configurations. No new interval
or post-tuning significance test is computed.

Three within-game W2_SHUF seeds at alpha=0.5 give NDCG@20 of 0.510462, 0.510891
and 0.509862, compared with unshuffled W2=0.508472. Each changes over 2.27 million
eligible assignments while preserving game weight multisets and missing weights.
The control questions whether duration-to-user assignment explains the observed
ranking behavior, but it does not isolate graph normalization from weight-shape
effects. It is not a proposed recommender or a formal permutation test; three
seeds cannot establish that playtime is useless or harmful.

**Reproducibility and limits.** Ten new model runs use 120-second/1792-MiB guards
and available-RAM preflight. Aggregate records retain all Recall/NDCG@10/20 values,
coverage, tail share, input/source/configuration hashes, original execution times,
revisions and resource measurements. User-aligned and target-aligned artifacts
stay private; reused observations retain their original provenance. The full
12-cell grid, all group denominators and resource measurements accompany the
[consolidated evidence](../reports/early_dec05_sensitivity.md). The study is
conditional on one validation split, fixed training data and a small parameter
grid. It does not estimate training uncertainty or remove selection bias.

## Conclusion

The intermediate study establishes a reproducible training/validation pipeline
for comparing playtime weights under common graph filtering and binary masking.
At fixed alpha=0.5, W2/W3 spread recommendations more broadly but do not exceed
binary W0 in NDCG. Matched alpha selection chooses 0.3 for all four schemes;
W3 overtakes W2 slightly, while W0 remains highest in accuracy and W2 retains
higher selected-config coverage. The bounded lambda study does not support the
proposed sparse-item recall advantage: every tested positive lambda loses sparse
target hits relative to the W2 anchor.

These negative findings are informative about this operationalization rather
than definitive statements about playtime. The permutation controls leave the
mechanism of the weighting effects unresolved. Future work should use a separately
locked evaluation protocol, examine missingness and graph behavior, and consider
the planned second backbone. iALS and final test evaluation remain unperformed.
The report supports preliminary validation conclusions, not test superiority,
causal preference claims or confirmatory statistical significance.

## References

1. Y. Hu, Y. Koren and C. Volinsky, “Collaborative Filtering for Implicit Feedback
   Datasets,” in *Proc. IEEE Int. Conf. Data Mining (ICDM)*, 2008, pp. 263-272,
   doi: [10.1109/ICDM.2008.22](https://doi.org/10.1109/ICDM.2008.22).
   [Author manuscript](https://yifanhu.net/PUB/cf.pdf).
2. L. Yang, Z. Liu, Y. Wang, C. Wang, Z. Fan and P. S. Yu, “Large-scale
   Personalized Video Game Recommendation via Social-aware Contextualized Graph
   Neural Network,” in *Proc. ACM Web Conf. (WWW)*, 2022, pp. 3376-3386,
   doi: [10.1145/3485447.3512273](https://doi.org/10.1145/3485447.3512273).
   [Author preprint](https://arxiv.org/abs/2202.03392).
3. X. Li, J. Ma, K. Liu, S. Feng, H. Zhang and Y. Wang, “Category-based and
   Popularity-guided Video Game Recommendation: A Balance-oriented Framework,”
   in *Proc. ACM Web Conf. (WWW)*, 2024,
   doi: [10.1145/3589334.3645573](https://doi.org/10.1145/3589334.3645573).
   [ACM SIGWEB proceedings record](https://www.sigweb.org/toc/www24.html).
4. J.-D. Park, Y.-M. Shin and W.-Y. Shin, “Turbo-CF: Matrix Decomposition-Free
   Graph Filtering for Fast Recommendation,” in *Proc. Int. ACM SIGIR Conf.
   Research and Development in Information Retrieval*, 2024,
   doi: [10.1145/3626772.3657916](https://doi.org/10.1145/3626772.3657916).
   [Author preprint, arXiv:2404.14243v1](https://arxiv.org/abs/2404.14243v1).
5. W. Krichene and S. Rendle, “On Sampled Metrics for Item Recommendation,” in
   *Proc. ACM SIGKDD Int. Conf. Knowledge Discovery and Data Mining*, 2020,
   doi: [10.1145/3394486.3403226](https://doi.org/10.1145/3394486.3403226).
   [Authors' publication record](https://research.google/pubs/on-sampled-metrics-for-item-recommendation/).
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
