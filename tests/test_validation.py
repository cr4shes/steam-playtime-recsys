import json
import subprocess
import sys
from pathlib import Path

import pytest

from gamerel.validation import run_validation

FIXTURES = Path(__file__).parent / 'fixtures'


def configuration():
    return {'data_dir': str(FIXTURES.resolve()),
            'evaluation': {'k_values': [10, 20], 'batch_size': 2},
            'runs': [{'id': 'pop', 'model': 'mostpopular', 'weight': 'W0'},
                     {'id': 'knn', 'model': 'itemknn', 'weight': 'W3', 'n_neighbors': 2}]}


def test_runner_records_effective_config_hashes_and_no_test_access(monkeypatch):
    import gamerel.data as data
    original = data.read_split
    accessed = []

    def guarded(folder, split):
        accessed.append(split)
        assert split in ('train', 'valid')
        return original(folder, split)

    monkeypatch.setattr(data, 'read_split', guarded)
    result = run_validation(configuration())
    assert accessed == ['train', 'valid']
    assert len(result['input_files']) == 4
    assert all(len(row['sha256']) == 64 for row in result['input_files'])
    assert result['evaluation']['candidate_catalog'] == 'all_training_items'
    assert result['evaluation']['seen_mask'] == 'independent_binary_training_ownership'
    assert result['runs'][1]['configuration']['shrink'] == 10
    assert result['runs'][1]['configuration']['c_minutes'] == 60
    assert result['runs'][1]['configuration']['lambda'] == 15
    assert result['runs'][1]['configuration']['epsilon'] == 0.05
    assert result['runs'][1]['timings_seconds']['evaluate'] >= 0
    assert result['source_sha256']


@pytest.mark.parametrize('bad', [{'eval_split': 'test'}, {'surprise': True}])
def test_unknown_or_test_configuration_is_rejected(bad):
    config = configuration(); config.update(bad)
    with pytest.raises(ValueError):
        run_validation(config)


def test_installed_cli_runs_outside_checkout_without_import_workarounds(tmp_path):
    config = tmp_path / 'config.json'; output = tmp_path / 'result.json'
    config.write_text(json.dumps(configuration()), encoding='utf-8')
    completed = subprocess.run([sys.executable, '-I', '-B', '-m', 'gamerel.validation',
                                '--config', str(config), '--output', str(output)],
                               cwd=tmp_path, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    result = json.loads(output.read_text(encoding='utf-8'))
    assert len(result['runs']) == 2
    assert result['runs'][0]['metrics']['evaluated_users'] > 0
