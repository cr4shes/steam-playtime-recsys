"""G3 preparation boundary. Importing this module does not access data or select users."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

import numpy as np

from . import data, demo
from .jsonio import json_bytes, write_json
from .paths import resolve_data_dir
from .validation import environment_metadata, repository_root, sha256, validate_private_dir

G1_REVISION = '2767e682f61c736978a669e0e437f3387e05970b'
REFERENCE = 'results/ials_validation_smoke_W0.json'
OUTPUT = 'results/private/demo_abc/selection.json'
AUTHORIZATION = 'results/private/demo_abc/g3b_authorization.json'
INPUTS = ('train_game.txt', 'train_time.txt', 'valid_data/valid_game.txt', 'valid_data/valid_time.txt')


def _git(root, *args):
    return subprocess.check_output(['git', '--no-optional-locks', '-C', str(root), *args],
                                   stderr=subprocess.DEVNULL)


def _hash(raw):
    return hashlib.sha256(raw).hexdigest()


def _reference_identity(root):
    raw = _git(root, 'show', G1_REVISION+':'+REFERENCE)
    record = json.loads(raw)
    counts = {key: record['data'][key] for key in
              ('train_users', 'train_items', 'train_interactions', 'valid_users', 'valid_interactions')}
    if list(counts.values()) != [149377, 2473, 3608947, 50000, 116314]:
        raise ValueError('Unexpected committed authority population')
    cohort = record['runs'][0]['per_user_artifact']['cohort']
    if cohort['count'] != 50000:
        raise ValueError('Unexpected committed authority cohort')
    return {'authority': {'revision': G1_REVISION, 'file': REFERENCE, 'git_blob_sha256': _hash(raw)},
            'input_files': record['input_files'], 'data': counts,
            'mapping': record['mapping'], 'cohort': cohort}


def preparation_requirements():
    """Read committed aggregate metadata only; does not resolve or open datasets."""
    root = repository_root(Path(__file__).parent)
    if root is None:
        raise ValueError('G3 requires the reviewed Git repository')
    return _reference_identity(root)


def _source_state():
    root = repository_root(Path(__file__).parent)
    if root is None:
        raise ValueError('G3 requires the reviewed Git repository')
    head = _git(root, 'rev-parse', 'HEAD').decode().strip()
    original = _git(root, 'show', G1_REVISION+':src/gamerel/demo.py')
    if _git(root, 'show', 'HEAD:src/gamerel/demo.py') != original:
        raise ValueError('Reviewed G1 source identity changed')
    return root, {'head': head,
        'dirty': bool(_git(root, 'status', '--porcelain=v1', '--untracked-files=all')),
        'source_sha256': {p.name: sha256(p) for p in sorted(Path(__file__).parent.glob('*.py'))},
        'g1_source': {'revision': G1_REVISION, 'file': 'src/gamerel/demo.py', 'git_blob_sha256': _hash(original)},
        'environment': environment_metadata()}


def _not_cloud(path):
    path = Path(path).resolve()
    names = ('onedrive', 'dropbox', 'google drive', 'googledrive', 'icloud', 'box sync')
    if any(part.casefold().startswith(names) for part in path.parts):
        raise ValueError('Cloud-synchronised paths are not permitted')
    for key in ('OneDrive', 'OneDriveConsumer', 'OneDriveCommercial', 'Dropbox', 'GoogleDrive', 'iCloudDrive'):
        if os.environ.get(key) and path.is_relative_to(Path(os.environ[key]).resolve()):
            raise ValueError('Cloud-synchronised paths are not permitted')


def _private_path(root, path):
    path = Path(path)
    if not path.resolve().is_relative_to(root/'results/private'):
        raise ValueError('G3 requires repository-private storage')
    _not_cloud(path)
    if validate_private_dir(path.parent) != 'ignored_repository_private':
        raise ValueError('G3 requires ignored repository-private storage')
    return path


def _read_verified_inputs(directory, entries):
    if (len(entries) != 4 or [row['file'] for row in entries] != list(INPUTS)
            or any(type(row['bytes']) is not int or row['bytes'] <= 0
                   or not re.fullmatch('[a-f0-9]{64}', str(row['sha256'])) for row in entries)):
        raise ValueError('G3 permits exactly four complete train/validation identities')
    snapshots = {}
    for row in entries:
        path = directory/row['file']
        if (not path.resolve().is_relative_to(directory)
                or any(directory.joinpath(*Path(row['file']).parts[:i]).is_symlink()
                       for i in range(1, len(Path(row['file']).parts)+1))):
            raise ValueError('Redirected input path is forbidden')
        raw = path.read_bytes()
        if len(raw) != row['bytes'] or _hash(raw) != row['sha256']:
            raise ValueError('Input size or SHA-256 differs from committed authority')
        snapshots[path.resolve()] = raw
    def read_bytes(path):
        resolved = Path(path).resolve()
        if resolved not in snapshots:
            raise ValueError('Unapproved dataset or private-sidecar access denied')
        return snapshots[resolved]
    return read_bytes


def _derive(loaded):
    if loaded.train.duplicated([data.USER, data.ITEM]).any():
        raise ValueError('Duplicate training ownership edges')
    binary = data.matrix_from_train(loaded.train, loaded.users, loaded.items)
    lengths = np.diff(binary.indptr).astype(np.int64)
    # Only validation user presence enters selection. Items/times serve loader integrity only.
    warm = np.asarray(loaded.users.isin(loaded.valid[data.USER].unique()), dtype=bool)
    mapping = {'order': 'first_occurrence_in_training',
               'users_sha256': _hash('\n'.join(map(str, loaded.users)).encode()),
               'items_sha256': _hash('\n'.join(map(str, loaded.items)).encode())}
    cohort = {'count': int(warm.sum()),
              'index_definition': 'zero_based_ascending_training_row_among_warm_validation_users',
              'sha256': _hash(json.dumps(list(map(str, loaded.users[warm])), separators=(',', ':')).encode())}
    counts = {'train_users': len(loaded.users), 'train_items': len(loaded.items),
              'train_interactions': len(loaded.train), 'valid_users': int(loaded.valid[data.USER].nunique()),
              'valid_interactions': len(loaded.valid)}
    if binary.nnz != len(loaded.train) or int(lengths.sum()) != binary.nnz:
        raise ValueError('Ownership edge counts disagree')
    return lengths, warm, mapping, cohort, counts


def prepare_demo_selection(configuration, *, authorization_path=None, authorization_sha256=None):
    """Explicit G3b-only entry point. No default authorization, dry-run or CLI.

    Authorization must be separately reviewed and its raw SHA-256 supplied out of
    band. A Boolean or run ID alone cannot authorize data access. One exclusive
    private attempt marker prevents concurrent execution and retry after failure.
    Exceptions and receipts never include selected rows or user identifiers.
    """
    if authorization_path is None or not re.fullmatch('[a-f0-9]{64}', str(authorization_sha256)):
        raise ValueError('Explicit independently pinned G3b authorization is required')
    root, source = _source_state()
    if source['dirty'] is not False or not re.fullmatch('[a-f0-9]{40}', str(source['head'])):
        raise ValueError('G3 requires a clean, identified reviewed HEAD')
    if (not isinstance(configuration, dict) or set(configuration) != {'data_dir', 'output'}
            or configuration['output'] != OUTPUT or not isinstance(configuration['data_dir'], str)):
        raise ValueError('G3 configuration or fixed output differs')
    configuration = copy.deepcopy(configuration)
    output = _private_path(root, root/OUTPUT)
    auth_path = _private_path(root, Path(authorization_path).resolve())
    if auth_path != (root/AUTHORIZATION).resolve():
        raise ValueError('Only the fixed G3b authorization file may be read')
    directory = resolve_data_dir(configuration['data_dir'], root)
    _not_cloud(directory)
    config_hash = _hash(json_bytes(configuration))
    expected = _reference_identity(root)

    def recheck():
        raw = auth_path.read_bytes()
        if _hash(raw) != authorization_sha256:
            raise ValueError('Authorization raw SHA-256 mismatch')
        authorization = json.loads(raw)
        if (type(authorization.get('schema_version')) is not int or authorization['schema_version'] != 1
                or authorization.get('purpose') != 'demo_selection_only'
                or authorization.get('execution_authorized') is not True
                or authorization.get('source') != source or authorization.get('expected') != expected
                or authorization.get('configuration_sha256') != config_hash
                or authorization.get('data_directory') != str(directory)
                or authorization.get('output') != OUTPUT
                or authorization.get('storage') != {'repository_directory': str(root),
                                                     'cloud_sync_confirmed_absent': True}
                or _source_state() != (root, source) or _reference_identity(root) != expected):
            raise ValueError('G3 source/configuration/input/cohort authorization mismatch')
        _private_path(root, output)
        if output.exists():
            raise FileExistsError('Private selection output already exists')
    recheck()
    # Immutable attempt evidence is private, not an approval token or a success record.
    attempt = output.with_name('selection.g3b_attempt.json')
    attempt.parent.mkdir(parents=True, exist_ok=True)
    write_json(attempt, {'purpose': 'demo_selection_only', 'status': 'attempt_started',
        'authorization_sha256': authorization_sha256, 'configuration_sha256': config_hash}, exclusive=True)
    try:
        read_bytes = _read_verified_inputs(directory, expected['input_files'])
        recheck()
        if tuple(name for split in ('train', 'valid') for name in data.SPLIT_FILES[split]) != INPUTS:
            raise ValueError('Canonical input paths changed')
        loaded = data.load_validation(directory, _read_bytes=read_bytes)
        lengths, warm, mapping, cohort, counts = _derive(loaded)
        if mapping != expected['mapping'] or cohort != expected['cohort'] or counts != expected['data']:
            raise ValueError('Actual training mapping, population or warm cohort differs')
        input_hashes = {'history_lengths': _hash(json_bytes(lengths.tolist())),
                        'warm_mask': _hash(json_bytes(warm.tolist()))}
        selection = demo.select_demo_users(lengths, warm)
        if selection['input_sha256'] != input_hashes:
            raise ValueError('G1 input fingerprints disagree with derived arrays')
        recheck()
        provenance = {'input_files': expected['input_files'], 'source_sha256': source['source_sha256'],
            'configuration': configuration, 'mapping': mapping, 'cohort': cohort,
            'code_revision': {'head': source['head'], 'dirty': False}, 'environment': source['environment'],
            'g1_source': source['g1_source'], 'authority': expected['authority'],
            'authorization_sha256': authorization_sha256, 'selection_input_sha256': input_hashes}
        result_hash = demo.save_demo_selection(lengths, warm, output, provenance=provenance)
        record = json.loads(output.read_bytes())
        stored_hash = record.pop('selection_sha256')
        if (stored_hash != result_hash or _hash(json_bytes(record)) != result_hash
                or record['selection'] != selection or record['provenance'] != provenance
                or record['configuration_sha256'] != config_hash):
            raise ValueError('Private selection record failed verification')
        return {'status': 'completed', 'selection_sha256': result_hash, 'file_sha256': sha256(output)}
    except Exception:
        # Preserve the attempt/any incomplete artifact; never retry or expose raw IDs.
        raise ValueError('G3 preparation failed; private attempt preserved for review') from None
