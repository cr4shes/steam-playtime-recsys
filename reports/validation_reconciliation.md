# Validation results and scale controls

ItemKNN neighborhood sensitivity is reported at 30 and 100 neighbors.

| Configuration | Recall@20 | NDCG@20 |
|---|---:|---:|
| itemknn30_W0 | 0.6712822343 | 0.4685421459 |
| itemknn30_W3 | 0.6659496837 | 0.4654215626 |
| itemknn100_W0 | 0.6296935750 | 0.4575722117 |
| itemknn100_W3 | 0.6292954928 | 0.4543792080 |

The two neighborhood settings change only n_neighbors for each weight variant.
All metrics were measured using the canonical train/validation runner.

## Exact comparison settings

| Setting | Both configurations |
|---|---|
| Model | weighted column cosine; Gram/(L2 outer product + 10) |
| Pruning/scoring | stable outgoing top-k rows, zero diagonal, no symmetrization; history @ similarity |
| Arithmetic | float32 weights/similarities/scores; float64 Gram/cosine |
| Users/targets | all 50,000 validation users; 116,314 interactions |
| Candidates | all 2,473 training items, no sampled negatives |
| Mask | independent binary training ownership, including zero-weight owned items |
| Maps/ties | first occurrence in train; stable training-catalog tie order |
| W0 | binary ones |
| W3 | c=60 minutes (unused by percentile), lambda=15, epsilon=0.05; train-only midranks/global CDF |
| Cold handling | exclude/report cold users (0); retain cold-item targets as misses (10) |
| Sole changed model parameter | n_neighbors=30 versus 100 |

Full configurations, source/input/mapping hashes, package versions, counts, distributions
and timings are saved in the three JSON files under `../results/`.

## Original and calibrated weights

| Variant | Min | Mean | Median | Max | Zero weights |
|---|---:|---:|---:|---:|---:|
| W0 | 1.000000 | 1.000000 | 1.000000 | 1.000000 | 0 |
| W1 | 0.000000 | 1.858157 | 1.686399 | 9.589062 | 59483 |
| W1_CAL | 0.000000 | 0.525000 | 0.476472 | 2.709275 | 59483 |
| W2 | 0.050025 | 0.525000 | 0.525000 | 0.999990 | 0 |
| W3 | 0.050037 | 0.524064 | 0.525000 | 0.999990 | 0 |

W1 is the original proposal log transform. W1_CAL multiplies it by one
training-fitted factor to match W2 mean; neither adds epsilon to W1.
Zero graph weights retain binary ownership masking. See the protocol for fallback cases.

## All fixed validation runs

| Run | Recall@20 | NDCG@20 | Coverage@20 | Total seconds |
|---|---:|---:|---:|---:|
| mostpopular_W0 | 0.45804508 | 0.22326503 | 0.035180 | 13.90 |
| itemknn30_W0 | 0.67128223 | 0.46854215 | 0.558431 | 14.92 |
| itemknn30_W1 | 0.65251669 | 0.43716923 | 0.676506 | 14.73 |
| itemknn30_W1_CAL | 0.65196649 | 0.43674809 | 0.618277 | 14.83 |
| itemknn30_W2 | 0.66604736 | 0.46554169 | 0.593207 | 16.11 |
| itemknn30_W3 | 0.66594968 | 0.46542156 | 0.597250 | 16.35 |
| itemknn100_W0 | 0.62969357 | 0.45757221 | 0.513142 | 14.99 |
| itemknn100_W3 | 0.62929549 | 0.45437921 | 0.522038 | 14.83 |
| W0_scaled_fixed_shrink | 0.67087162 | 0.46795230 | 0.536595 | 12.64 |
| W0_scaled_adjusted_shrink | 0.67128223 | 0.46854215 | 0.558431 | 12.70 |
| W1_CAL_adjusted_shrink | 0.65251669 | 0.43716923 | 0.676506 | 12.82 |
| cosine_W0 | 0.67146995 | 0.46859023 | 0.585119 | 12.65 |
| cosine_W1 | 0.65252351 | 0.43721946 | 0.684189 | 14.02 |
| cosine_W1_CAL | 0.65252351 | 0.43721946 | 0.684189 | 13.78 |
| cosine_W2 | 0.66660264 | 0.46598705 | 0.664375 | 15.02 |
| cosine_W3 | 0.66651828 | 0.46590005 | 0.661545 | 14.66 |
| turbocf_linear_W0 | 0.68369993 | 0.48535960 | 0.520016 | 21.15 |
| turbocf_linear_W3 | 0.68386221 | 0.48139434 | 0.567732 | 22.79 |

## Scale-control conclusions

- W0 scaled to 0.525 with fixed shrinkage: NDCG@20 delta -0.0005898505.
- W0 scaled with shrinkage adjusted by scale squared: NDCG@20 delta +0.0000000000.
- Original W1 versus W1_CAL at fixed shrinkage: NDCG@20 delta -0.0004211367.
- W1_CAL with calibration-adjusted shrinkage: NDCG@20 delta +0.0000000000.
- W1 versus W1_CAL under pure cosine: NDCG@20 delta +0.0000000000.

Scale has a measurable effect at fixed shrinkage; the adjusted controls recover
the original aggregate metrics exactly. Pure-cosine W1/W1_CAL metrics also match.
Thus those differences are scale/hyperparameter effects, not a changed weighting shape.
W2/W3 still differ from W0 with pure cosine: global scale alone does not explain
all scheme differences. These fixed diagnostics do not establish statistical significance.

## Turbo-CF status and limitations

All three CPU filters passed independent small scalar-reference calculations before
the real validation smoke run. This run uses the linear filter, alpha=0.5, power=1,
float64 graph/filter scores, batch size 256, and the same binary mask/catalog/cohort.
W3 has slightly higher Recall@20 but lower NDCG@20 than W0 here. No general improvement
claim follows. Published benchmark reproduction, equal-budget tuning, iALS, peak memory,
group/missingness analyses, significance and final test evaluation remain unfinished.
Recorded wall times are not isolated hardware benchmarks.
