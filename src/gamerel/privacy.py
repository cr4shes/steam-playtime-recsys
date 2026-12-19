"""Check Git-visible files without displaying possible private identifiers."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from .paths import is_local_absolute_path

# Exclude decimal fractions and substrings of hashes; do not echo matching text.
IDENTIFIER = re.compile(r'(?<![\w.])\d{17}(?!\w)')
TEXT_SUFFIXES = {'.py', '.md', '.json', '.toml', '.txt', '.ps1', '.yml', '.yaml', '.cfg',
                 '.tex', '.bib', '.cls', '.bst', '.cff'}
CREDENTIAL = re.compile(
    r'\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,}'
    r'|(?:AKIA|ASIA)[A-Z0-9]{16}|sk-(?:proj-)?[A-Za-z0-9_-]{20,}'
    r'|xox[baprs]-[A-Za-z0-9-]{15,}|AIza[A-Za-z0-9_-]{30,})\b'
    r'|-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----'
    r'|https?://[^\s/@:]+:[^\s/@]+@')
ABSOLUTE_IN_TEXT = re.compile(
    r'''(?<![\w./:\\}$~-])(?:[A-Za-z]:[\\/][^\s`"'<>]*'''
    r'''|\\\\[A-Za-z0-9_.-]+\\[A-Za-z0-9_.-][A-Za-z0-9_.$-]+'''
    r'''|/(?:home|Users|tmp|var|opt|mnt|private|usr|etc)(?=[/\s`"'<>]|$)'''
    r'''|/[A-Za-z_.-][A-Za-z0-9_.-]*/[A-Za-z0-9_.-]+'''
    r'''|file://[A-Za-z0-9_/\\.-]+)''', re.IGNORECASE)


def _absolute_locations(value,location='$'):
    if isinstance(value,dict):
        for key,child in value.items():
            yield from _absolute_locations(child,location+'.'+key)
    elif isinstance(value,list):
        for index,child in enumerate(value):
            yield from _absolute_locations(child,f'{location}[{index}]')
    elif is_local_absolute_path(value) or (isinstance(value, str) and ABSOLUTE_IN_TEXT.search(value)):
        yield location


def _has_private_user_metrics(value):
    if isinstance(value, dict):
        if value.get('artifact_type') == 'private_demo_user_selection':
            return True
        selected = value.get('selected')
        if isinstance(selected, list) and any(isinstance(row, dict) and 'training_row' in row for row in selected):
            return True
        values = value.get('values')
        if isinstance(values, dict) and isinstance(values.get('evaluation_index'), list):
            return True
        return any(_has_private_user_metrics(child) for child in value.values())
    if isinstance(value, list):
        return any(_has_private_user_metrics(child) for child in value)
    return False


def scan_public_files(root: Path, paths: list[Path], *, historical_paths=frozenset()) -> list[dict]:
    # Keep the keyword for callers; prior tracking grants no privacy exemptions.
    findings = []
    for path in sorted(set(paths)):
        parts = path.parts
        forbidden = (not parts or path.is_absolute() or '..' in parts
                     or parts[0] in {'data', 'outputs', 'venv', '.env', '_internal_project_records'}
                     or parts[0].startswith('.venv') or 'private' in parts
                     or path.suffix in {'.zip', '.npz', '.npy', '.parquet', '.pkl'}
                     or (path.suffix in {'.csv', '.tsv'} and parts[:2] != ('tests', 'fixtures'))
                     or any(part.endswith('_users') for part in parts))
        if forbidden:
            findings.append({'file': path.as_posix(), 'kind': 'forbidden_git_path'})
            continue
        full = root / path
        if not full.is_file() or (path.suffix not in TEXT_SUFFIXES and path.name not in {'.gitignore', '.gitattributes'}):
            continue
        for n, line in enumerate(full.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
            if IDENTIFIER.search(line):
                findings.append({'file': path.as_posix(), 'line': n, 'kind': 'possible_private_identifier'})
            if CREDENTIAL.search(line):
                findings.append({'file': path.as_posix(), 'line': n, 'kind': 'possible_credential'})
            if path.suffix != '.json' and path.name not in {'.gitignore', '.gitattributes'} and ABSOLUTE_IN_TEXT.search(line):
                findings.append({'file': path.as_posix(), 'line': n, 'kind': 'absolute_local_path'})
        if path.suffix=='.json':
            payload=json.loads(full.read_text(encoding='utf-8'))
            if _has_private_user_metrics(payload):
                findings.append({'file': path.as_posix(), 'kind': 'private_user_metrics'})
            for location in _absolute_locations(payload):
                findings.append({'file':path.as_posix(),'json_path':location,'kind':'absolute_local_path'})
    return findings


def main():
    root = Path.cwd()
    raw = subprocess.check_output(['git', '--no-optional-locks', 'ls-files', '-z',
                                   '--cached', '--others', '--exclude-standard'], cwd=root)
    # Omit working-tree deletions awaiting student staging; inspect every file
    # actually proposed to remain, including forcibly tracked ignored files.
    paths = [Path(name) for name in raw.decode('utf-8').split('\0') if name and (root/name).is_file()]
    findings = scan_public_files(root, paths)
    print(json.dumps({'files_checked': len(set(paths)), 'findings': findings}, indent=2))
    raise SystemExit(bool(findings))


if __name__ == '__main__':
    main()
