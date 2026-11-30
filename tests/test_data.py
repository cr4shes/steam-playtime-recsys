from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from gamerel.data import (ITEM, TIME, USER, DataIntegrityError, check_integrity, load_splits,
                          read_split)
from gamerel.stats import midrank_percentile, top_share

FIX = Path(__file__).parent / "fixtures"


def frame(rows):
    return pd.DataFrame(rows, columns=[USER, ITEM, TIME])


# --- parsing the released files -------------------------------------------------

def test_truncated_last_line_is_dropped():
    # both train files end without a newline: the u4 line is cut off and must not be used
    df, rep = read_split(FIX, "train")
    assert rep.game_file_truncated and rep.time_file_truncated
    assert set(df[USER]) == {"u1", "u2", "u3"}
    assert rep.kept_users == 3


def test_missing_and_zero_durations_are_kept_apart():
    df, _ = read_split(FIX, "train")
    u1 = df[df[USER] == "u1"].set_index(ITEM)[TIME]
    assert u1["10"] == 60
    assert np.isnan(u1["20"])  # \N -> missing, not zero
    assert u1["30"] == 0


def test_complete_split_reads_all_lines():
    df, rep = read_split(FIX, "test")
    assert not rep.game_file_truncated
    assert len(df) == 2 and df[TIME].tolist() == [0.0, 15.0]


def test_mismatched_lines_are_skipped(tmp_path):
    (tmp_path / "valid_data").mkdir()
    (tmp_path / "valid_data" / "valid_game.txt").write_text("a,1,2\nb,3\n")
    (tmp_path / "valid_data" / "valid_time.txt").write_text("a,5\nb,7\n")  # a: length differs
    df, rep = read_split(tmp_path, "valid")
    assert rep.mismatched_lines == 1
    assert df[USER].tolist() == ["b"]


# --- data contract ----------------------------------------------------------------

def test_fixture_splits_satisfy_the_contract():
    frames = load_splits(FIX)
    assert set(frames) == {"train", "valid", "test"}


def test_duplicate_pair_is_rejected():
    frames = {"train": frame([("u", "a", 1.0), ("u", "a", 2.0)]), "valid": frame([]), "test": frame([])}
    with pytest.raises(DataIntegrityError, match="duplicate"):
        check_integrity(frames)


def test_pair_in_two_splits_is_rejected_as_leakage():
    frames = {"train": frame([("u", "a", 1.0)]), "valid": frame([]), "test": frame([("u", "a", 3.0)])}
    with pytest.raises(DataIntegrityError, match="leakage"):
        check_integrity(frames)


def test_cold_users_and_items_are_reported_not_rejected():
    # fixture test split: u3 played game 999, which never appears in train
    frames = load_splits(FIX)
    out = check_integrity(frames)
    assert out["ok"]
    assert out["cold_item_interactions"] == {"valid": 0, "test": 1}
    assert out["cold_user_counts"] == {"valid": 0, "test": 0}


# --- statistics helpers -------------------------------------------------------------

def test_midrank_percentile_handles_ties():
    sample = np.array([1, 2, 2, 2, 5])
    assert midrank_percentile(sample, 2) == pytest.approx((1 + 0.5 * 3) / 5)
    assert midrank_percentile(sample, 0) == 0
    assert midrank_percentile(sample, 10) == 1


def test_top_share():
    assert top_share(np.array([10, 0, 0, 0, 0, 0, 0, 0, 0, 0]), 0.1) == 1.0
