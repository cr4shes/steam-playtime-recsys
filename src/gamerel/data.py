"""Loading the public Steam files released with CPGRec (WWW 2024).

File format (one line per user, the two files of a split are aligned line by line):

    *_game.txt : steam_user_id,app_id_1,app_id_2,...
    *_time.txt : steam_user_id,minutes_1,minutes_2,...

A duration is cumulative playtime in minutes; ``\\N`` marks a missing duration
(the interaction is kept, its duration is unknown). The released ``train_*``
files are cut off at a fixed byte size, so their last line is incomplete and
the game/time files stop at different users. Only users whose game line and
time line are both complete and agree on user id and length are kept.

Every split is returned as a long table with the columns of the data contract
(``docs/DATA_CONTRACT.md``): ``user_id``, ``item_id``, ``playtime_minutes``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import io

import numpy as np
import pandas as pd
from scipy import sparse

USER, ITEM, TIME = "user_id", "item_id", "playtime_minutes"
COLUMNS = (USER, ITEM, TIME)
MISSING_TOKEN = "\\N"

SPLIT_FILES = {
    "train": ("train_game.txt", "train_time.txt"),
    "valid": ("valid_data/valid_game.txt", "valid_data/valid_time.txt"),
    "test": ("test_data/test_game.txt", "test_data/test_time.txt"),
}


@dataclass
class ParseReport:
    """What happened while parsing one split; kept for the data audit."""

    split: str
    game_lines: int = 0
    time_lines: int = 0
    game_file_truncated: bool = False
    time_file_truncated: bool = False
    kept_users: int = 0
    mismatched_lines: int = 0
    unpaired_lines: int = 0
    bad_duration_tokens: int = 0
    notes: list[str] = field(default_factory=list)


class DataIntegrityError(ValueError):
    """The splits break the data contract (duplicates, leakage or negative durations)."""


def _read_complete_lines(path: Path, *, _read_bytes=None) -> tuple[list[str], bool]:
    """Return the complete lines of a file and whether its last line was cut off."""
    if _read_bytes is None:
        raw = path.read_text(encoding="utf-8", errors="replace")
    else:
        # Same decoding/universal-newline policy for an authenticated byte snapshot.
        with io.TextIOWrapper(io.BytesIO(_read_bytes(path)), encoding='utf-8', errors='replace') as stream:
            raw = stream.read()
    truncated = len(raw) > 0 and not raw.endswith("\n")
    lines = raw.split("\n")
    lines = lines[:-1]  # either the empty string after the final newline, or the cut-off line
    return [ln.rstrip("\r") for ln in lines if ln.strip()], truncated


def _parse_duration(token: str) -> float | None:
    token = token.strip()
    if token == MISSING_TOKEN or token == "":
        return None
    return float(token)


def read_split(data_dir: str | Path, split: str, *, _read_bytes=None) -> tuple[pd.DataFrame, ParseReport]:
    """Read one split into a long table ``user_id, item_id, playtime_minutes``.

    ``playtime_minutes`` is NaN where the duration is missing (``\\N``); 0 stays 0.
    """
    data_dir = Path(data_dir)
    game_name, time_name = SPLIT_FILES[split]
    if _read_bytes is None:
        game_lines, game_trunc = _read_complete_lines(data_dir / game_name)
        time_lines, time_trunc = _read_complete_lines(data_dir / time_name)
    else:
        game_lines, game_trunc = _read_complete_lines(data_dir / game_name, _read_bytes=_read_bytes)
        time_lines, time_trunc = _read_complete_lines(data_dir / time_name, _read_bytes=_read_bytes)

    rep = ParseReport(split=split, game_lines=len(game_lines), time_lines=len(time_lines),
                      game_file_truncated=game_trunc, time_file_truncated=time_trunc)
    rep.unpaired_lines = abs(len(game_lines) - len(time_lines))

    users: list[str] = []
    items: list[str] = []
    minutes: list[float] = []
    for g_line, t_line in zip(game_lines, time_lines):
        g = g_line.split(",")
        t = t_line.split(",")
        if g[0] != t[0] or len(g) != len(t):
            rep.mismatched_lines += 1
            continue
        parsed = []
        ok = True
        for tok in t[1:]:
            try:
                parsed.append(_parse_duration(tok))
            except ValueError:
                ok = False
                break
        if not ok:
            rep.bad_duration_tokens += 1
            continue
        rep.kept_users += 1
        uid = g[0]
        for it, m in zip(g[1:], parsed):
            users.append(uid)
            items.append(it.strip())
            minutes.append(np.nan if m is None else m)

    if game_trunc or time_trunc:
        rep.notes.append("file ends without a newline: last line dropped as cut off")
    if rep.unpaired_lines:
        rep.notes.append(f"{rep.unpaired_lines} complete lines in the longer file have no partner and are dropped")

    df = pd.DataFrame({USER: users, ITEM: items, TIME: np.asarray(minutes, dtype=float)})
    return df, rep


def read_all(data_dir: str | Path) -> tuple[dict[str, pd.DataFrame], dict[str, ParseReport]]:
    frames, reports = {}, {}
    for split in SPLIT_FILES:
        frames[split], reports[split] = read_split(data_dir, split)
    return frames, reports


def check_integrity(frames: dict[str, pd.DataFrame], strict: bool = True) -> dict:
    """Check the splits against the data contract.

    Errors (raise ``DataIntegrityError`` when ``strict``):
      * the same user–game pair twice inside a split,
      * the same user–game pair in two splits (leakage),
      * negative durations.
    Reported but allowed (the evaluation handles them):
      * held-out users absent from train (cold users),
      * held-out interactions on games absent from train (counted as misses).
    """
    out: dict = {"duplicates": {}, "negative_durations": {}, "nonfinite_durations": {},
                 "blank_identifiers": {}, "pair_overlap": {}}
    pairs = {}
    for name, df in frames.items():
        out["duplicates"][name] = int(df.duplicated([USER, ITEM]).sum())
        out["negative_durations"][name] = int((df[TIME] < 0).sum())
        durations = df[TIME].to_numpy(dtype=float)
        out["nonfinite_durations"][name] = int((~np.isnan(durations) & ~np.isfinite(durations)).sum())
        out["blank_identifiers"][name] = int((df[USER].isna() | df[ITEM].isna()
            | df[USER].astype(str).str.strip().eq('') | df[ITEM].astype(str).str.strip().eq('')).sum())
        pairs[name] = pd.MultiIndex.from_frame(df[[USER, ITEM]])
    names = list(frames)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            out["pair_overlap"][f"{a}&{b}"] = int(pairs[a].isin(pairs[b]).sum())

    if "train" in frames:
        tr = frames["train"]
        train_users, train_items = set(tr[USER]), set(tr[ITEM])
        out["cold_user_counts"], out["cold_item_interactions"] = {}, {}
        out["cold_user_interactions"], out["cold_item_counts"] = {}, {}
        for name in names:
            if name == "train":
                continue
            df = frames[name]
            out["cold_user_counts"][name] = len(set(df[USER]) - train_users)
            out["cold_user_interactions"][name] = int((~df[USER].isin(train_users)).sum())
            out["cold_item_counts"][name] = len(set(df[ITEM]) - train_items)
            out["cold_item_interactions"][name] = int((~df[ITEM].isin(train_items)).sum())

    problems = [f"{k} duplicate pairs in {s}" for s, k in out["duplicates"].items() if k]
    problems += [f"{k} negative durations in {s}" for s, k in out["negative_durations"].items() if k]
    problems += [f"{k} nonfinite durations in {s}" for s, k in out["nonfinite_durations"].items() if k]
    problems += [f"{k} blank identifiers in {s}" for s, k in out["blank_identifiers"].items() if k]
    problems += [f"{k} pairs shared by {s} (leakage)" for s, k in out["pair_overlap"].items() if k]
    out["ok"] = not problems
    if strict and problems:
        raise DataIntegrityError("; ".join(problems))
    return out


def load_splits(data_dir: str | Path) -> dict[str, pd.DataFrame]:
    """All-split integrity audit only. Development must use load_validation()."""
    frames, _ = read_all(data_dir)
    check_integrity(frames, strict=True)
    return frames


@dataclass
class TrainingData:
    train: pd.DataFrame
    users: pd.Index
    items: pd.Index
    parse_report: ParseReport
    integrity: dict


def load_training(data_dir: str | Path) -> TrainingData:
    """Read only the two training files; no held-out path is opened or required."""
    train, report = read_split(data_dir, 'train')
    integrity = check_integrity({'train': train})
    if train.empty or report.mismatched_lines or report.bad_duration_tokens:
        raise DataIntegrityError('Require nonempty, well-formed paired training interactions')
    return TrainingData(train, pd.Index(pd.unique(train[USER])),
                        pd.Index(pd.unique(train[ITEM])), report, integrity)


@dataclass
class ValidationData:
    train: pd.DataFrame
    valid: pd.DataFrame
    users: pd.Index
    items: pd.Index
    parse_reports: dict[str, ParseReport]
    integrity: dict


def load_validation(data_dir: str | Path, *, _read_bytes=None) -> ValidationData:
    """Load only train/valid; do not inspect, open, or require the test split."""
    if _read_bytes is None:
        train, tr_report = read_split(data_dir, 'train')
        valid, va_report = read_split(data_dir, 'valid')
    else:
        train, tr_report = read_split(data_dir, 'train', _read_bytes=_read_bytes)
        valid, va_report = read_split(data_dir, 'valid', _read_bytes=_read_bytes)
    if va_report.game_file_truncated or va_report.time_file_truncated or va_report.unpaired_lines:
        raise DataIntegrityError('Validation files must be complete and fully paired')
    integrity = check_integrity({'train': train, 'valid': valid})
    if train.empty or valid.empty:
        raise DataIntegrityError('Training and validation must both contain interactions')
    for report in (tr_report, va_report):
        if report.mismatched_lines or report.bad_duration_tokens:
            raise DataIntegrityError('Malformed paired lines; inspect aggregate parser counters')
    return ValidationData(train, valid, pd.Index(pd.unique(train[USER])),
                          pd.Index(pd.unique(train[ITEM])),
                          {'train': tr_report, 'valid': va_report}, integrity)


def matrix_from_train(train: pd.DataFrame, users: pd.Index, items: pd.Index,
                      weights=None) -> sparse.csr_matrix:
    """Nonnegative weighted matrix. Use an independent ones matrix for ownership."""
    u, i = users.get_indexer(train[USER]), items.get_indexer(train[ITEM])
    if (u < 0).any() or (i < 0).any():
        raise DataIntegrityError('Training rows outside training mappings')
    values = np.ones(len(train), dtype=np.float32) if weights is None else np.asarray(weights, dtype=np.float32)
    if values.shape != (len(train),) or not np.isfinite(values).all() or (values < 0).any():
        raise ValueError('Weights must be finite, nonnegative and one per training row')
    result = sparse.csr_matrix((values, (u, i)), shape=(len(users), len(items)), dtype=np.float32)
    result.eliminate_zeros()
    return result


def read_game_names(data_dir: str | Path) -> dict[str, str]:
    """app_id -> game name from ``App_ID_Info.txt`` (names may contain commas)."""
    names: dict[str, str] = {}
    path = Path(data_dir) / "App_ID_Info.txt"
    if not path.exists():
        return names
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        parts = line.rsplit(",", 6)
        if len(parts) < 7:
            continue
        head = parts[0].split(",", 1)
        if len(head) == 2:
            names[head[0].strip()] = head[1].strip()
    return names
