import json

import pytest

from gamerel import benchmark


def test_monitoring_error_still_records_failed_benchmark(tmp_path, monkeypatch):
    cfg = tmp_path / 'config.json'; cfg.write_text('{"runs": []}')
    output = tmp_path / 'failure.json'

    class FakeProcess:
        returncode = None

        def __init__(self, command, **kwargs):
            from pathlib import Path
            Path(command[command.index('--pid-file')+1]).write_text('123')

        def poll(self):
            return self.returncode

        def kill(self):
            self.returncode = -1

        def wait(self):
            return self.returncode

    monkeypatch.setattr(benchmark.subprocess, 'Popen', FakeProcess)
    monkeypatch.setattr(benchmark, 'available_memory', lambda: {'total_physical_bytes': 8*1024**3, 'available_physical_bytes': 4*1024**3})
    monkeypatch.setattr(benchmark, 'terminate_worker', lambda pid: None)
    monkeypatch.setattr('gamerel.validation.code_revision', lambda directory: {'head': None, 'dirty': None})
    monkeypatch.setattr(benchmark, 'memory_snapshot', lambda pid=None: (_ for _ in ()).throw(OSError('worker exited')))
    with pytest.raises(SystemExit):
        benchmark.main(['--config', str(cfg), '--output', str(output)])
    result = json.loads(output.read_text())
    assert result['status'] == 'benchmark_failed'
    assert result['benchmark']['resource_gate']['passed'] is False
    assert result['requested_configuration'] == {'runs': []}


def test_partial_worker_output_becomes_recorded_failure(tmp_path, monkeypatch):
    cfg = tmp_path / 'config.json'; cfg.write_text('{"runs": []}')
    output = tmp_path / 'failure.json'

    class PartialProcess:
        returncode = 0

        def __init__(self, command, **kwargs):
            output.write_text('{"unfinished":')

        def poll(self): return 0
        def wait(self): return 0

    monkeypatch.setattr(benchmark.subprocess, 'Popen', PartialProcess)
    monkeypatch.setattr(benchmark, 'available_memory', lambda: {'total_physical_bytes': 8*1024**3, 'available_physical_bytes': 4*1024**3})
    monkeypatch.setattr('gamerel.validation.code_revision', lambda directory: {'head': None, 'dirty': None})
    with pytest.raises(SystemExit):
        benchmark.main(['--config', str(cfg), '--output', str(output)])
    result = json.loads(output.read_text())
    assert result['status'] == 'benchmark_failed'
    assert result['benchmark']['resource_gate']['failure_reason'] == 'incomplete_worker_output'
    assert output.with_suffix('.json.partial').read_text() == '{"unfinished":'


@pytest.mark.parametrize('reason', ['timeout', 'memory_ceiling'])
def test_resource_breach_terminates_worker_and_records_failure(tmp_path, monkeypatch, reason):
    cfg = tmp_path/'config.json';cfg.write_text('{"runs": []}')
    output = tmp_path/'failure.json';terminated = []

    class LiveProcess:
        returncode = None
        def __init__(self, command, **kwargs):
            from pathlib import Path
            Path(command[command.index('--pid-file')+1]).write_text('123')
        def poll(self): return self.returncode
        def kill(self): self.returncode = -1
        def wait(self): return self.returncode

    monkeypatch.setattr(benchmark.subprocess, 'Popen', LiveProcess)
    monkeypatch.setattr('gamerel.validation.code_revision', lambda directory: {'head': None, 'dirty': None})
    monkeypatch.setattr(benchmark, 'available_memory', lambda: {'available_physical_bytes': 4*1024**3})
    monkeypatch.setattr(benchmark, 'terminate_worker', lambda pid: terminated.append(pid))
    monkeypatch.setattr(benchmark.time, 'sleep', lambda seconds: None)
    ticks = iter([0, 1, 2, 3, 4])
    monkeypatch.setattr(benchmark.time, 'perf_counter', lambda: next(ticks))
    monkeypatch.setattr(benchmark, 'memory_snapshot', lambda pid: {
        'private_bytes': 1,
        'peak_pagefile_usage_bytes': 3*1024**3 if reason == 'memory_ceiling' else 1,
        'peak_working_set_bytes': 1})
    with pytest.raises(SystemExit):
        benchmark.main(['--config', str(cfg), '--output', str(output), '--timeout-seconds',
                        '0.5' if reason == 'timeout' else '120'])
    gate = json.loads(output.read_text())['benchmark']['resource_gate']
    assert gate['passed'] is False and gate['failure_reason'] == reason
    assert terminated == [123]


def test_timeout_before_pid_handshake_terminates_launcher_tree(tmp_path, monkeypatch):
    cfg = tmp_path/'config.json';cfg.write_text('{"runs": []}')
    output = tmp_path/'failure.json';terminated = []

    class StartingProcess:
        pid = 456
        returncode = None
        def __init__(self, command, **kwargs): pass
        def poll(self): return self.returncode
        def kill(self): self.returncode = -1
        def wait(self): return self.returncode

    monkeypatch.setattr(benchmark.subprocess, 'Popen', StartingProcess)
    monkeypatch.setattr('gamerel.validation.code_revision', lambda directory: {'head': None, 'dirty': None})
    monkeypatch.setattr(benchmark, 'available_memory', lambda: {'available_physical_bytes': 4*1024**3})
    monkeypatch.setattr(benchmark, 'terminate_process_tree', lambda pid: terminated.append(pid), raising=False)
    ticks = iter([0, 1, 2]);monkeypatch.setattr(benchmark.time, 'perf_counter', lambda: next(ticks))
    with pytest.raises(SystemExit):
        benchmark.main(['--config', str(cfg), '--output', str(output), '--timeout-seconds', '0.5'])
    assert terminated == [456]
    assert json.loads(output.read_text())['benchmark']['resource_gate']['passed'] is False
