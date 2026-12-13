"""Instrument actual dataset opens and exercise the existing benchmark guard."""
import json
import os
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
    ticket = approval(cfg); ticket['config_sha256'] = 'wrong'
    pid.with_suffix('.guard.json').write_text(json.dumps(ticket))
    with pytest.raises(ValueError, match='guard'):
        benchmark._await_training_guard(pid, cfg, supervisor_pid=os.getpid()+1)


@pytest.mark.parametrize('reason', ['timeout', 'memory_ceiling', 'private_memory'])
def test_training_resource_breach_terminates_worker_without_activating_it(tmp_path, monkeypatch, reason):
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    output = tmp_path/'failure.json'; terminated = []; channels = []; observed_while_live = []
    original = benchmark.subprocess.Popen
    class LiveProcess:
        returncode = None
        def __init__(self, command):
            pid = Path(command[command.index('--pid-file')+1]); pid.write_text('123')
            channels.append(pid.with_suffix('.guard.json'))
        def poll(self):return self.returncode
        def kill(self):
            observed_while_live.extend((p.parent.is_dir(), p.exists()) for p in channels)
            self.returncode = -1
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
    monkeypatch.setattr(benchmark, 'memory_snapshot', lambda pid: {
        'private_bytes': 1792*1024**2+1 if reason=='private_memory' else 1,
        'peak_pagefile_usage_bytes': 1792*1024**2+1 if reason=='memory_ceiling' else 1,
        'peak_working_set_bytes': 1})
    with pytest.raises(SystemExit):
        benchmark.main(['--training-only', '--config', str(cfg), '--output', str(output),
                        '--timeout-seconds', '.5' if reason=='timeout' else '120'])
    gate = json.loads(output.read_text())['benchmark']['resource_gate']
    assert gate['failure_reason']==('memory_ceiling' if reason=='private_memory' else reason) and not gate['passed']
    assert terminated==[123]
    assert observed_while_live==[(True, False)]  # before TemporaryDirectory cleanup


def approval(config_path):
    import os
    return {'worker_pid': os.getpid(), 'supervisor_pid': os.getpid()+1,
            'config_sha256': validation.sha256(config_path), 'timeout_seconds': 120,
            'memory_ceiling_bytes': 1792*1024**2, 'purpose': 'training_only',
            'resource_preflight': {'passed': True, 'available_physical_bytes': 4*1024**3,
                                   'memory_ceiling_bytes': 1792*1024**2}}


@pytest.mark.parametrize('field,value', [
    ('worker_pid', -1), ('worker_pid', os.getpid()+1), ('config_sha256', '0'*64),
    ('supervisor_pid', None), ('supervisor_pid', 0), ('supervisor_pid', True),
    ('timeout_seconds', 121), ('timeout_seconds', True), ('timeout_seconds', '120'),
    ('memory_ceiling_bytes', 1792*1024**2+1), ('memory_ceiling_bytes', float('nan')),
])
def test_invalid_approval_fails_before_supervisor_or_data_access(tmp_path, monkeypatch, field, value):
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    pid = tmp_path/'worker.pid'; ticket = approval(cfg); ticket[field] = value
    pid.with_suffix('.guard.json').write_text(json.dumps(ticket))
    def forbidden(*args, **kwargs):raise AssertionError('Invalid approval must fail before liveness/data access')
    monkeypatch.setattr(benchmark, 'memory_snapshot', forbidden)
    monkeypatch.setattr(data, 'load_training', forbidden)
    with pytest.raises(ValueError, match='guard'):
        benchmark.worker(cfg, tmp_path/'out.json', pid, training_only=True, supervisor_pid=os.getpid()+1)


def test_supervisor_cannot_be_the_worker(tmp_path, monkeypatch):
    import os
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    pid = tmp_path/'worker.pid'; ticket = approval(cfg); ticket['supervisor_pid'] = os.getpid()
    pid.with_suffix('.guard.json').write_text(json.dumps(ticket))
    def forbidden(*args, **kwargs):raise AssertionError('Self-supervision is invalid')
    monkeypatch.setattr(benchmark, 'memory_snapshot', forbidden)
    with pytest.raises(ValueError, match='guard'):
        benchmark._await_training_guard(pid, cfg, supervisor_pid=os.getpid()+1)


def test_terminated_supervisor_fails_closed_before_training(tmp_path, monkeypatch):
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    pid = tmp_path/'worker.pid'; ticket = approval(cfg)
    pid.with_suffix('.guard.json').write_text(json.dumps(ticket))
    queried = []
    def exited(value):
        queried.append(value); raise OSError('Supervisor has terminated')
    def forbidden(*args, **kwargs):raise AssertionError('Dead supervisor must not train')
    monkeypatch.setattr(benchmark, 'memory_snapshot', exited)
    monkeypatch.setattr(data, 'load_training', forbidden)
    with pytest.raises(ValueError, match='guard'):
        benchmark.worker(cfg, tmp_path/'out.json', pid, training_only=True, supervisor_pid=os.getpid()+1)
    assert queried == [ticket['supervisor_pid']]


@pytest.mark.parametrize('payload', [None, b'{broken', b'null', b'[]', b'{}', b'\xff'])
def test_missing_or_malformed_approval_never_trains_or_waits_in_real_time(tmp_path, monkeypatch, payload):
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    pid = tmp_path/'worker.pid'
    if payload is not None:pid.with_suffix('.guard.json').write_bytes(payload)
    ticks = iter([0., .1, 11.]); monkeypatch.setattr(benchmark.time, 'perf_counter', lambda: next(ticks))
    monkeypatch.setattr(benchmark.time, 'sleep', lambda seconds: None)
    def forbidden(*args, **kwargs):raise AssertionError('No approval may authorize data access')
    monkeypatch.setattr(data, 'load_training', forbidden)
    with pytest.raises(ValueError, match='guard'):
        benchmark.worker(cfg, tmp_path/'out.json', pid, training_only=True, supervisor_pid=os.getpid()+1)


def test_handshake_timeout_is_fail_closed_with_a_deterministic_clock(tmp_path, monkeypatch):
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    ticks = iter([0., 11.]); monkeypatch.setattr(benchmark.time, 'perf_counter', lambda: next(ticks))
    def forbidden(*args, **kwargs):raise AssertionError('No costly sleep is needed')
    monkeypatch.setattr(benchmark.time, 'sleep', forbidden)
    with pytest.raises(ValueError, match='guard'):
        benchmark._await_training_guard(tmp_path/'worker.pid', cfg, supervisor_pid=os.getpid()+1)


def test_complete_approval_checks_live_supervisor_and_returns_ticket(tmp_path, monkeypatch):
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    pid = tmp_path/'worker.pid'; ticket = approval(cfg)
    pid.with_suffix('.guard.json').write_text(json.dumps(ticket))
    queried = []
    monkeypatch.setattr(benchmark, 'memory_snapshot', lambda value: queried.append(value) or {})
    assert benchmark._await_training_guard(pid, cfg, supervisor_pid=os.getpid()+1) == ticket
    assert queried == [ticket['supervisor_pid']]


def test_partial_approval_write_can_complete_before_deadline(tmp_path, monkeypatch):
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    pid = tmp_path/'worker.pid'; activation = pid.with_suffix('.guard.json')
    activation.write_text('{'); ticket = approval(cfg)
    original = Path.read_text; reads = iter(['{', json.dumps(ticket)])
    def controlled(path, *args, **kwargs):
        return next(reads) if path == activation else original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'read_text', controlled)
    ticks = iter([0., .1, .2]); monkeypatch.setattr(benchmark.time, 'perf_counter', lambda: next(ticks))
    sleeps = []; monkeypatch.setattr(benchmark.time, 'sleep', sleeps.append)
    monkeypatch.setattr(benchmark, 'memory_snapshot', lambda pid: {})
    assert benchmark._await_training_guard(pid, cfg, supervisor_pid=os.getpid()+1) == ticket
    assert sleeps == [.01]


def test_worker_nonzero_exit_is_recorded_as_failure_after_handshake(tmp_path, monkeypatch):
    cfg = tmp_path/'config.json'; cfg.write_text(json.dumps(config()))
    output = tmp_path/'failed.json'; original = benchmark.subprocess.Popen
    class FailedWorker:
        returncode = None
        def __init__(self, command):
            Path(command[command.index('--pid-file')+1]).write_text('123')
            self.polled = False
        def poll(self):
            if not self.polled:self.polled = True; return None
            self.returncode = 7; return 7
        def wait(self):return 7
    def process(command, *args, **kwargs):
        return FailedWorker(command) if '--worker' in command else original(command, *args, **kwargs)
    monkeypatch.setattr(benchmark.subprocess, 'Popen', process)
    monkeypatch.setattr(benchmark, 'available_memory', lambda: {'available_physical_bytes': 4*1024**3})
    monkeypatch.setattr(benchmark, 'memory_snapshot', lambda pid: {
        'private_bytes': 1, 'peak_pagefile_usage_bytes': 1, 'peak_working_set_bytes': 1})
    monkeypatch.setattr(benchmark.time, 'sleep', lambda seconds: None)
    with pytest.raises(SystemExit):
        benchmark.main(['--training-only', '--config', str(cfg), '--output', str(output)])
    result = json.loads(output.read_text()); gate = result['benchmark']['resource_gate']
    assert result['status']=='benchmark_failed'
    assert gate['failure_reason']=='worker_failed' and gate['worker_exit_code']==7 and not gate['passed']
