"""Allowlisted, history-free dry-run export. No Git mutations or publication API."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from gamerel.jsonio import json_bytes, write_json
from gamerel.privacy import scan_public_files

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'snapshot_manifest.json'


def safe_name(name):
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_./-]+', name):
        raise ValueError('Invalid export path')
    p = Path(name)
    parts = tuple(x.lower() for x in p.parts)
    if (p.is_absolute() or '..' in parts or not parts or name == MANIFEST
            or any(x in {'.git', '.agents', '.codex', '.claude', 'private', '_internal_project_records'}
                   or x.endswith('_users') or x.startswith('.venv') for x in parts)
            or parts[0] in {'data', 'datasets', 'downloads', 'outputs', 'venv'}):
        raise ValueError('Forbidden export path')
    return p


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def preserve_bytes(name):
    return (Path(name).suffix in ('.pdf', '.png') or name.startswith('tests/fixtures/')
            or name in ('report/IEEEtran.cls', 'report/IEEEtran.bst'))


def check_sources(root, plan):
    names = plan['files']
    if len(names) != len(set(n.casefold() for n in names)):
        raise ValueError('Duplicate allowlist entries')
    paths = [safe_name(n) for n in names]
    if not set(plan['legacy_json_sha256']) <= set(names) or not set(plan['reviewed_binary_sha256']) <= set(names):
        raise ValueError('Hash pins outside allowlist')
    for name in names:
        p = root/name
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root):
            raise ValueError('Missing or unsafe export source: ' + name)
        raw = p.read_bytes()
        if len(raw) > 5*1024**2:
            raise ValueError('Unreviewed large export file: ' + name)
        if preserve_bytes(name):
            if plan['reviewed_binary_sha256'].get(name) != digest(raw):
                raise ValueError('Unreviewed or modified binary: ' + name)
        else:
            if b'\0' in raw or p.suffix in ('.zip', '.npy', '.npz', '.pkl', '.parquet', '.csv', '.tsv'):
                raise ValueError('Unsupported export material: ' + name)
            raw.decode('utf-8')
        if name in plan['legacy_json_sha256'] and digest(raw) != plan['legacy_json_sha256'][name]:
            raise ValueError('Legacy evidence bytes changed: ' + name)
        if p.suffix == '.json':
            value = json.loads(raw)
            if isinstance(value, dict) and (value.get('execution_authorized') is True
                    or value.get('status') == 'APPROVED'
                    or {'candidate_ids', 'private_directory'} <= value.keys()
                    or {'worker_pid', 'resource_preflight'} <= value.keys()):
                raise ValueError('Execution approval/scope is not public export material')
    findings = scan_public_files(root, paths)
    if findings:
        raise ValueError('Privacy/credential scan rejected export: ' + json.dumps(findings))
    return names


def export_snapshot(root, destination, plan, *, source_revision=None):
    root, destination = Path(root).resolve(), Path(destination).resolve()
    if destination.exists():
        raise FileExistsError('Snapshot destination must be unused')
    if destination.is_relative_to(root):
        raise ValueError('Snapshot must be outside the private repository')
    names = check_sources(root, plan)  # Complete review before creating output.
    payload = {name: (root/name).read_bytes() if preserve_bytes(name) or name in plan['legacy_json_sha256']
               else (root/name).read_bytes().replace(b'\r\n', b'\n') for name in names}
    if '.gitattributes' not in payload:
        raise ValueError('Snapshot needs explicit Git byte rules')
    attributes = payload['.gitattributes'].decode('utf-8').replace('\r\n', '\n').rstrip()+'\n'
    attributes = attributes.replace('* text=auto\n', '* text=auto eol=lf\n')
    attributes += '\n# Byte-exact historical evidence archive; future JSON uses the LF rule above.\n'
    for name in sorted(plan['legacy_json_sha256']):
        attributes += name+' -text\n'
    payload['.gitattributes'] = attributes.encode('utf-8')
    destination.mkdir(parents=True)
    records = []
    for name in sorted(names):
        raw = payload[name]; target = destination/name
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(raw)
        records.append({'file': name, 'bytes': len(raw), 'sha256': digest(raw),
                        'source_sha256': digest((root/name).read_bytes()),
                        'transformation': 'snapshot_legacy_attributes' if name == '.gitattributes' else
                            'byte_exact_copy' if raw == (root/name).read_bytes() else 'text_CRLF_to_LF'})
    manifest = {'schema_version': 1, 'history_included': False, 'publication_authorized': False,
                'source_base_revision': source_revision, 'files': records,
                'snapshot_content_sha256': digest(json_bytes(records)),
                'historical_json_policy': 'byte_exact_archive_with_explicit_Git_-text_rules',
                'future_json_policy': 'UTF8_ASCII_escaped_sorted_keys_final_LF',
                'verification_scope': 'public_bytes_and_aggregate_consistency_not_model_reexecution'}
    write_json(destination/MANIFEST, manifest, exclusive=True)
    verify_snapshot(destination)
    return manifest


def verify_snapshot(directory):
    directory = Path(directory).resolve()
    manifest = json.loads((directory/MANIFEST).read_bytes())
    records = manifest['files']
    names = [r['file'] for r in records]
    if len(names) != len(set(names)) or digest(json_bytes(records)) != manifest['snapshot_content_sha256']:
        raise ValueError('Invalid snapshot inventory identity')
    actual = {p.relative_to(directory).as_posix() for p in directory.rglob('*') if p.is_file()}
    if actual != set(names)|{MANIFEST} or (directory/'.git').exists():
        raise ValueError('Unexpected/missing snapshot files or Git metadata')
    for row in records:
        p = directory/safe_name(row['file'])
        if p.is_symlink() or not p.resolve().is_relative_to(directory):
            raise ValueError('Unsafe snapshot file')
        raw = p.read_bytes()
        if digest(raw) != row['sha256'] or len(raw) != row['bytes']:
            raise ValueError('Snapshot file bytes/hash changed: ' + row['file'])
    findings = scan_public_files(directory, [Path(n) for n in names]+[Path(MANIFEST)])
    if findings:
        raise ValueError('Snapshot privacy scan failed: ' + json.dumps(findings))
    return {'files': len(records), 'history_included': False, 'privacy_findings': 0,
            'snapshot_content_sha256': manifest['snapshot_content_sha256']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, default=ROOT)
    parser.add_argument('--plan', type=Path, default=ROOT/'configs/public_snapshot_files.json')
    parser.add_argument('--output-dir', type=Path)
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    if args.verify:
        if args.output_dir is not None: raise ValueError('Choose verification or export')
        print(json.dumps(verify_snapshot(args.verify))); return
    if args.output_dir is None: raise ValueError('Unused external --output-dir is required')
    import subprocess
    revision = subprocess.run(['git', '--no-optional-locks', 'rev-parse', 'HEAD'],
                              cwd=args.source_root, capture_output=True, text=True)
    result = export_snapshot(args.source_root, args.output_dir, json.loads(args.plan.read_bytes()),
                             source_revision=revision.stdout.strip() if revision.returncode == 0 else None)
    print(json.dumps({'files': len(result['files']), 'publication_authorized': False,
                      'snapshot_content_sha256': result['snapshot_content_sha256']}))


if __name__ == '__main__': main()
