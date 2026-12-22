# My Steam Recommendation Project — Code Review Guide

**Hacı Dinç Çelik** · M.Sc. Computer Engineering, Atatürk University  
**Project:** Game-Relative Playtime Weighting for Steam Game Recommendation

In this project, I examine whether playtime should have the same meaning for every game. My main idea is to compare binary ownership (W0), logarithmic playtime (W1), game-relative percentiles (W2), and a shrinkage version (W3) under the same recommendation and evaluation protocol.

If you would like to review the implementation, these are the main points I would start with:

| What I want to explain | Code | Supporting evidence |
| --- | --- | --- |
| How I calculate W0–W3 | [`weighting.py`](../src/gamerel/weighting.py) | [`test_shrinkage.py`](../tests/test_shrinkage.py) |
| How Turbo-CF produces recommendation scores | [`turbocf.py`](../src/gamerel/turbocf.py) | [`dec04_validation.json`](../results/dec04_validation.json) |
| How I mask owned games and evaluate rankings | [`evaluation.py`](../src/gamerel/evaluation.py) | [`test_pipeline.py`](../tests/test_pipeline.py) |
| How playtime affects confidence in implicit ALS | [`ials.py`](../src/gamerel/ials.py) | [`test_ials.py`](../tests/test_ials.py) |
| How I avoid choosing favorable demo users | [`demo.py`](../src/gamerel/demo.py) | [`test_demo_selection.py`](../tests/test_demo_selection.py) |

## What I found

On the CPGRec Steam **validation** split, using a fixed second-order Turbo-CF filter, **W0 has higher ownership NDCG@20** than W2 (0.5141 versus 0.5085). **W2 recommends a wider range of games** (coverage 0.6927 versus 0.6150). I report both findings because wider coverage does not necessarily mean better ranking accuracy.

The tested shrinkage settings did not improve sparse-game recall over W2. My engagement-based analyses are exploratory and were designed after examining the primary results; I do not use them to replace the ownership objective.

I also evaluated the feasibility of running implicit ALS on the real Steam training and validation data. Those two runs are **not final model comparisons**. The equal-budget 16-configuration iALS study has not been executed, and the three-user demo must not be treated as completed until its separate selection and scoring checks pass.

## How to inspect it

After setting up the environment described in [`README.md`](../README.md), these tests can be run with **synthetic fixtures**, without the raw Steam dataset:

```powershell
python -B -m pytest tests/test_shrinkage.py tests/test_turbocf.py tests/test_pipeline.py tests/test_ials.py tests/test_demo_selection.py
```

The raw Steam data and private user-level records are not included in the repository. I keep the held-out test split outside development and model selection. For the full protocol and report, see [`EXPERIMENT_PROTOCOL.md`](EXPERIMENT_PROTOCOL.md) and [`report/main.tex`](../report/main.tex).

I used AI tools to assist with development, analysis, and writing. I take responsibility for explaining the methods, interpreting the saved evidence, and acknowledging what the experiments do—and do not—show.
