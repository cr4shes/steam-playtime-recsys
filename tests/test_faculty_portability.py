"""Narrow checkout and launch-flag regressions; no real data or workers."""
import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from gamerel import benchmark
from gamerel.jsonio import write_json

ROOT = Path(__file__).resolve().parents[1]


def historical_files():
    check=subprocess.run(['git','--no-optional-locks','rev-parse','--verify','HEAD'],cwd=ROOT,capture_output=True)
    if check.returncode:pytest.skip('Historical index/attribute check requires a committed Git tree')
    return json.loads((ROOT/'configs/public_snapshot_files.json').read_bytes())['legacy_json_sha256']


def test_historical_checkout_attributes_match_each_recorded_byte_format():
    legacy=historical_files();assert len(legacy)==110
    names=sorted(legacy)
    raw=subprocess.check_output(['git','--no-optional-locks','check-attr','-z','--stdin','text','eol'],
                                cwd=ROOT,input=('\0'.join(names)+'\0').encode()).decode().split('\0')
    attributes={(raw[n],raw[n+1]):raw[n+2] for n in range(0,len(raw)-1,3)}
    for name in names:
        content=(ROOT/name).read_bytes()
        assert hashlib.sha256(content).hexdigest()==legacy[name]
        assert attributes[name,'text']=='set'
        assert attributes[name,'eol']==('crlf' if b'\r\n' in content else 'lf')


def test_historical_clean_filter_keeps_all_committed_blob_identities():
    names=sorted(historical_files())
    filtered=subprocess.check_output(['git','--no-optional-locks','hash-object','--stdin-paths'],
                                     cwd=ROOT,input=('\n'.join(names)+'\n').encode()).decode().splitlines()
    committed=subprocess.check_output(['git','--no-optional-locks','rev-parse',*['HEAD:'+n for n in names]],cwd=ROOT).decode().splitlines()
    assert len(filtered)==110 and filtered==committed


def test_supervisor_without_windows_creation_constant_preserves_failure_gate(tmp_path,monkeypatch):
    monkeypatch.delattr(benchmark.subprocess,'CREATE_NO_WINDOW',raising=False)
    cfg=tmp_path/'config.json';write_json(cfg,{'runs':[]});out=tmp_path/'failure.json';calls=[]
    original=benchmark.subprocess.Popen
    class FailedWorker:
        returncode=None
        def __init__(self,command,**kwargs):
            Path(command[command.index('--pid-file')+1]).write_text('123')
            self.polled=False
        def poll(self):
            if not self.polled:self.polled=True;return None
            self.returncode=7;return 7
        def wait(self):return 7
    def launch(command,*args,**kwargs):
        if '--worker' not in command:return original(command,*args,**kwargs)
        calls.append(dict(kwargs))
        return FailedWorker(command,**kwargs)
    monkeypatch.setattr(benchmark.subprocess,'Popen',launch)
    monkeypatch.setattr(benchmark,'available_memory',lambda:{'available_physical_bytes':4*1024**3})
    monkeypatch.setattr(benchmark,'memory_snapshot',lambda pid:{'private_bytes':1,'peak_working_set_bytes':1})
    monkeypatch.setattr('gamerel.validation.code_revision',lambda directory:{'head':None,'dirty':None})
    with pytest.raises(SystemExit):benchmark.main(['--config',str(cfg),'--output',str(out)])
    saved=json.loads(out.read_bytes())
    assert calls[0]['creationflags']==0
    assert saved['status']=='benchmark_failed'
    assert saved['benchmark']['resource_gate']['failure_reason']=='worker_failed'
    assert saved['benchmark']['resource_gate']['monitored_actual_worker'] is True


def test_cleanup_without_windows_creation_constant_keeps_existing_command(monkeypatch):
    monkeypatch.delattr(benchmark.subprocess,'CREATE_NO_WINDOW',raising=False);calls=[]
    monkeypatch.setattr(benchmark.subprocess,'run',lambda command,**kwargs:calls.append((command,kwargs)))
    benchmark.terminate_process_tree(123)
    command,options=calls[0]
    assert command==['taskkill','/PID','123','/T','/F']
    assert options['creationflags']==0 and options['timeout']==5 and options['check'] is False
