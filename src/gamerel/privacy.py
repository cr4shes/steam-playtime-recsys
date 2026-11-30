"""Check Git-visible files without displaying possible private identifiers."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

# Exclude decimal fractions and substrings of hashes; do not echo matching text.
IDENTIFIER = re.compile(r'(?<![\w.])\d{17}(?!\w)')
TEXT_SUFFIXES = {'.py', '.md', '.json', '.toml', '.txt', '.ps1', '.yml', '.yaml', '.cfg'}


def scan_public_files(root: Path, paths: list[Path]) -> list[dict]:
    findings = []
    for path in sorted(set(paths)):
        parts = path.parts
        forbidden = (not parts or path.is_absolute() or '..' in parts
                     or parts[0] in {'data', 'outputs', 'venv', '.env'}
                     or parts[0].startswith('.venv') or 'private' in parts
                     or path.suffix in {'.zip', '.npz', '.npy', '.parquet', '.pkl'}
                     or (path.suffix in {'.csv', '.tsv'} and parts[:2] != ('tests', 'fixtures')))
        if forbidden:
            findings.append({'file': path.as_posix(), 'kind': 'forbidden_git_path'})
            continue
        full = root / path
        if not full.is_file() or (path.suffix not in TEXT_SUFFIXES and path.name not in {'.gitignore', '.gitattributes'}):
            continue
        for n, line in enumerate(full.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
            if IDENTIFIER.search(line):
                findings.append({'file': path.as_posix(), 'line': n, 'kind': 'possible_private_identifier'})
    return findings


def main():
    root = Path.cwd()
    raw = subprocess.check_output(['git', '--no-optional-locks', 'ls-files', '-z',
                                   '--cached', '--others', '--exclude-standard'], cwd=root)
    paths = [Path(name) for name in raw.decode('utf-8').split('\0') if name]
    findings = scan_public_files(root, paths)
    print(json.dumps({'files_checked': len(set(paths)), 'findings': findings}, indent=2))
    raise SystemExit(bool(findings))


if __name__ == '__main__':
    main()
