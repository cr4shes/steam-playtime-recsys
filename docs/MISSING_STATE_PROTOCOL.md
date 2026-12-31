# Unplayed games in training: experiment protocol

Fixed on December 31, 2026, before any quality result of this experiment existed.
This is **pre-specified exploratory work on a reused validation split**, done after the
course report. It changes no reported number and never opens the test split.
Settings: `configs/missing_state.json`. Code: `scripts/missing_state_experiment.py`.

## Why: one state, two codes

A duration is missing (`\N`), a recorded 0, or positive. In the training files, the code
of an unplayed game depends on how new the account is. Account numbers follow creation
order, and no account above number 96.5 million has any `\N`.

| Accounts | Players | `\N` rows | 0 rows | Mean original W2 weight of these rows |
|---|---:|---:|---:|---:|
| old: below 80 million | 138,494 | 37.6% | 0.7% | 0.52 |
| between | 5,752 | 26.4% | 8.5% | 0.43 |
| new: above the last `\N` | 5,131 | 0.0% | 34.8% | 0.12 |

The same games show it. For 318 games with at least 50 owners in both the old and the
new group, the old group's `\N` rate and the new group's 0 rate correlate at 0.86. Left 4
Dead 2 Beta: 99.5% `\N`, then 97.5% 0. Portal: 26.5%, then 27.1%. Portal 2: 15.0%, then
15.1%. Team Fortress 2 and Dota 2: none in either.

So `\N` and 0 are read here as one state, **unplayed**, which the original W2 rule weights
0.52 in old accounts and 0.12 in new ones. The reading is strong but indirect: the
collection code was not available, the groups differ in age, and time played before Steam
kept records could also be stored this way. "Unplayed" means no recorded time. It does
not show dislike or a plan to play later.

## Questions

1. How much of W2's ownership loss against W0 comes from this coding?
2. With one unplayed state, does a much lower weight for it rank played games better?
3. Do differences between positive playtimes add anything after that?
4. Is a within-game percentile better than one percentile over all games?

## Training weights

Turbo-CF stays at alpha 0.5, power 1, second-order filter. The ownership mask, catalog,
cohort and tie order are those of December 5.

- **Original coding**, six recorded arms: W0, W2, GLOBAL and three W2 shuffles, unchanged.
- **Unified coding**: recorded zeros become `\N` before any weight is computed. No row is
  removed. Percentiles then use positive minutes only, and unplayed rows get weight *u*.

| Unified family | Played rows carry | *u* |
|---|---|---|
| W2 | within-game percentile weight | 0, 0.05, 0.525, 1.0 |
| CONST | one shared weight (0.525); at *u* = 0.525 it is exactly W0 | 0.05, 1.0 |
| GLOBAL | percentile over all games (lambda = 1e9) | 0.05, 0.525 |
| SHUF0, SHUF1, SHUF2 | W2 weights permuted among a game's played rows | 0.05, 0.525 |

Two more arms apply 0.05 only to games that at least half of their training owners never
played, or only to all other games; the rest stay at 0.525. They do not identify bundles.
*u* = 0 removes unplayed rows from the graph and the history but not from the mask.

Turbo-CF uses weights in the shared game graph and in the player's own history. For the
coding change and for the weight change, two crossed scorings each (new history with old
graph, and the reverse) split the difference into history, graph and interaction.

## Outcomes

- **ownership**: every held-out game. 47,027 of 116,314 targets (40.4%) are unplayed, so a
  method that favors played games can lose here.
- **h60**: at least 60 recorded minutes. Also reported: **played** (above 0 minutes) and
  **median** (at or above the game's median of positive training minutes).
- NDCG@20 rewards early positions; Recall@20 measures how many targets reach the top 20.
  Both are always shown, because they can disagree.
- **Same-player pairs** from raw scores: 1 if the higher game scores higher, 0.5 on a tie,
  else 0; averaged per player, then players equally.

| Pair test | Higher game | Lower game |
|---|---|---|
| relative | played, at or above its game median | played, below its game median |
| minutes | more minutes | fewer minutes |
| conflict | relative pairs whose higher game has fewer minutes | |
| played | played | unplayed |

`relative` and `conflict` use W2's own idea of "more", so they are not neutral. `minutes`
is reported beside them. On conflict pairs a raw-minutes score is 1 minus the shown one.

## Four primary contrasts

| ID | Contrast (first minus second) | Outcome | Margin |
|---|---|---|---:|
| C1 | W2@0.525 - original W2 | ownership NDCG@20, all players | 0.002 |
| C2 | W2@0.05 - W2@0.525 | h60 NDCG@20 | 0.002 |
| C3 | W2@0.05 - CONST@0.05 | h60 NDCG@20 | 0.002 |
| C4 | W2@0.05 - GLOBAL@0.05 | relative pairs | 0.01 |

Intervals use 10,000 whole-player bootstrap draws (seed 20261231) at 98.75% (0.05 / 4),
conditional on the fitted graphs and this split. Two separate readings, both from the
whole interval:

- **Direction**: positive if the interval is above 0, negative if below, otherwise open.
- **Size**: at least the margin if the whole interval is at or beyond it; smaller than
  the margin if the whole interval is inside both margins; otherwise undetermined.

C3 or C4 may be called **personal** only if it is positive and W2@0.05 also beats each of
the three shuffles on the same players and outcome (95% intervals above 0). An open
contrast is not evidence of no effect. The margins are research choices.

The old loss is also split exactly, overall and in each account group:

    original W2 - W0 = (original W2 - W2@0.525) + (W2@0.525 - W0)
                        coding                    minutes

If coding explains the loss, the first part is negative, is most of the total, and sits
mainly in new accounts. If the second part carries it, the minutes themselves hurt.

## Secondary results

Pointwise 95% intervals, descriptive: the contrasts listed under `secondary` in the
config, on every outcome and group; primary contrasts and crossed splits by account group;
the two game subsets with their interaction; hits by state, coverage, ties, empty
histories; and `W2@0` on players who keep a history. Library size and unplayed share are
summarized for every group, so the reader can see whom the pair tests cover.

## Safeguards

- Inputs, cohort and targets must match the December 5 hashes. The six original arms must
  reproduce their recorded ownership and h60 metrics within 1e-6 before new arms run.
- `run` needs the sha256 of the exact config that was read. Finished files are never
  overwritten. Player-level values stay in the ignored `results/private/`. Account numbers
  only form three groups; no account identifier is written to any public file.
- No weight, outcome or group is added after seeing results. Later ideas are reported
  separately, dated and labelled post hoc.

## Earlier drafts

Two drafts from the same day were never run. They treated 0 and `\N` as different states
and needed an extra control (POSMEAN) to separate zeros from minutes. External reviews
showed that a constant control mixed the two, that other players' rows reach everyone
through the graph, and that zeros gather in the players where W2 loses most. Following
that last point to account age led to the unified coding, which makes the extra control
unnecessary: with one unplayed state, CONST and W2 differ only through positive minutes.

## Known before running

Original W2 trails W0 on ownership NDCG@20 (0.5085 against 0.5141). Of that net loss,
93.5% falls on the 13,291 players with over 90% recorded durations; all 5,131 new
accounts are among them. On h60, original W2 trails GLOBAL by 0.0109 in NDCG@20 but leads
by 0.0039 in Recall@20. No unified arm and no pair test has been scored.

## Limits

Groups based on held-out games are chosen by validation outcomes. Total minutes do not
show enjoyment, dates, breaks, company or play on another account; an hour is a threshold
of use, not of liking, and it misses short finished games. A result here is an association
in one truncated release of 2013-14 data and one linear model.
