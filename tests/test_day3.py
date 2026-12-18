import json
from pathlib import Path

import pytest

from gamerel.validation import run_validation, save_validation_result
from gamerel.sweep import execute_bounded

FIX = Path(__file__).parent / 'fixtures'


def config():
    return {'data_dir': str(FIX.resolve()),
            'evaluation': {'k_values': [10, 20], 'batch_size': 2, 'save_per_user': True},
            'runs': [{'id': 'private_run', 'model': 'turbocf', 'weight': 'W3'}]}


def test_sidecar_can_be_written_outside_git_with_reproducible_reference(tmp_path):
    result = run_validation(config());output = tmp_path / 'public/result.json'; private = tmp_path / 'private'
    save_validation_result(result, output, private_dir=private)
    saved = json.loads(output.read_text());artifact = saved['runs'][0]['per_user_artifact']
    assert artifact['storage'] == 'external_private'
    target = (output.parent / artifact['file']).resolve()
    assert target.is_relative_to(private.resolve())
    payload = json.loads(target.read_text())
    assert payload['cohort'] == artifact['cohort']
    assert payload['values']['evaluation_index'] == [0, 1]


def test_sidecar_destination_inside_git_is_rejected(tmp_path):
    result = run_validation(config())
    repo = Path(__file__).resolve().parents[1]
    with pytest.raises(ValueError, match='outside'):
        save_validation_result(result, tmp_path / 'result.json', private_dir=repo / 'results/new_users')


def test_git_result_requires_external_private_destination():
    result = run_validation(config());repo = Path(__file__).resolve().parents[1]
    with pytest.raises(ValueError, match='private'):
        save_validation_result(result, repo / 'outputs/nonexistent_day3_result.json')


def test_bounded_sweep_records_failure_and_stops_without_second_run(tmp_path, monkeypatch):
    import gamerel.sweep as sweep
    cfg = config();cfg['runs'].append({**cfg['runs'][0], 'id': 'not_started'})
    calls = []

    def fail(config_path, output, private_dir, timeout_seconds, memory_limit_mib):
        calls.append(1)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({'status': 'benchmark_failed', 'benchmark': {'resource_gate': {'passed': False, 'failure_reason': 'timeout'}}}))
        return 1

    monkeypatch.setattr(sweep, 'run_guarded', fail)
    with pytest.raises(RuntimeError, match='stopped'):
        execute_bounded(cfg, tmp_path/'summary.json', private_dir=tmp_path/'private', base_dir=tmp_path,
                        timeout_seconds=120, memory_limit_mib=4096)
    summary = json.loads((tmp_path/'summary.json').read_text())
    assert len(calls) == 1
    assert summary['status'] == 'failed'
    assert summary['completed_runs'] == 0
    assert summary['failed_run']['id'] == 'private_run'


def test_bounded_sweep_preserves_aligned_external_artifacts(tmp_path, monkeypatch):
    import gamerel.sweep as sweep
    from gamerel.validation import sha256
    cfg = config();cfg['runs'].append({**cfg['runs'][0], 'id': 'second', 'filter_order': 2})

    def succeed(config_path, output, private_dir, timeout_seconds, memory_limit_mib):
        single = json.loads(config_path.read_text())
        result = run_validation(single)
        result['benchmark'] = {'resource_gate': {'passed': True}}
        save_validation_result(result, output, private_dir=private_dir)
        return 0

    monkeypatch.setattr(sweep, 'run_guarded', succeed)
    output = tmp_path/'public/summary.json';private = tmp_path/'private'
    result = execute_bounded(cfg, output, private_dir=private, base_dir=tmp_path)
    assert result['status'] == 'complete' and result['completed_runs'] == 2
    for row in result['runs']:
        artifact = row['per_user_artifact']
        target = (output.parent/artifact['file']).resolve()
        assert target.is_relative_to(private) and sha256(target) == artifact['sha256']
        assert artifact['cohort'] == result['cohort']


def test_temporary_configuration_records_source_revision(tmp_path):
    from gamerel.validation import code_revision
    revision = code_revision(tmp_path)
    if (Path(__file__).resolve().parents[1]/'.git').exists():
        assert revision['head'] and len(revision['head']) == 40
    else:
        assert revision['head'] is None and revision['dirty'] is None
    assert revision['source_hashes_are_authoritative'] is True


def test_sweep_rejects_changed_evaluation_population_and_preserves_completed_run(tmp_path, monkeypatch):
    import gamerel.sweep as sweep
    cfg = config();cfg['runs'] += [{**cfg['runs'][0], 'id': name} for name in ('changed', 'never_started')]
    calls = []

    def inconsistent(config_path, output, private_dir, timeout_seconds, memory_limit_mib):
        calls.append(output.stem)
        result = run_validation(json.loads(config_path.read_text()))
        result['benchmark'] = {'resource_gate': {'passed': True}}
        if len(calls) == 2:
            result['data']['valid_users'] += 1
        save_validation_result(result, output, private_dir=private_dir)
        return 0

    monkeypatch.setattr(sweep, 'run_guarded', inconsistent)
    output = tmp_path/'summary.json'
    with pytest.raises(RuntimeError, match='stopped'):
        execute_bounded(cfg, output, private_dir=tmp_path/'private', base_dir=tmp_path)
    saved = json.loads(output.read_text())
    assert calls == ['private_run', 'changed']
    assert saved['status'] == 'failed' and saved['completed_runs'] == 1


@pytest.mark.parametrize('flag,value', [('--timeout-seconds', '0'), ('--timeout-seconds', 'nan'),
                                      ('--memory-limit-mib', '-1'), ('--memory-limit-mib', '4097')])
def test_invalid_budgets_rejected_before_process_launch(tmp_path, monkeypatch, flag, value):
    from gamerel import benchmark
    monkeypatch.setattr(benchmark.subprocess, 'Popen', lambda *a, **k: pytest.fail('process launched'))
    with pytest.raises(ValueError):
        benchmark.main(['--config', str(tmp_path/'unused.json'), '--output', str(tmp_path/'out.json'), flag, value])
