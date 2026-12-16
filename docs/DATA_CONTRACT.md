# Data contract

Development experiments use `gamerel.data.load_validation()`, which opens only train
and validation, enforces their integrity contract, and rejects incomplete validation
files. `load_splits()` is reserved for separately authorized all-split integrity audits.

## Source

Public Steam files released with CPGRec (WWW 2024), `steam_data/` folder of
<https://github.com/CPGRec2024/CPGRec>. Downloaded by `scripts/download_data.py` into
`data/raw/cpgrec_steam/` (ignored by git). File sizes and SHA-256 hashes are listed in
`reports/data_audit.md`, so anyone can check they have the same files.

### Access and redistribution

The upstream root documentation does not establish a verified license permitting
redistribution of the Steam files. Public access alone is not a redistribution
grant. This repository distributes synthetic fixtures and aggregate evidence;
raw files and individual-level derivatives must remain private until their rights
and privacy implications are resolved. Dataset hashes identify inputs without
granting permission to copy them. The optional downloader is not required for
synthetic tests or aggregate-only report reproduction.

## Raw format

| file | one line per user |
|---|---|
| `train_game.txt`, `valid_data/valid_game.txt`, `test_data/test_game.txt` | `steam_user_id,app_id_1,app_id_2,...` |
| `train_time.txt`, `valid_data/valid_time.txt`, `test_data/test_time.txt` | `steam_user_id,minutes_1,minutes_2,...` |

The game and time file of a split are aligned line by line. A duration is cumulative playtime in
**minutes**; `\N` means the duration is missing.

Known problem: both training files are cut off at 22,282,240 bytes. The parser drops the cut-off last
line and keeps only users whose game line and time line are both complete and agree on user id and
length (149,377 users).

## Standard table

Each split becomes one long table, one row per user–game interaction:

| column | type | meaning |
|---|---|---|
| `user_id` | string | Steam user id |
| `item_id` | string | Steam app id (game) |
| `playtime_minutes` | float | cumulative minutes; `NaN` = missing; `0` = observed zero |

## Rules

Errors (loading stops):

1. A user–game pair appears at most once inside a split.
2. A user–game pair appears in at most one split (no leakage between train, valid and test).
3. No negative durations.

Allowed, reported in the audit, handled by the evaluation:

- A held-out user who is not in train: exclude from macro metrics and report the
  excluded-user count. The earlier all-split audit found one such test user.
- A held-out interaction on a game that is not in train (valid 10, test 6). It stays in the
  ground truth and counts as a miss.

Other rules:

- Missing duration is never turned into zero.
- Train alone defines the game catalog (2,473 games) and every statistic used for weights.
- The released splits are kept as they are; no re-splitting. There are no timestamps, so no
  temporal claims are made.
- Test is used once, at the end. Model and weight choices are made on validation.
- Masks use an independent binary ownership matrix, including zero-minute records
  whose original W1 graph weight is zero. Catalogs and mappings never drop such items.
- Macro Recall and NDCG include unknown-item targets of evaluated users as misses.
  Unknown-item targets belonging to excluded cold users are reported separately.
- Public audits store counts, never raw user identifiers. The historical all-split
  audit is retained with identifiers redacted. Model development loads only train
  and validation; final test evaluation remains separate.
