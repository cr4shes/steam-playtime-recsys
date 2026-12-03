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
