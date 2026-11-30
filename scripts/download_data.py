"""Download the public Steam files released with CPGRec (WWW 2024) into data/raw/cpgrec_steam.

Usage:
    python scripts/download_data.py                 # download the GitHub zip (~40 MB)
    python scripts/download_data.py --from-dir PATH # copy from an existing clone's steam_data folder

Only the files the project needs are extracted. The data stays out of git (see .gitignore).
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

ZIP_URL = "https://codeload.github.com/CPGRec2024/CPGRec/zip/refs/heads/main"
NEEDED = [
    "train_game.txt", "train_time.txt",
    "valid_data/valid_game.txt", "valid_data/valid_time.txt",
    "test_data/test_game.txt", "test_data/test_time.txt",
    "App_ID_Info.txt", "Games_Genres.txt", "Games_Developers.txt", "Games_Publishers.txt",
]
ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "data" / "raw" / "cpgrec_steam"


def md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def from_zip(zip_path: Path) -> None:
    with zipfile.ZipFile(zip_path) as z:
        members = {n.split("/steam_data/", 1)[1]: n for n in z.namelist() if "/steam_data/" in n}
        for rel in NEEDED:
            if rel not in members:
                sys.exit(f"missing in zip: steam_data/{rel}")
            out = DEST / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            with z.open(members[rel]) as src, open(out, "wb") as dst:
                shutil.copyfileobj(src, dst)


def from_dir(src_dir: Path) -> None:
    for rel in NEEDED:
        src = src_dir / rel
        if not src.exists():
            sys.exit(f"missing: {src}")
        out = DEST / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-dir", type=Path, help="steam_data folder of an existing CPGRec clone")
    args = ap.parse_args()
    DEST.mkdir(parents=True, exist_ok=True)
    if args.from_dir:
        from_dir(args.from_dir)
    else:
        zip_path = ROOT / "data" / "cpgrec.zip"
        if not zip_path.exists():
            print("downloading", ZIP_URL)
            req = urllib.request.Request(ZIP_URL, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=600) as r, open(zip_path, "wb") as fh:
                shutil.copyfileobj(r, fh)
        from_zip(zip_path)
    for rel in NEEDED:
        p = DEST / rel
        print(f"{rel:32s} {p.stat().st_size:>12,d} bytes  md5 {md5(p)[:8]}")
    print("data ready in", DEST)


if __name__ == "__main__":
    main()
