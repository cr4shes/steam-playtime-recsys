import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest

from gamerel.paths import DATA_DIR_REFERENCE
from gamerel.privacy import scan_public_files
from gamerel.validation import save_validation_result


ROOT = Path(__file__).resolve().parents[1]
ABSOLUTE = [str(PureWindowsPath('X:', '/', 'synthetic', 'dataset')),
            str(PurePosixPath('/') / 'synthetic' / 'dataset')]
RUNS = [f'results/day3_primary_comparison_1792mib_runs/{w}_grid{i:03d}.json'
        for i, w in enumerate(w for w in ('W0', 'W1', 'W2', 'W3') for _ in range(3))]
RUNS += [f'results/day3_primary_comparison_2048mib_runs/W0_grid{i:03d}.json' for i in range(2)]


@pytest.mark.parametrize('value', ABSOLUTE)
def test_historical_nested_json_paths_are_not_grandfathered(tmp_path, value):
    path = Path('old.json')
    (tmp_path/path).write_text(json.dumps({'records': [{'configuration': {'data_dir': value}}]}))
    findings = scan_public_files(tmp_path, [path], historical_paths={path})
    assert findings == [{'file': 'old.json', 'json_path': '$.records[0].configuration.data_dir',
                         'kind': 'absolute_local_path'}]
    assert value not in str(findings)


@pytest.mark.parametrize('value', ABSOLUTE)
def test_historical_text_paths_are_detected_without_echoing_them(tmp_path, value):
    path = Path('old.md'); (tmp_path/path).write_text('Dataset: `' + value + '`\n')
    findings = scan_public_files(tmp_path, [path], historical_paths={path})
    assert findings == [{'file': 'old.md', 'line': 1, 'kind': 'absolute_local_path'}]
    assert value not in str(findings)


@pytest.mark.parametrize('value', ['data/raw/cpgrec_steam', '../data/raw/cpgrec_steam',
                                  DATA_DIR_REFERENCE, DATA_DIR_REFERENCE + '/train'])
def test_relative_paths_and_environment_references_are_allowed_in_old_json_and_text(tmp_path, value):
    (tmp_path/'old.json').write_text(json.dumps({'nested': {'data_dir': value}}))
    (tmp_path/'old.md').write_text('Dataset: `' + value + '`\n')
    paths = [Path('old.json'), Path('old.md')]
    assert scan_public_files(tmp_path, paths, historical_paths=set(paths)) == []


@pytest.mark.parametrize('value', ABSOLUTE)
def test_future_serialization_is_portable_when_scanned_as_historical(tmp_path, value):
    result = {'requested_configuration': {'data_dir': value, 'runs': [{'id': 'x', 'weight': 'W0'}]},
              'configuration_sha256': 'local', 'created_utc': '2026-01-01T00:00:00Z',
              'runs': [{'id': 'x', 'metrics': {'ndcg@20': .5}, 'permutation_seed': 2}]}
    path = Path('result.json'); save_validation_result(result, tmp_path/path)
    saved = json.loads((tmp_path/path).read_text())
    assert saved['requested_configuration']['data_dir'] == DATA_DIR_REFERENCE
    assert saved['created_utc'] == result['created_utc'] and saved['runs'] == result['runs']
    assert scan_public_files(tmp_path, [path], historical_paths={path}) == []


def test_user_metric_payload_cannot_hide_in_a_public_result_filename(tmp_path):
    path = Path('public.json')
    (tmp_path/path).write_text(json.dumps({'values': {'evaluation_index': [0], 'ndcg@20': [.5]}}))
    assert scan_public_files(tmp_path, [path], historical_paths={path}) == [
        {'file': 'public.json', 'kind': 'private_user_metrics'}]


def test_text_scan_distinguishes_math_and_path_operators_from_absolute_paths(tmp_path):
    path = Path('formula.md')
    text = 'q=(1-epsilon)/2; folder=Path(base)/value; '
    text += 'LaTeX: ' + chr(92)*2 + 'mathrm' + chr(92)*2 + '{x}'
    (tmp_path/path).write_text(text)
    assert scan_public_files(tmp_path, [path], historical_paths={path}) == []


@pytest.mark.parametrize('name', RUNS)
def test_all_corrected_day3_records_remain_portable_and_scientifically_unchanged(name):
    record = json.loads((ROOT/name).read_text())
    assert record['requested_configuration']['data_dir'] == 'data/raw/cpgrec_steam'
    assert record['requested_configuration_path_base'] == 'repository_root'
    expected = hashlib.sha256(json.dumps(record['requested_configuration'], sort_keys=True).encode()).hexdigest()
    assert record['configuration_sha256'] == expected
    manifest = json.loads((ROOT/'results/path_metadata_maintenance_2026_12_06.json').read_text())
    proof = next(r for r in manifest['corrected_records'] if r['file'] == name)
    del record['requested_configuration']['data_dir']
    del record['configuration_sha256']; del record['requested_configuration_path_base']
    scientific = hashlib.sha256(json.dumps(record, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    assert scientific == proof['preserved_payload_sha256']


def test_maintenance_manifest_tracks_final_public_hashes_and_portable_private_references():
    manifest = json.loads((ROOT/'results/path_metadata_maintenance_2026_12_06.json').read_text())
    assert len(manifest['corrected_records']) == 14
    assert len(manifest['dependent_records']) == 6
    for row in manifest['corrected_records'] + manifest['dependent_records']:
        assert hashlib.sha256((ROOT/row['file']).read_bytes()).hexdigest() == row['new_sha256']
    for row in manifest['private_artifact_relocations']:
        assert row['file'].startswith('results/private/historical_day2/')
        assert not (ROOT/row['original_file']).exists()
