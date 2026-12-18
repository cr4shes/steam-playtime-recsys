import json
from pathlib import Path

import numpy as np
import pytest

from gamerel.validation import run_validation, save_validation_result
from gamerel.turbocf import TurboCF

FIX = Path(__file__).parent / 'fixtures'


def config():
    return {'data_dir': str(FIX.resolve()),
            'evaluation': {'k_values': [10, 20], 'batch_size': 1,
                           'save_per_user': True, 'item_groups': True},
            'runs': [{'id': f'f{f}', 'model': 'turbocf', 'weight': 'W3', 'filter_order': f}
                     for f in (1, 2, 3)]}


def test_cache_reuses_one_training_graph_without_changing_filter_outputs(monkeypatch):
    calls = []
    original = TurboCF.build_graph

    def observed(self, matrix):
        calls.append((self.alpha, self.power))
        return original(self, matrix)

    monkeypatch.setattr(TurboCF, 'build_graph', observed)
    result = run_validation(config())
    assert len(calls) == 1
    assert [r['cache']['graph_reused'] for r in result['runs']] == [False, True, True]
    assert result['runs'][2]['cache']['polynomial_square_reused']
    for row in result['runs']:
        single = config(); single['runs'] = [row['configuration']['requested']]
        independent = run_validation(single)
        assert row['metrics'] == independent['runs'][0]['metrics']
        assert row['user_metrics'] == independent['runs'][0]['user_metrics']


def test_cache_invalidates_when_graph_parameters_change(monkeypatch):
    calls = []
    original = TurboCF.build_graph

    def observed(self, matrix):
        calls.append(1); return original(self, matrix)

    monkeypatch.setattr(TurboCF, 'build_graph', observed)
    cfg = config();cfg['runs'][1]['alpha'] = 0.6;cfg['runs'][2]['power'] = 0.7
    run_validation(cfg)
    assert len(calls) == 3


def test_sidecars_are_self_describing_aligned_and_contain_no_user_identifiers(tmp_path):
    result = run_validation(config())
    output = tmp_path / 'result.json'
    save_validation_result(result, output)
    saved = json.loads(output.read_text())
    if (Path(__file__).resolve().parents[1]/'.git').exists():
        assert saved['code_revision']['head']
    else:
        assert saved['code_revision']['head'] is None
        assert saved['code_revision']['source_hashes_are_authoritative']
    cohorts = []
    for row in saved['runs']:
        payload = json.loads((output.parent / row['per_user_artifact']['file']).read_text())
        assert payload['user_count'] == row['metrics']['evaluated_users']
        assert len(payload['input_files']) == 4
        assert payload['configuration']['weight'] == 'W3'
        assert payload['policy']['cold_user_policy'] == 'exclude_and_report'
        assert np.mean(payload['values']['ndcg@20']) == row['metrics']['ndcg@20']
        assert np.mean(payload['values']['recall@20']) == row['metrics']['recall@20']
        assert all(key not in json.dumps(payload) for key in ('"u1"', '"u2"', '"u3"'))
        cohorts.append(payload['cohort'])
    assert cohorts[0] == cohorts[1] == cohorts[2]
    with pytest.raises(FileExistsError):
        save_validation_result(result, output)


def test_run_ids_cannot_escape_output_directory():
    cfg = config();cfg['runs'][0]['id'] = '../outside'
    with pytest.raises(ValueError):
        run_validation(cfg)


@pytest.mark.parametrize('identifiers', [('Run', 'run'), ('CON', 'valid'), ('NUL', 'valid')])
def test_windows_filename_collisions_and_device_names_rejected(identifiers):
    cfg = config(); cfg['runs'] = cfg['runs'][:2]
    cfg['runs'][0]['id'], cfg['runs'][1]['id'] = identifiers
    with pytest.raises(ValueError):
        run_validation(cfg)


def test_saving_does_not_mutate_in_memory_user_values(tmp_path):
    result = run_validation(config())
    save_validation_result(result, tmp_path / 'result.json')
    assert all('user_metrics' in row for row in result['runs'])


def test_positive_weight_support_is_reported_separately_from_w1():
    cfg = config();cfg['runs'] = [{'id': 'original', 'model': 'turbocf', 'weight': 'W1'},
                                  {'id': 'floor', 'model': 'turbocf', 'weight': 'W1_EPS', 'w1_floor': 0.05}]
    result = run_validation(cfg)
    a, b = result['runs']
    assert a['weight_support']['zero_duration_zero_weights'] > 0
    assert b['weight_support']['graph_interactions'] == result['data']['train_interactions']
    assert b['weight_support']['zero_duration_zero_weights'] == 0
