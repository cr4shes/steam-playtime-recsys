"""Instrument actual dataset opens and exercise the existing benchmark guard."""
import json
from pathlib import Path

import pytest

from gamerel import benchmark, data, validation

FIX = Path(__file__).parent/'fixtures'


def config():
    return {'data_dir': str(FIX.resolve()), 'runs': [{
        'id': 'training_toy', 'model': 'ials', 'weight': 'W0', 'factors': 2,
        'regularization': 1., 'beta': 20., 'iterations': 2, 'seed': 0,
        'confidence_calibration': 'mean_observed'}]}


def test_training_loader_opens_only_training_files(monkeypatch):
    original = Path.open; opened = []
    def observed(path, *args, **kwargs):
        if path.name.endswith(('_game.txt', '_time.txt')):
            opened.append(path.name)
            assert path.name in ('train_game.txt', 'train_time.txt')
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', observed)
    loaded = data.load_training(FIX)
    assert opened == ['train_game.txt', 'train_time.txt']
    assert len(loaded.train) == 6 and len(loaded.users) == 3 and len(loaded.items) == 5
    assert not hasattr(loaded, 'valid')


def test_actual_training_worker_never_opens_validation_or_calls_evaluator(tmp_path, monkeypatch):
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    output = tmp_path/'profile.json'; opened = []; original = Path.open
    def observed(path, *args, **kwargs):
        if path.name.endswith(('_game.txt', '_time.txt')):
            opened.append(path.name)
            assert path.name in ('train_game.txt', 'train_time.txt')
        return original(path, *args, **kwargs)
    def forbidden(*args, **kwargs):raise AssertionError('Validation/evaluation access')
    monkeypatch.setattr(Path, 'open', observed)
    monkeypatch.setattr(validation, 'load_validation', forbidden)
    monkeypatch.setattr(validation, 'evaluate', forbidden)
    monkeypatch.setattr('gamerel.evaluation.evaluate', forbidden)
    monkeypatch.setattr('gamerel.ials.ImplicitALS.predict_users', forbidden)
    monkeypatch.setattr(benchmark, '_await_training_guard', lambda *args: {'tested_channel': True}, raising=False)
    monkeypatch.setattr(benchmark, 'memory_snapshot', lambda *args: {'peak_working_set_bytes': 1, 'peak_pagefile_usage_bytes': 1})
    benchmark.worker(cfg, output, training_only=True)
    result = json.loads(output.read_text())
    assert set(opened) == {'train_game.txt', 'train_time.txt'}
    assert len(result['input_files']) == 2
    assert result['training_only'] and result['evaluation_performed'] is False
    assert result['benchmark']['prediction_batches'] == 0
    assert 'metrics' not in result['runs'][0]
    assert len(result['runs'][0]['ials_diagnostics']['objective_history']) == 3


def test_training_worker_requires_a_live_guard_channel_before_loading(tmp_path, monkeypatch):
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    def forbidden(*args, **kwargs):raise AssertionError('Guard must precede data access')
    monkeypatch.setattr(data, 'load_training', forbidden, raising=False)
    with pytest.raises(ValueError, match='guard'):
        benchmark.worker(cfg, tmp_path/'output.json', training_only=True)


def test_training_preflight_refusal_is_saved_without_starting_worker(tmp_path, monkeypatch):
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    output = tmp_path/'refused.json'
    monkeypatch.setattr(benchmark, 'available_memory', lambda: {'available_physical_bytes': 2*1024**3})
    original = benchmark.subprocess.Popen
    def forbidden(command, *args, **kwargs):
        assert '--worker' not in command, 'Unsafe worker launch'
        return original(command, *args, **kwargs)
    monkeypatch.setattr(benchmark.subprocess, 'Popen', forbidden)
    with pytest.raises(SystemExit):
        benchmark.main(['--training-only', '--config', str(cfg), '--output', str(output)])
    result = json.loads(output.read_text())
    assert result['benchmark']['resource_gate']['failure_reason'] == 'available_ram_preflight'
    assert result['training_only'] and result['evaluation_performed'] is False


@pytest.mark.parametrize('limits', [('--timeout-seconds', '121'), ('--memory-limit-mib', '1793')])
def test_training_profile_cannot_relax_established_limits(tmp_path, limits):
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    with pytest.raises(ValueError):
        benchmark.main(['--training-only', '--config', str(cfg), '--output', str(tmp_path/'out.json'), *limits])


def test_training_profile_rejects_evaluation_configuration_and_undeclared_settings(tmp_path):
    for value in ({**config(), 'evaluation': {'k_values': [20]}}, config()):
        if 'evaluation' not in value:del value['runs'][0]['seed']
        cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(value))
        with pytest.raises(ValueError):
            benchmark.main(['--training-only', '--config', str(cfg), '--output', str(tmp_path/'out.json')])


def test_guard_acknowledgment_is_bound_to_worker_and_configuration(tmp_path):
    import os
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    pid = tmp_path/'worker.pid'
    pid.with_suffix('.guard.json').write_text(json.dumps({
        'worker_pid': os.getpid(), 'supervisor_pid': 1, 'config_sha256': 'wrong',
        'timeout_seconds': 120, 'memory_ceiling_bytes': 1792*1024**2}))
    with pytest.raises(ValueError, match='guard'):
        benchmark._await_training_guard(pid, cfg)


@pytest.mark.parametrize('reason', ['timeout', 'memory_ceiling'])
def test_training_resource_breach_terminates_worker_without_activating_it(tmp_path, monkeypatch, reason):
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    output = tmp_path/'failure.json'; terminated = []; channels = []
    original = benchmark.subprocess.Popen
    class LiveProcess:
        returncode = None
        def __init__(self, command):
            pid = Path(command[command.index('--pid-file')+1]); pid.write_text('123')
            channels.append(pid.with_suffix('.guard.json'))
        def poll(self):return self.returncode
        def kill(self):self.returncode = -1
        def wait(self):return self.returncode
    def process(command, *args, **kwargs):
        if '--worker' not in command:return original(command, *args, **kwargs)
        assert '--training-only' in command
        assert all(kwargs['env'][key]=='1' for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'))
        return LiveProcess(command)
    monkeypatch.setattr(benchmark.subprocess, 'Popen', process)
    monkeypatch.setattr(benchmark, 'available_memory', lambda: {'available_physical_bytes': 4*1024**3})
    monkeypatch.setattr(benchmark, 'terminate_worker', lambda pid: terminated.append(pid))
    monkeypatch.setattr(benchmark.time, 'sleep', lambda seconds: None)
    ticks = iter(range(20)); monkeypatch.setattr(benchmark.time, 'perf_counter', lambda: next(ticks))
    monkeypatch.setattr(benchmark, 'memory_snapshot', lambda pid: {'private_bytes': 1,
        'peak_pagefile_usage_bytes': 1792*1024**2+1 if reason=='memory_ceiling' else 1,
        'peak_working_set_bytes': 1})
    with pytest.raises(SystemExit):
        benchmark.main(['--training-only', '--config', str(cfg), '--output', str(output),
                        '--timeout-seconds', '.5' if reason=='timeout' else '120'])
    gate = json.loads(output.read_text())['benchmark']['resource_gate']
    assert gate['failure_reason']==reason and not gate['passed']
    assert terminated==[123] and all(not p.exists() for p in channels)
