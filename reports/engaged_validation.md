# Secondary engaged-target validation — December 5, 2026

This is a newly specified **post-hoc exploratory** analysis. It preserves
Proposal v5 and the original ownership retrieval outcome. The original
ownership tables/results were not edited. No test split or new parameter
selection was used. Counts below were reproduced locally, not copied from
the external preview. The unrecovered historical claim remains unverified.

Protocol and exclusion definitions: [evaluation targets](../docs/evaluation_targets.md).
All configurations, source/data hashes, private artifact references, timings
and full paired results: [evidence registry](../results/engaged_evidence.json).

## Target counts and partition

| Definition | Eligible targets | Eligible users A | Empty-target users in B | Cold targets retained |
|---|---:|---:|---:|---:|
| median | 34106 | 21223 | 28777 | 0 |
| q75 | 16717 | 12382 | 37618 | 0 |
| h60 | 50113 | 28414 | 21586 | 6 |

| Disjoint category | Median | Q75 | H60 |
|---|---:|---:|---:|
| eligible | 34106 | 16717 | 50113 |
| missing_validation_duration | 42129 | 42129 | 42129 |
| zero_validation_duration | 4898 | 4898 | 4898 |
| cold_item_without_threshold | 9 | 9 | 0 |
| no_observed_training_duration | 0 | 0 | 0 |
| below_threshold | 35172 | 52561 | 19174 |
| cold_user_excluded | 0 | 0 | 0 |

Each column sums to the original 116314 targets. Thresholds use observed
training durations including zero, linear quantiles and >= ties; relative
rules additionally require strictly positive observed validation duration.
H60 keeps qualifying cold targets as misses. All rankings retain the full
2473-item training catalog and original binary seen-item mask.

Q75 targets are a subset of Median: True. 
Median has 2059 targets below60 minutes;
relative engagement and absolute hour-long engagement are different estimands.

## median: cohort A (21223 users)

A includes users with eligible truth; B retains all50000 users and assigns
zero metrics to empty truth. All models share the exact same cohort.

| Arm | Recall@10 | Recall@20 | NDCG@10 | NDCG@20 |
|---|---:|---:|---:|---:|
| W0 | 0.470811 | 0.569988 | 0.328138 | 0.356341 |
| W1 | 0.465637 | 0.555402 | 0.331382 | 0.356726 |
| W2 | 0.483893 | 0.585865 | 0.339667 | 0.368568 |
| W3 | 0.483755 | 0.585769 | 0.339553 | 0.368459 |
| W2_SHUF0 | 0.464744 | 0.568674 | 0.320888 | 0.350325 |
| W2_SHUF1 | 0.466218 | 0.567547 | 0.321535 | 0.350266 |
| W2_SHUF2 | 0.465645 | 0.566204 | 0.321279 | 0.349894 |
| GLOBAL | 0.468792 | 0.563675 | 0.334032 | 0.360877 |
| GLOBAL_SHUF0 | 0.457239 | 0.554171 | 0.324938 | 0.352288 |
## median: cohort B (50000 users)

A includes users with eligible truth; B retains all50000 users and assigns
zero metrics to empty truth. All models share the exact same cohort.

| Arm | Recall@10 | Recall@20 | NDCG@10 | NDCG@20 |
|---|---:|---:|---:|---:|
| W0 | 0.199840 | 0.241937 | 0.139281 | 0.151253 |
| W1 | 0.197644 | 0.235746 | 0.140658 | 0.151416 |
| W2 | 0.205393 | 0.248676 | 0.144175 | 0.156442 |
| W3 | 0.205335 | 0.248636 | 0.144127 | 0.156396 |
| W2_SHUF0 | 0.197265 | 0.241379 | 0.136204 | 0.148699 |
| W2_SHUF1 | 0.197891 | 0.240901 | 0.136479 | 0.148674 |
| W2_SHUF2 | 0.197648 | 0.240331 | 0.136370 | 0.148516 |
| GLOBAL | 0.198983 | 0.239258 | 0.141783 | 0.153178 |
| GLOBAL_SHUF0 | 0.194080 | 0.235224 | 0.137923 | 0.149532 |
## q75: cohort A (12382 users)

A includes users with eligible truth; B retains all50000 users and assigns
zero metrics to empty truth. All models share the exact same cohort.

| Arm | Recall@10 | Recall@20 | NDCG@10 | NDCG@20 |
|---|---:|---:|---:|---:|
| W0 | 0.446651 | 0.545763 | 0.304845 | 0.331913 |
| W1 | 0.450030 | 0.538923 | 0.317381 | 0.341450 |
| W2 | 0.466711 | 0.567847 | 0.322155 | 0.349671 |
| W3 | 0.466657 | 0.567652 | 0.322139 | 0.349608 |
| W2_SHUF0 | 0.443516 | 0.545306 | 0.299214 | 0.326875 |
| W2_SHUF1 | 0.440697 | 0.543626 | 0.298940 | 0.326942 |
| W2_SHUF2 | 0.441040 | 0.542850 | 0.298141 | 0.325920 |
| GLOBAL | 0.450982 | 0.543378 | 0.316781 | 0.341873 |
| GLOBAL_SHUF0 | 0.434113 | 0.529978 | 0.303981 | 0.329968 |
## q75: cohort B (50000 users)

A includes users with eligible truth; B retains all50000 users and assigns
zero metrics to empty truth. All models share the exact same cohort.

| Arm | Recall@10 | Recall@20 | NDCG@10 | NDCG@20 |
|---|---:|---:|---:|---:|
| W0 | 0.110609 | 0.135153 | 0.075492 | 0.082195 |
| W1 | 0.111445 | 0.133459 | 0.078596 | 0.084557 |
| W2 | 0.115576 | 0.140622 | 0.079778 | 0.086593 |
| W3 | 0.115563 | 0.140573 | 0.079774 | 0.086577 |
| W2_SHUF0 | 0.109832 | 0.135040 | 0.074097 | 0.080947 |
| W2_SHUF1 | 0.109134 | 0.134623 | 0.074029 | 0.080964 |
| W2_SHUF2 | 0.109219 | 0.134431 | 0.073832 | 0.080711 |
| GLOBAL | 0.111681 | 0.134562 | 0.078448 | 0.084661 |
| GLOBAL_SHUF0 | 0.107504 | 0.131244 | 0.075278 | 0.081713 |
## h60: cohort A (28414 users)

A includes users with eligible truth; B retains all50000 users and assigns
zero metrics to empty truth. All models share the exact same cohort.

| Arm | Recall@10 | Recall@20 | NDCG@10 | NDCG@20 |
|---|---:|---:|---:|---:|
| W0 | 0.486585 | 0.593358 | 0.337475 | 0.368512 |
| W1 | 0.493604 | 0.594964 | 0.353962 | 0.383225 |
| W2 | 0.493603 | 0.602023 | 0.342997 | 0.374489 |
| W3 | 0.493598 | 0.602109 | 0.343029 | 0.374549 |
| W2_SHUF0 | 0.478592 | 0.591083 | 0.328574 | 0.361124 |
| W2_SHUF1 | 0.480190 | 0.590468 | 0.328585 | 0.360537 |
| W2_SHUF2 | 0.480077 | 0.589574 | 0.327961 | 0.359719 |
| GLOBAL | 0.493981 | 0.598107 | 0.355268 | 0.385415 |
| GLOBAL_SHUF0 | 0.485977 | 0.592219 | 0.348480 | 0.379147 |
## h60: cohort B (50000 users)

A includes users with eligible truth; B retains all50000 users and assigns
zero metrics to empty truth. All models share the exact same cohort.

| Arm | Recall@10 | Recall@20 | NDCG@10 | NDCG@20 |
|---|---:|---:|---:|---:|
| W0 | 0.276517 | 0.337194 | 0.191780 | 0.209418 |
| W1 | 0.280505 | 0.338106 | 0.201150 | 0.217779 |
| W2 | 0.280505 | 0.342118 | 0.194918 | 0.212815 |
| W3 | 0.280502 | 0.342167 | 0.194936 | 0.212849 |
| W2_SHUF0 | 0.271974 | 0.335901 | 0.186722 | 0.205220 |
| W2_SHUF1 | 0.272882 | 0.335551 | 0.186728 | 0.204886 |
| W2_SHUF2 | 0.272818 | 0.335043 | 0.186374 | 0.204421 |
| GLOBAL | 0.280720 | 0.339892 | 0.201892 | 0.219024 |
| GLOBAL_SHUF0 | 0.276171 | 0.336546 | 0.198034 | 0.215462 |

## Paired bootstrap comparisons

10000 user-clustered resamples; PCG64 seed20261204, batch16, percentile95%
intervals using linear quantiles. All arms/metrics share user draws within
each definition/cohort. Relative intervals resample both difference and
baseline mean. Empty users remain in B resampling. All144 metric contrasts
have absolute/relative intervals in the six paired JSON records. Below are
NDCG@20 and Recall@20; signs use unrounded identical-user differences.
These are pointwise exploratory intervals without simultaneous coverage or
a new significance claim. Shuffle seeds/models/preprocessing are fixed.

### median, ndcg@20

| A-B arms | Cohort | Mean difference | 95% CI | Relative difference | Relative 95% CI | Improved/worsened/tied |
|---|---|---:|---|---:|---|---|
| W2 - W0 | A | 0.012227 | [0.010511, 0.013938] | 3.431% | [2.941%, 3.921%] | 5113/3015/13095 |
| W2 - W2_SHUF0 | A | 0.018243 | [0.016255, 0.020256] | 5.207% | [4.625%, 5.805%] | 5643/3248/12332 |
| W2 - W2_SHUF1 | A | 0.018302 | [0.016315, 0.020293] | 5.225% | [4.644%, 5.812%] | 5633/3354/12236 |
| W2 - W2_SHUF2 | A | 0.018674 | [0.016664, 0.020697] | 5.337% | [4.745%, 5.939%] | 5662/3314/12247 |
| W2 - GLOBAL | A | 0.007691 | [0.005814, 0.009563] | 2.131% | [1.611%, 2.662%] | 4729/4125/12369 |
| GLOBAL - GLOBAL_SHUF0 | A | 0.008589 | [0.006929, 0.010252] | 2.438% | [1.960%, 2.919%] | 4680/2929/13614 |
| W2 - W0 | B | 0.005190 | [0.004464, 0.005918] | 3.431% | [2.946%, 3.921%] | 5113/3015/41872 |
| W2 - W2_SHUF0 | B | 0.007743 | [0.006892, 0.008590] | 5.207% | [4.628%, 5.794%] | 5643/3248/41109 |
| W2 - W2_SHUF1 | B | 0.007769 | [0.006910, 0.008613] | 5.225% | [4.639%, 5.805%] | 5633/3354/41013 |
| W2 - W2_SHUF2 | B | 0.007926 | [0.007071, 0.008790] | 5.337% | [4.754%, 5.927%] | 5662/3314/41024 |
| W2 - GLOBAL | B | 0.003264 | [0.002466, 0.004051] | 2.131% | [1.605%, 2.654%] | 4729/4125/41146 |
| GLOBAL - GLOBAL_SHUF0 | B | 0.003646 | [0.002933, 0.004358] | 2.438% | [1.959%, 2.919%] | 4680/2929/42391 |
### median, recall@20

| A-B arms | Cohort | Mean difference | 95% CI | Relative difference | Relative 95% CI | Improved/worsened/tied |
|---|---|---:|---|---:|---|---|
| W2 - W0 | A | 0.015877 | [0.013400, 0.018326] | 2.785% | [2.346%, 3.223%] | 942/385/19896 |
| W2 - W2_SHUF0 | A | 0.017190 | [0.014549, 0.019882] | 3.023% | [2.549%, 3.505%] | 1064/489/19670 |
| W2 - W2_SHUF1 | A | 0.018318 | [0.015514, 0.021047] | 3.227% | [2.728%, 3.719%] | 1096/486/19641 |
| W2 - W2_SHUF2 | A | 0.019661 | [0.016996, 0.022335] | 3.472% | [2.990%, 3.952%] | 1110/471/19642 |
| W2 - GLOBAL | A | 0.022190 | [0.019486, 0.024889] | 3.937% | [3.450%, 4.422%] | 1263/495/19465 |
| GLOBAL - GLOBAL_SHUF0 | A | 0.009504 | [0.007163, 0.011825] | 1.715% | [1.293%, 2.139%] | 773/412/20038 |
| W2 - W0 | B | 0.006739 | [0.005690, 0.007761] | 2.785% | [2.343%, 3.216%] | 942/385/48673 |
| W2 - W2_SHUF0 | B | 0.007297 | [0.006136, 0.008457] | 3.023% | [2.539%, 3.512%] | 1064/489/48447 |
| W2 - W2_SHUF1 | B | 0.007775 | [0.006629, 0.008897] | 3.227% | [2.743%, 3.703%] | 1096/486/48418 |
| W2 - W2_SHUF2 | B | 0.008345 | [0.007180, 0.009479] | 3.472% | [2.977%, 3.955%] | 1110/471/48419 |
| W2 - GLOBAL | B | 0.009419 | [0.008255, 0.010552] | 3.937% | [3.433%, 4.421%] | 1263/495/48242 |
| GLOBAL - GLOBAL_SHUF0 | B | 0.004034 | [0.003034, 0.005048] | 1.715% | [1.287%, 2.148%] | 773/412/48815 |
### q75, ndcg@20

| A-B arms | Cohort | Mean difference | 95% CI | Relative difference | Relative 95% CI | Improved/worsened/tied |
|---|---|---:|---|---:|---|---|
| W2 - W0 | A | 0.017758 | [0.015522, 0.020008] | 5.350% | [4.655%, 6.050%] | 2969/1409/8004 |
| W2 - W2_SHUF0 | A | 0.022796 | [0.020216, 0.025438] | 6.974% | [6.149%, 7.814%] | 3189/1581/7612 |
| W2 - W2_SHUF1 | A | 0.022729 | [0.020120, 0.025352] | 6.952% | [6.122%, 7.792%] | 3243/1606/7533 |
| W2 - W2_SHUF2 | A | 0.023751 | [0.021174, 0.026357] | 7.287% | [6.470%, 8.130%] | 3222/1586/7574 |
| W2 - GLOBAL | A | 0.007798 | [0.005464, 0.010177] | 2.281% | [1.591%, 2.995%] | 2559/2111/7712 |
| GLOBAL - GLOBAL_SHUF0 | A | 0.011905 | [0.009737, 0.014155] | 3.608% | [2.935%, 4.299%] | 2623/1414/8345 |
| W2 - W0 | B | 0.004398 | [0.003836, 0.004965] | 5.350% | [4.647%, 6.055%] | 2969/1409/45622 |
| W2 - W2_SHUF0 | B | 0.005645 | [0.004986, 0.006297] | 6.974% | [6.133%, 7.815%] | 3189/1581/45230 |
| W2 - W2_SHUF1 | B | 0.005629 | [0.004966, 0.006283] | 6.952% | [6.115%, 7.789%] | 3243/1606/45151 |
| W2 - W2_SHUF2 | B | 0.005882 | [0.005227, 0.006536] | 7.287% | [6.440%, 8.113%] | 3222/1586/45192 |
| W2 - GLOBAL | B | 0.001931 | [0.001326, 0.002529] | 2.281% | [1.560%, 3.003%] | 2559/2111/45330 |
| GLOBAL - GLOBAL_SHUF0 | B | 0.002948 | [0.002401, 0.003484] | 3.608% | [2.928%, 4.274%] | 2623/1414/45963 |
### q75, recall@20

| A-B arms | Cohort | Mean difference | 95% CI | Relative difference | Relative 95% CI | Improved/worsened/tied |
|---|---|---:|---|---:|---|---|
| W2 - W0 | A | 0.022085 | [0.018696, 0.025578] | 4.047% | [3.413%, 4.705%] | 536/167/11679 |
| W2 - W2_SHUF0 | A | 0.022541 | [0.018834, 0.026184] | 4.134% | [3.441%, 4.822%] | 593/220/11569 |
| W2 - W2_SHUF1 | A | 0.024222 | [0.020503, 0.027988] | 4.456% | [3.749%, 5.173%] | 610/211/11561 |
| W2 - W2_SHUF2 | A | 0.024997 | [0.021422, 0.028612] | 4.605% | [3.930%, 5.294%] | 620/216/11546 |
| W2 - GLOBAL | A | 0.024469 | [0.020888, 0.028126] | 4.503% | [3.828%, 5.200%] | 638/219/11525 |
| GLOBAL - GLOBAL_SHUF0 | A | 0.013400 | [0.010213, 0.016648] | 2.528% | [1.923%, 3.154%] | 421/179/11782 |
| W2 - W0 | B | 0.005469 | [0.004611, 0.006316] | 4.047% | [3.404%, 4.696%] | 536/167/49297 |
| W2 - W2_SHUF0 | B | 0.005582 | [0.004653, 0.006503] | 4.134% | [3.431%, 4.842%] | 593/220/49187 |
| W2 - W2_SHUF1 | B | 0.005998 | [0.005091, 0.006933] | 4.456% | [3.772%, 5.169%] | 610/211/49179 |
| W2 - W2_SHUF2 | B | 0.006190 | [0.005287, 0.007099] | 4.605% | [3.921%, 5.307%] | 620/216/49164 |
| W2 - GLOBAL | B | 0.006059 | [0.005149, 0.006963] | 4.503% | [3.810%, 5.186%] | 638/219/49143 |
| GLOBAL - GLOBAL_SHUF0 | B | 0.003318 | [0.002523, 0.004115] | 2.528% | [1.916%, 3.143%] | 421/179/49400 |
### h60, ndcg@20

| A-B arms | Cohort | Mean difference | 95% CI | Relative difference | Relative 95% CI | Improved/worsened/tied |
|---|---|---:|---|---:|---|---|
| W2 - W0 | A | 0.005977 | [0.004510, 0.007482] | 1.622% | [1.219%, 2.036%] | 6813/4991/16610 |
| W2 - W2_SHUF0 | A | 0.013365 | [0.011677, 0.015098] | 3.701% | [3.227%, 4.194%] | 7627/5137/15650 |
| W2 - W2_SHUF1 | A | 0.013952 | [0.012261, 0.015702] | 3.870% | [3.392%, 4.368%] | 7740/5242/15432 |
| W2 - W2_SHUF2 | A | 0.014770 | [0.013069, 0.016525] | 4.106% | [3.621%, 4.606%] | 7717/5241/15456 |
| W2 - GLOBAL | A | -0.010926 | [-0.012467, -0.009392] | -2.835% | [-3.229%, -2.444%] | 5345/7460/15609 |
| GLOBAL - GLOBAL_SHUF0 | A | 0.006268 | [0.004826, 0.007722] | 1.653% | [1.270%, 2.039%] | 6525/4732/17157 |
| W2 - W0 | B | 0.003397 | [0.002553, 0.004224] | 1.622% | [1.218%, 2.021%] | 6813/4991/38196 |
| W2 - W2_SHUF0 | B | 0.007595 | [0.006607, 0.008559] | 3.701% | [3.210%, 4.178%] | 7627/5137/37236 |
| W2 - W2_SHUF1 | B | 0.007929 | [0.006933, 0.008904] | 3.870% | [3.380%, 4.358%] | 7740/5242/37018 |
| W2 - W2_SHUF2 | B | 0.008393 | [0.007412, 0.009353] | 4.106% | [3.624%, 4.584%] | 7717/5241/37042 |
| W2 - GLOBAL | B | -0.006209 | [-0.007112, -0.005328] | -2.835% | [-3.240%, -2.439%] | 5345/7460/37195 |
| GLOBAL - GLOBAL_SHUF0 | B | 0.003562 | [0.002740, 0.004387] | 1.653% | [1.271%, 2.042%] | 6525/4732/38743 |
### h60, recall@20

| A-B arms | Cohort | Mean difference | 95% CI | Relative difference | Relative 95% CI | Improved/worsened/tied |
|---|---|---:|---|---:|---|---|
| W2 - W0 | A | 0.008664 | [0.006557, 0.010767] | 1.460% | [1.104%, 1.820%] | 1219/733/26462 |
| W2 - W2_SHUF0 | A | 0.010939 | [0.008685, 0.013228] | 1.851% | [1.469%, 2.243%] | 1407/853/26154 |
| W2 - W2_SHUF1 | A | 0.011555 | [0.009254, 0.013883] | 1.957% | [1.561%, 2.357%] | 1460/869/26085 |
| W2 - W2_SHUF2 | A | 0.012449 | [0.010160, 0.014715] | 2.112% | [1.718%, 2.500%] | 1457/847/26110 |
| W2 - GLOBAL | A | 0.003916 | [0.001666, 0.006106] | 0.655% | [0.277%, 1.023%] | 1323/1081/26010 |
| GLOBAL - GLOBAL_SHUF0 | A | 0.005889 | [0.003965, 0.007887] | 0.994% | [0.668%, 1.335%] | 1014/671/26729 |
| W2 - W0 | B | 0.004924 | [0.003732, 0.006107] | 1.460% | [1.103%, 1.816%] | 1219/733/48048 |
| W2 - W2_SHUF0 | B | 0.006217 | [0.004913, 0.007550] | 1.851% | [1.459%, 2.252%] | 1407/853/47740 |
| W2 - W2_SHUF1 | B | 0.006566 | [0.005238, 0.007870] | 1.957% | [1.556%, 2.353%] | 1460/869/47671 |
| W2 - W2_SHUF2 | B | 0.007075 | [0.005752, 0.008372] | 2.112% | [1.713%, 2.504%] | 1457/847/47696 |
| W2 - GLOBAL | B | 0.002225 | [0.000962, 0.003444] | 0.655% | [0.283%, 1.013%] | 1323/1081/47596 |
| GLOBAL - GLOBAL_SHUF0 | B | 0.003346 | [0.002212, 0.004479] | 0.994% | [0.656%, 1.334%] | 1014/671/48315 |

## Ownership compatibility and assignment controls

The eight existing arms exactly reproduce saved per-user ownership R20/N20.
Ordered top20 rankings and R10/N10 were not available for the full cohort,
so each necessary prediction arm was run once and its ranks cached privately.
GLOBAL_SHUF0 is new. The following compatibility table is separate from,
and does not overwrite, the original ownership table.

| Arm | Original ownership Recall@20 | Original ownership NDCG@20 |
|---|---:|---:|
| W0 | 0.720465 | 0.514147 |
| W1 | 0.684289 | 0.471099 |
| W2 | 0.719309 | 0.508472 |
| W3 | 0.719156 | 0.508310 |
| W2_SHUF0 | 0.718089 | 0.510462 |
| W2_SHUF1 | 0.718673 | 0.510891 |
| W2_SHUF2 | 0.717623 | 0.509862 |
| GLOBAL | 0.701602 | 0.492056 |
| GLOBAL_SHUF0 | 0.702819 | 0.495526 |

| Per-item mean-weight diagnostic | Minimum | Maximum | Catalog mean | Catalog SD |
|---|---:|---:|---:|---:|
| W2 | 0.524999976 | 0.525000010 | 0.524999991 | 0.000000007 |
| W2_SHUF0 | 0.524999976 | 0.525000010 | 0.524999991 | 0.000000007 |
| W2_SHUF1 | 0.524999976 | 0.525000010 | 0.524999991 | 0.000000007 |
| W2_SHUF2 | 0.524999976 | 0.525000010 | 0.524999991 | 0.000000007 |
| GLOBAL | 0.062314339 | 0.971681774 | 0.462076614 | 0.104319146 |
| GLOBAL_SHUF0 | 0.062314339 | 0.971681774 | 0.462076614 | 0.104319146 |

W2 per-item means deviate from0.525 by at most2.40e-8: observed midranks
average0.5 within each game and missing weights are neutral. GLOBAL item means
vary substantially. Catalog summaries above weight items equally, not by
interaction count. Correlations involving W2 mean differences at rounding
scale should not be interpreted substantively. All shuffles preserve per-item
means exactly, plus weight multisets, missing weights and binary topology.

| Control | Changed eligible edges | Changed games | Per-item means/multisets/topology preserved |
|---|---:|---:|---|
| W2_SHUF0 | 2274355 | 2371 | True |
| W2_SHUF1 | 2274331 | 2375 | True |
| W2_SHUF2 | 2274600 | 2365 | True |
| GLOBAL_SHUF0 | 2274355 | 2371 | True |

## Cohort conditioning and missingness

| Definition/cohort | Users | Mean training missing fraction | Mean validation missing fraction | Users with all validation durations missing |
|---|---:|---:|---:|---:|
| median/eligible_users | 21223 | 0.261314 | 0.123284 | 0 |
| median/empty_target_users | 28777 | 0.416473 | 0.518167 | 13721 |
| q75/eligible_users | 12382 | 0.255169 | 0.129870 | 0 |
| q75/empty_target_users | 37618 | 0.382030 | 0.423194 | 13721 |
| h60/eligible_users | 28414 | 0.272059 | 0.115292 | 0 |
| h60/empty_target_users | 21586 | 0.454018 | 0.660237 | 13721 |

These subsets are outcome-defined: eligibility depends on validation
duration labels. Ownership NDCG is recomputed on those same subsets while
retaining all their ownership targets. This describes conditioning on
validation outcomes, not an independent cohort effect or a pre-existing
user type. These auxiliary comparisons have no new uncertainty analysis:

| Engaged-user subset | Ownership W2-W0 | Ownership W2-SHUF0 | Ownership GLOBAL-GLOBAL_SHUF0 |
|---|---:|---:|---:|
| median | 0.005478 | 0.011187 | 0.003951 |
| q75 | 0.009021 | 0.014291 | 0.005560 |
| h60 | 0.001761 | 0.008573 | 0.002775 |

## Mechanism assessment and limits

W2 exceeds W0 on all three engaged definitions in this fixed experiment.
W2/W3 have the highest NDCG@20 on the relative median/Q75 target, but GLOBAL
has the highest NDCG@20 on H60 and original W1 also exceeds W2 there. W2 exceeds GLOBAL on median/Q75
but is below GLOBAL on H60. The alternative definition changes the ordering.
No secondary metric or target was substituted to declare a universal winner.

Under full ownership, both W2 and GLOBAL have lower NDCG than their shuffled
controls. Under engaged targets they exceed their assignment controls. However,
the same reversal is already partly present when ownership is evaluated on
engaged-user subsets. These subsets are themselves defined by validation
outcomes; this does not separate independent effects of cohort and relevance.
Neither causal attribution nor a pre-existing user-type claim follows. Models and
candidate sets did not change. Per-item equalization cannot by itself explain
within-item shuffle differences because item means/multisets are fixed, but
user histories/degrees and normalized graph structure change with assignment.

These results support task-dependent assignment alignment in this operational
validation setting, not a proven causal preference mechanism. Three W2 seeds
and one GLOBAL seed do not estimate general shuffle variability. User bootstrap
intervals do not include model-training, shared-item or seed uncertainty.
Missingness differs sharply between cohorts; observed positive durations are
not established to be missing at random. Relative targets conceptually align
with local percentiles and were chosen post-hoc. Original RQ1 conclusions and
the unrecovered historical provenance remain unchanged. Future independent-test
use requires a frozen definition/cohort/model/inference protocol and student
approval before any held-out access.

## Verification and reproduction

Development suite:256 passed in19.34s. Fresh non-editable installation in
the isolated environment, source-path injection disabled:256 passed in20.33s;
dependency consistency passed. Eight focused tests cover thresholds, exclusions,
leakage, empty truth, cold targets/users, canonical metric agreement, shuffling
and count-weighted bootstrap agreement with direct indexed resampling.
An independent vectorized target-rank join reconstructed all36 model/target
metric arrays. The existing indexed bootstrap reproduced the median A W2-W0
NDCG20 interval to1e-14. All16 guarded jobs passed with no experiment failures
or retries; maximum wall33.949s and peak1467.52MiB. Privacy:186 files/no findings.
All old scientific artifacts and49 existing private files are unchanged;
10 new indexed private caches remain ignored. No test data, commit or push.

Exact model/analysis execution commands (repository root):

```powershell
.\.venv-clean\Scripts\python.exe -B scripts/engaged_validation.py --config configs/engaged_validation.json --phase prepare --private-dir results/private/engaged_validation --log-dir ../_internal_project_records/2026-12-05_engaged_targets/logs
.\.venv-clean\Scripts\python.exe -B scripts/engaged_validation.py --config configs/engaged_validation.json --phase models --private-dir results/private/engaged_validation --log-dir ../_internal_project_records/2026-12-05_engaged_targets/logs
.\.venv-clean\Scripts\python.exe -B scripts/engaged_validation.py --config configs/engaged_validation.json --phase analysis --private-dir results/private/engaged_validation --log-dir ../_internal_project_records/2026-12-05_engaged_targets/logs
.\.venv-clean\Scripts\python.exe -B scripts/summarize_engaged.py --check
```

Output names are exclusive and already populated. Preserve them; independent
replication needs a clean output location. `summarize_engaged.py --render-only`
regenerates this summary from aggregate evidence without model or data access.
