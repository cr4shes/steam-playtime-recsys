"""Check Git-visible files without displaying possible private identifiers."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from .paths import is_local_absolute_path

# Exclude decimal fractions and substrings of hashes; do not echo matching text.
IDENTIFIER = re.compile(r'(?<![\w.])\d{17}(?!\w)')
TEXT_SUFFIXES = {'.py', '.md', '.json', '.toml', '.txt', '.ps1', '.yml', '.yaml', '.cfg'}


def _absolute_locations(value,location='$'):
    if isinstance(value,dict):
        for key,child in value.items():
            yield from _absolute_locations(child,location+'.'+key)
    elif isinstance(value,list):
        for index,child in enumerate(value):
            yield from _absolute_locations(child,f'{location}[{index}]')
    elif is_local_absolute_path(value):
        yield location


def scan_public_files(root: Path, paths: list[Path], *, historical_paths=frozenset()) -> list[dict]:
    findings = []
    for path in sorted(set(paths)):
        parts = path.parts
        forbidden = (not parts or path.is_absolute() or '..' in parts
                     or parts[0] in {'data', 'outputs', 'venv', '.env', '_internal_project_records'}
                     or parts[0].startswith('.venv') or 'private' in parts
                     or path.suffix in {'.zip', '.npz', '.npy', '.parquet', '.pkl'}
                     or (path.suffix in {'.csv', '.tsv'} and parts[:2] != ('tests', 'fixtures'))
                     or (any(part.endswith('_users') for part in parts) and path not in historical_paths))
        if forbidden:
            findings.append({'file': path.as_posix(), 'kind': 'forbidden_git_path'})
            continue
        full = root / path
        if not full.is_file() or (path.suffix not in TEXT_SUFFIXES and path.name not in {'.gitignore', '.gitattributes'}):
            continue
        for n, line in enumerate(full.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
            if IDENTIFIER.search(line):
                findings.append({'file': path.as_posix(), 'line': n, 'kind': 'possible_private_identifier'})
        # Historical measured records stay byte-exact. Reject local paths in new
        # public JSON even if someone bypasses the normal result serializer.
        if path.suffix=='.json' and path not in historical_paths:
            payload=json.loads(full.read_text(encoding='utf-8'))
            for location in _absolute_locations(payload):
                findings.append({'file':path.as_posix(),'json_path':location,'kind':'absolute_local_path'})
    return findings


def main():
    root = Path.cwd()
    raw = subprocess.check_output(['git', '--no-optional-locks', 'ls-files', '-z',
                                   '--cached', '--others', '--exclude-standard'], cwd=root)
    paths = [Path(name) for name in raw.decode('utf-8').split('\0') if name]
    # Preserve previously committed indexed results; new sidecars are private.
    # HEAD, rather than the index, prevents a newly staged sidecar bypassing this.
    try:
        historical = subprocess.check_output(['git', '--no-optional-locks', 'ls-tree', '-r',
                                               '--name-only', '-z', 'HEAD'], cwd=root)
        historical_paths = {Path(name) for name in historical.decode('utf-8').split('\0') if name}
    except subprocess.CalledProcessError:
        historical_paths = set()
    findings = scan_public_files(root, paths, historical_paths=historical_paths)
    print(json.dumps({'files_checked': len(set(paths)), 'findings': findings}, indent=2))
    raise SystemExit(bool(findings))


if __name__ == '__main__':
    main()
