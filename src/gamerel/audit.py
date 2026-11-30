"""Data audit for the CPGRec Steam release: counts, duration semantics, splits, popularity.

Run through ``scripts/run_audit.py``. Writes ``reports/data_audit.md``,
``reports/data_audit.json`` and figures under ``reports/figures/``.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd

from .data import ITEM, SPLIT_FILES, TIME, USER, check_integrity, read_all, read_game_names
from .stats import gini, midrank_percentile, top_share

# Two well-known games used to illustrate why the same number of hours means different things.
EXAMPLE_GAMES = {"400": "Portal", "72850": "The Elder Scrolls V: Skyrim"}
SPARSE_DURATION_THRESHOLD = 30  # games with fewer observed training durations than this are "sparse"


def duration_status(df: pd.DataFrame) -> dict[str, float]:
    m = df[TIME]
    n = len(df)
    return {
        "interactions": int(n),
        "missing_share": float(m.isna().sum() / n),
        "zero_share": float((m == 0).sum() / n),
        "positive_share": float((m > 0).sum() / n),
    }


def file_provenance(data_dir: str | Path) -> list[dict]:
    """Size and SHA-256 of every raw file the parser reads, so others can check they have the same data."""
    rows = []
    for split, (game, time) in SPLIT_FILES.items():
        for rel in (game, time):
            path = Path(data_dir) / rel
            h = hashlib.sha256()
            with open(path, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
            rows.append({"file": rel, "bytes": path.stat().st_size, "sha256": h.hexdigest()})
    return rows


def compute_audit(data_dir: str | Path) -> tuple[dict, dict[str, pd.DataFrame]]:
    frames, reports = read_all(data_dir)
    names = read_game_names(data_dir)
    tr, va, te = frames["train"], frames["valid"], frames["test"]
    out: dict = {"provenance": file_provenance(data_dir),
                 "parse": {k: asdict(v) for k, v in reports.items()}}

    # sizes and duration semantics per split
    out["splits"] = {}
    for split, df in frames.items():
        d = duration_status(df)
        d["users"] = int(df[USER].nunique())
        d["items"] = int(df[ITEM].nunique())
        d["duplicate_user_item_pairs"] = int(df.duplicated([USER, ITEM]).sum())
        out["splits"][split] = d

    # data contract: duplicates, leakage, negative durations, cold users/items
    integrity = check_integrity(frames, strict=False)
    out["integrity"] = integrity

    # joins between splits
    train_users = set(tr[USER])
    out["joins"] = {
        "valid_users_in_train": len(set(va[USER]) & train_users),
        "test_users_in_train": len(set(te[USER]) & train_users),
        "test_cold_user_count": integrity["cold_user_counts"]["test"],
        "valid_cold_user_count": integrity["cold_user_counts"]["valid"],
        "valid_interactions_unseen_item": integrity["cold_item_interactions"]["valid"],
        "test_interactions_unseen_item": integrity["cold_item_interactions"]["test"],
    }
    evaluated = set(va[USER]) | set(te[USER])
    n_tr = int(tr[USER].isin(evaluated).sum())
    total = n_tr + len(va) + len(te)
    out["joins"]["evaluated_users_split_shares"] = {
        "train": n_tr / total, "valid": len(va) / total, "test": len(te) / total}

    # sparsity and activity
    per_user = tr.groupby(USER).size()
    per_item = tr.groupby(ITEM).size().sort_values(ascending=False)
    out["train_activity"] = {
        "density": float(len(tr) / (tr[USER].nunique() * tr[ITEM].nunique())),
        "interactions_per_user": {"min": int(per_user.min()), "median": float(per_user.median()),
                                  "mean": float(per_user.mean()), "max": int(per_user.max())},
        "interactions_per_item": {"min": int(per_item.min()), "median": float(per_item.median()),
                                  "mean": float(per_item.mean()), "max": int(per_item.max())},
        "top10pct_items_share": top_share(per_item.values, 0.10),
        "item_gini": gini(per_item.values),
        "top5_items": [{"item": i, "name": names.get(i, "?"), "interactions": int(c)}
                       for i, c in per_item.head(5).items()],
    }

    # per-game observed durations (the input of game-relative weighting)
    obs = tr[tr[TIME].notna()]
    obs_count = obs.groupby(ITEM).size().reindex(per_item.index, fill_value=0)
    pos = obs.loc[obs[TIME] > 0, TIME]
    out["durations"] = {
        "games_with_no_observed_duration": int((obs_count == 0).sum()),
        f"games_with_fewer_than_{SPARSE_DURATION_THRESHOLD}_observed": int((obs_count < SPARSE_DURATION_THRESHOLD).sum()),
        "positive_hours_quantiles": {str(q): float(pos.quantile(q) / 60) for q in (0.5, 0.9, 0.99, 0.999)},
        "max_hours": float(pos.max() / 60),
        "users_with_all_durations_missing": int(tr.groupby(USER)[TIME].apply(lambda s: s.isna().all()).sum()),
    }

    examples = {}
    for item, label in EXAMPLE_GAMES.items():
        s = obs.loc[obs[ITEM] == item, TIME].to_numpy()
        if s.size == 0:
            continue
        examples[item] = {
            "name": names.get(item, label),
            "observed_durations": int(s.size),
            "median_hours": float(np.median(s) / 60),
            "percentile_of_10_hours": midrank_percentile(s, 600.0),
        }
    out["game_relative_examples"] = examples

    tables = {"per_item": per_item, "per_user": per_user, "obs_count": obs_count, "observed": obs}
    return out, tables


def make_figures(audit: dict, tables: dict, frames_dir: Path) -> list[str]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    frames_dir.mkdir(parents=True, exist_ok=True)
    written = []

    # 1) popularity long tail
    per_item = tables["per_item"].to_numpy()
    fig, ax = plt.subplots(figsize=(6, 3.6))
    ax.plot(np.arange(1, per_item.size + 1), per_item, lw=1.5)
    k = int(round(0.1 * per_item.size))
    ax.axvline(k, ls="--", c="gray", lw=1)
    ax.set_yscale("log")
    ax.set_xlabel("game rank by training interactions")
    ax.set_ylabel("interactions (log)")
    ax.set_title(f"Top 10% of games hold {audit['train_activity']['top10pct_items_share']:.0%} of interactions")
    fig.tight_layout(); p = frames_dir / "popularity_long_tail.png"; fig.savefig(p, dpi=150); plt.close(fig); written.append(p.name)

    # 2) duration status per split
    fig, ax = plt.subplots(figsize=(6, 3.2))
    splits = list(audit["splits"].keys())
    bottom = np.zeros(len(splits))
    for key, label in (("positive_share", "> 0 minutes"), ("zero_share", "0 minutes"), ("missing_share", "missing (\\N)")):
        vals = np.array([audit["splits"][s][key] for s in splits])
        ax.bar(splits, vals, bottom=bottom, label=label)
        bottom += vals
    ax.set_ylabel("share of interactions"); ax.legend(loc="lower right", fontsize=8)
    ax.set_title("Duration status by split")
    fig.tight_layout(); p = frames_dir / "duration_status_by_split.png"; fig.savefig(p, dpi=150); plt.close(fig); written.append(p.name)

    # 3) same hours, different meaning: Portal vs Skyrim
    obs = tables["observed"]
    fig, ax = plt.subplots(figsize=(6, 3.6))
    for item, info in audit["game_relative_examples"].items():
        s = np.sort(obs.loc[obs[ITEM] == item, TIME].to_numpy() / 60)
        s = np.clip(s, 0.01, None)
        ax.plot(s, np.arange(1, s.size + 1) / s.size,
                label=f"{info['name']} (10 h = {info['percentile_of_10_hours']:.0%})")
    ax.axvline(10, ls="--", c="gray", lw=1)
    ax.set_xscale("log"); ax.set_xlabel("cumulative playtime (hours, log)"); ax.set_ylabel("share of players")
    ax.set_title("Ten hours: high for Portal, low for Skyrim"); ax.legend(fontsize=8)
    fig.tight_layout(); p = frames_dir / "game_relative_playtime_example.png"; fig.savefig(p, dpi=150); plt.close(fig); written.append(p.name)

    # 4) observed durations per game
    cnt = tables["obs_count"].to_numpy()
    fig, ax = plt.subplots(figsize=(6, 3.2))
    ax.hist(np.log10(cnt + 1), bins=40)
    ax.axvline(np.log10(SPARSE_DURATION_THRESHOLD + 1), ls="--", c="gray", lw=1)
    ax.set_xlabel("log10(observed training durations per game + 1)"); ax.set_ylabel("games")
    ax.set_title(f"{audit['durations'][f'games_with_fewer_than_{SPARSE_DURATION_THRESHOLD}_observed']} games have < {SPARSE_DURATION_THRESHOLD} observed durations")
    fig.tight_layout(); p = frames_dir / "observed_durations_per_game.png"; fig.savefig(p, dpi=150); plt.close(fig); written.append(p.name)

    # 5) user activity
    pu = tables["per_user"].to_numpy()
    fig, ax = plt.subplots(figsize=(6, 3.2))
    ax.hist(pu, bins=np.logspace(np.log10(pu.min()), np.log10(pu.max()), 40))
    ax.set_xscale("log"); ax.set_xlabel("training interactions per user (log)"); ax.set_ylabel("users")
    ax.set_title("User activity is heavy-tailed")
    fig.tight_layout(); p = frames_dir / "user_activity.png"; fig.savefig(p, dpi=150); plt.close(fig); written.append(p.name)
    return written


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def render_markdown(a: dict, figures: list[str]) -> str:
    s = a["splits"]; j = a["joins"]; ta = a["train_activity"]; d = a["durations"]
    lines = ["# Data audit: CPGRec Steam release", "",
             "Generated by `python scripts/run_audit.py`. Numbers come from the released files only.", "",
             "## Splits", "",
             "| split | users | games | interactions | > 0 min | 0 min | missing |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for name, v in s.items():
        lines.append(f"| {name} | {v['users']:,} | {v['items']:,} | {v['interactions']:,} | "
                     f"{_pct(v['positive_share'])} | {_pct(v['zero_share'])} | {_pct(v['missing_share'])} |")
    p = a["parse"]["train"]
    lines += ["", "## File integrity", "",
              f"- `train_game.txt` and `train_time.txt` both end mid-line (cut off at a fixed size). "
              f"Complete lines: {p['game_lines']:,} (game) and {p['time_lines']:,} (time).",
              f"- Kept users (complete and aligned in both files): **{p['kept_users']:,}**; "
              f"mismatched lines: {p['mismatched_lines']}; time lines with no game partner: {p['unpaired_lines']:,}.",
              "- Valid and test files are complete.",
              "", "## Joins between splits", "",
              f"- Valid users found in usable train: {j['valid_users_in_train']:,} / {s['valid']['users']:,}.",
              f"- Test users found in usable train: {j['test_users_in_train']:,} / {s['test']['users']:,} "
              f"(cold users: {j['test_cold_user_count']}).",
              f"- Held-out interactions on games never seen in training: valid {j['valid_interactions_unseen_item']}, "
              f"test {j['test_interactions_unseen_item']} (counted as misses, reported separately).",
              "- Within the evaluated users, interactions split "
              + " / ".join(f"{k} {_pct(v)}" for k, v in j["evaluated_users_split_shares"].items()) + ".",
              "", "## Data contract checks", "",
              "| check | train | valid | test |", "|---|---:|---:|---:|",
              "| duplicate user–game pairs | " + " | ".join(str(a["integrity"]["duplicates"][k]) for k in ("train", "valid", "test")) + " |",
              "| negative durations | " + " | ".join(str(a["integrity"]["negative_durations"][k]) for k in ("train", "valid", "test")) + " |",
              "",
              "Pairs shared between splits (leakage): " + ", ".join(f"{k} {v}" for k, v in a["integrity"]["pair_overlap"].items())
              + f". Contract {'satisfied' if a['integrity']['ok'] else '**violated**'}.",
              "", "## Sparsity and popularity (train)", "",
              f"- Density: {ta['density']:.4f} ({_pct(ta['density'])} of user–game cells are filled).",
              f"- Interactions per user: min {ta['interactions_per_user']['min']}, median {ta['interactions_per_user']['median']:.0f}, "
              f"mean {ta['interactions_per_user']['mean']:.1f}, max {ta['interactions_per_user']['max']:,}.",
              f"- Top 10% of games hold **{_pct(ta['top10pct_items_share'])}** of interactions (Gini {ta['item_gini']:.2f}).",
              "- Most interacted-with games: " + ", ".join(f"{g['name']} ({g['interactions']:,})" for g in ta["top5_items"]) + ".",
              "", "## Durations (train)", "",
              f"- Games with no observed duration: {d['games_with_no_observed_duration']}; "
              f"with fewer than {SPARSE_DURATION_THRESHOLD}: **{d[f'games_with_fewer_than_{SPARSE_DURATION_THRESHOLD}_observed']}**.",
              "- Positive playtime quantiles (hours): " + ", ".join(f"q{float(q):g} = {v:,.1f}" for q, v in d["positive_hours_quantiles"].items())
              + f"; maximum {d['max_hours']:,.0f} h (extreme values exist).",
              f"- Users whose every training duration is missing: {d['users_with_all_durations_missing']:,}.",
              "", "## Same hours, different meaning", "",
              "| game | observed durations | median hours | percentile of 10 h |", "|---|---:|---:|---:|"]
    for v in a["game_relative_examples"].values():
        lines.append(f"| {v['name']} | {v['observed_durations']:,} | {v['median_hours']:.1f} | {_pct(v['percentile_of_10_hours'])} |")
    lines += ["", "## Raw files (provenance)", "", "| file | bytes | SHA-256 (first 16) |", "|---|---:|---|"]
    lines += [f"| `{r['file']}` | {r['bytes']:,} | `{r['sha256'][:16]}` |" for r in a["provenance"]]
    lines += ["", "## Figures", ""] + [f"![{f}](figures/{f})" for f in figures] + [""]
    return "\n".join(lines)


def run(data_dir: str | Path, report_dir: str | Path = "reports") -> dict:
    report_dir = Path(report_dir)
    audit, tables = compute_audit(data_dir)
    figures = make_figures(audit, tables, report_dir / "figures")
    (report_dir / "data_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    (report_dir / "data_audit.md").write_text(render_markdown(audit, figures), encoding="utf-8")
    return audit
