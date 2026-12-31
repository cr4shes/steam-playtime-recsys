# Synthetic recommendation walkthrough — about 3 minutes 30 seconds

This AI-assisted teaching example uses four synthetic users, six games,
11 training interactions, and five validation interactions held in memory.
It calls the existing `gamerel` weighting, Turbo-CF, and evaluation functions.
It is not a research experiment runner, actual Steam research evidence, or
Demo A/B/C selection. Existing synthetic identifiers such as `oyuncu_1` and
`oyun_A` remain unchanged data labels.

## Run in the existing environment

From the repository root, use an environment where the project is already installed:

```powershell
.\.venv-clean\Scripts\python.exe -X utf8 -B examples/synthetic_walkthrough.py
```

Follow the sequence below for a 3–4-minute demonstration. Show only the weight
table, the W0 example, and the W1 mask for zero-weight game A in the terminal.
Do not narrate the entire output. Keep masking and metric calculation at one
final stop in `evaluation.py`. Personal Turkish speaking notes stay outside Git.

## 1. Interactions — 0:00–0:30

Open [synthetic_data](synthetic_walkthrough.py#L15), lines 17–27.
The fixture distinguishes observed zero minutes from missing duration (`np.nan`).
Validation targets are synthetic ownership interactions; their durations do not
change relevance in this example.

## 2. W0–W3 weights — 0:30–1:10

Open [run_walkthrough](synthetic_walkthrough.py#L30), lines 36–40:

```python
ownership = matrix_from_train(train, users, items)
interaction_weights = weights(train, variant)
history = matrix_from_train(train, users, items, interaction_weights)
```

Show the weight table. W0 is binary ownership; W1 uses logarithmic duration;
W2 uses within-game percentiles; W3 shrinks toward the global percentile.
The existing [weights](../src/gamerel/weighting.py#L13) function uses defaults
c=60, lambda=15, and epsilon=.05. Statistics are derived from training only.
W1 gives zero weight to observed zero minutes, while binary ownership remains.

## 3. Turbo-CF scores — 1:10–1:50

Show lines 41–42 in the example:

```python
model = TurboCF(alpha=.5, power=1, filter_order=2).fit(history)
raw_scores = model.predict(history[:1])[0]
```

If needed, open [build_graph](../src/gamerel/turbocf.py#L29), lines 35–42,
and [predict](../src/gamerel/turbocf.py#L79), line 82.
Turbo-CF constructs a normalized item graph from training history and applies
the second-order filter. `power=1` and `filter_order=2` are distinct settings.
Show the W0 score block for the first user. Evaluation uses batches rather than
retaining a full user-by-item score matrix; the item graph is dense I-by-I.

## 4. Binary ownership masking — 1:50–2:30

Open [evaluate](../src/gamerel/evaluation.py#L78), lines 78–82, and stay in
this file for the final step:

```python
mask = ownership[j]
scores[j, mask.indices[mask.data != 0]] = -np.inf
eligible = np.flatnonzero(np.isfinite(scores[j]))
order = np.argsort(-scores[j, eligible], kind='stable')[:max_k]
```

Show only game A's row in the W1 terminal block. Its duration weight is zero,
but its masked score is negative infinity because ownership is independent.
Setting an owned item's score to zero would not reliably exclude it.
Stable sorting preserves training-catalog order when scores tie.

## 5. Recall and NDCG — 2:30–3:30

Continue in [evaluate](../src/gamerel/evaluation.py#L99), lines 99–104.
K=2 keeps the six-game example readable; the metric formulas also apply at K=20.
For W0, the first user receives C/D and has targets C/E:

- Recall@2 = 1/2 = .5.
- DCG = 1, IDCG = 1 + 1/log2(3), so NDCG@2 is approximately .613147.
- Across all four users, macro Recall@2 = .875 and macro NDCG@2 is approximately .903287.

These individual-user and macro means have different denominators.
W2 looking better in this synthetic example does not represent the actual
Steam research findings.

## Verification and source freeze

The [synthetic tests](../tests/test_synthetic_walkthrough.py) compare all four
arms with direct production-function calls and check the fixed W0 teaching results.
The displayed first-user ranking is illustrative; the existing evaluator computes
all reported metrics. AI assistance is disclosed in the source and console output.

Production code, approved reports, and historical evidence remain unchanged.
Committing these new files changes HEAD, so G3b metadata must be frozen again and
separately approved. This teaching milestone does not authorize G3b/G4 or real data.
