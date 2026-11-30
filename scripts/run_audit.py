"""Reproduce the data audit.

    python scripts/run_audit.py [--data-dir data/raw/cpgrec_steam] [--out reports]

Needs the package installed (``pip install -e ".[dev]"``) and the data downloaded
(``python scripts/download_data.py``).
"""
from __future__ import annotations

import argparse
from pathlib import Path

from gamerel.audit import run

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=str(ROOT / "data" / "raw" / "cpgrec_steam"))
    ap.add_argument("--out", default=str(ROOT / "reports"))
    args = ap.parse_args()
    audit = run(args.data_dir, args.out)
    s = audit["splits"]["train"]
    print(f"train: {s['users']:,} users, {s['items']:,} games, {s['interactions']:,} interactions")
    print("data contract:", "satisfied" if audit["integrity"]["ok"] else "VIOLATED")
    print("report written to", Path(args.out) / "data_audit.md")


if __name__ == "__main__":
    main()
