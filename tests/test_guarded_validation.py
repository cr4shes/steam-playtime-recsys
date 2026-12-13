"""Synthetic-only purpose, capability, file-access and publication regressions."""
import json
import os
from pathlib import Path
import shutil

import numpy as np
import pytest

from gamerel import benchmark, data, validation

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT/'tests/fixtures'


def config(folder=FIX, *, private=False, batch=2):
    return {'data_dir': str(folder), 'evaluation': {'k_values': [10, 20],
        'batch_size': batch, 'save_per_user': private, 'item_groups': True,
        'save_targets': private, 'tail_share': True}, 'runs': [{
        'id': 'guarded_synthetic', 'model': 'ials', 'weight': 'W1', 'factors': 3,
        'regularization': 1., 'beta': 20., 'iterations': 2, 'seed': 0,
        'confidence_calibration': 'mean_observed'}]}


def approval(path, purpose='ials_validation'):
    return {'worker_pid': os.getpid(), 'supervisor_pid': os.getpid()+1,
        'config_sha256': validation.sha256(path), 'purpose': purpose,
        'timeout_seconds': 120., 'memory_ceiling_bytes': 1792*1024**2,
        'resource_preflight': {'passed': True, 'available_physical_bytes': 4*1024**3,
                               'memory_ceiling_bytes': 1792*1024**2}}


def write_config(tmp_path, value):
    path = tmp_path/'config.json'; path.write_text(json.dumps(value)); return path


def test_valid_purpose_approval_is_bound_to_exact_limits_and_supervisor(tmp_path, monkeypatch):
    cfg = write_config(tmp_path, config()); ticket = approval(cfg)
    pid = tmp_path/'worker.pid'; pid.with_suffix('.guard.json').write_text(json.dumps(ticket))
    queried = []; monkeypatch.setattr(benchmark, 'memory_snapshot', lambda value: queried.append(value) or {})
    assert benchmark._await_guard(pid, cfg, purpose='ials_validation',
        supervisor_pid=ticket['supervisor_pid']) == ticket
    assert queried == [ticket['supervisor_pid']]


@pytest.mark.parametrize('change', [
    {'purpose': 'training_only'}, {'purpose': None}, {'purpose': 'other'},
    {'worker_pid': os.getpid()+1}, {'supervisor_pid': os.getpid()+2},
    {'config_sha256': '0'*64}, {'timeout_seconds': 119}, {'timeout_seconds': 121},
    {'memory_ceiling_bytes': 512*1024**2}, {'memory_ceiling_bytes': 1792*1024**2+1},
    {'resource_preflight': None}, {'resource_preflight': {'passed': False}},
    {'resource_preflight': {'passed': True, 'available_physical_bytes': 2*1024**3,
                             'memory_ceiling_bytes': 1792*1024**2}},
])
def test_wrong_purpose_identity_limits_or_preflight_cannot_reach_validation(tmp_path, monkeypatch, change):
    cfg = write_config(tmp_path, config()); expected = approval(cfg); ticket = {**expected, **change}
    pid = tmp_path/'worker.pid'; pid.with_suffix('.guard.json').write_text(json.dumps(ticket))
    def forbidden(*args, **kwargs):raise AssertionError('Invalid approval cannot query supervisor or load data')
    monkeypatch.setattr(benchmark, 'memory_snapshot', forbidden)
    monkeypatch.setattr(validation, 'load_validation', forbidden)
    with pytest.raises(ValueError, match='guard'):
        benchmark.worker(cfg, tmp_path/'result.json', pid, ials_validation=True,
                         supervisor_pid=expected['supervisor_pid'])
    assert not (tmp_path/'result.json').exists()


def test_terminated_validation_supervisor_cannot_reach_loader(tmp_path, monkeypatch):
    cfg = write_config(tmp_path, config()); ticket = approval(cfg)
    pid = tmp_path/'worker.pid'; pid.with_suffix('.guard.json').write_text(json.dumps(ticket))
    def exited(*args):raise OSError('Supervisor exited')
    def forbidden(*args, **kwargs):raise AssertionError('No validation loading')
    monkeypatch.setattr(benchmark, 'memory_snapshot', exited)
    monkeypatch.setattr(validation, 'load_validation', forbidden)
    with pytest.raises(ValueError, match='guard'):
        benchmark.worker(cfg, tmp_path/'result.json', pid, ials_validation=True,
                         supervisor_pid=ticket['supervisor_pid'])


def test_validation_worker_without_guard_channel_never_loads_data(tmp_path, monkeypatch):
    cfg=write_config(tmp_path,config())
    def forbidden(*args,**kwargs):raise AssertionError('Missing guard cannot load data')
    monkeypatch.setattr(validation,'load_validation',forbidden)
    with pytest.raises(ValueError,match='guard'):
        benchmark.worker(cfg,tmp_path/'out.json',ials_validation=True,supervisor_pid=os.getpid()+1)
    assert not (tmp_path/'out.json').exists()


def copied_fixture(tmp_path):
    folder = tmp_path/'outside_bundled_fixture'
    for name in ('train_game.txt','train_time.txt','valid_data/valid_game.txt','valid_data/valid_time.txt'):
        target = folder/name; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(FIX/name, target)
    return folder


def test_scoped_capability_is_single_use_config_bound_and_revoked(tmp_path):
    cfg = write_config(tmp_path, config(copied_fixture(tmp_path)))
    ticket = approval(cfg)
    with validation._guarded_ials_validation(cfg, ticket, supervisor_check=lambda pid: {}) as (value, cap):
        result = validation.run_validation(value, base_dir=cfg.parent, _execution_capability=cap)
        assert result['execution_guard']['purpose'] == 'ials_validation'
        with pytest.raises(ValueError, match='guard'):
            validation.run_validation(value, base_dir=cfg.parent, _execution_capability=cap)
    with pytest.raises(ValueError, match='guard'):
        validation.run_validation(value, base_dir=cfg.parent, _execution_capability=cap)


@pytest.mark.parametrize('fake', [True, {}, object()])
def test_direct_nonfixture_iALS_cannot_use_a_public_bypass(tmp_path, monkeypatch, fake):
    value = config(tmp_path/'not_a_bundled_dataset')
    def forbidden(*args, **kwargs):raise AssertionError('Bypass must fail before data')
    monkeypatch.setattr(validation, 'load_validation', forbidden)
    with pytest.raises(ValueError, match='guard'):
        validation.run_validation(value, _execution_capability=fake)


def test_capability_rejects_mutated_configuration_before_dataset_access(tmp_path, monkeypatch):
    cfg = write_config(tmp_path, config()); ticket = approval(cfg)
    def forbidden(*args, **kwargs):raise AssertionError('Mutated config cannot load data')
    monkeypatch.setattr(validation, 'load_validation', forbidden)
    with validation._guarded_ials_validation(cfg, ticket, supervisor_check=lambda pid: {}) as (value, cap):
        value['runs'][0]['beta'] = 99
        with pytest.raises(ValueError, match='guard'):
            validation.run_validation(value, base_dir=cfg.parent, _execution_capability=cap)


def test_capability_checks_exact_file_bytes_and_cannot_be_minted_from_training_approval(tmp_path, monkeypatch):
    cfg=write_config(tmp_path,config())
    with pytest.raises(ValueError,match='guard'):
        with validation._guarded_ials_validation(cfg,approval(cfg,'training_only'),supervisor_check=lambda pid:{}):
            pytest.fail('Training-only approval must not issue a validation capability')
    ticket=approval(cfg)
    with validation._guarded_ials_validation(cfg,ticket,supervisor_check=lambda pid:{}) as (value,cap):
        cfg.write_text(cfg.read_text()+'\n')
        def forbidden(*args,**kwargs):raise AssertionError('Changed config bytes cannot load data')
        monkeypatch.setattr(validation,'load_validation',forbidden)
        with pytest.raises(ValueError,match='guard'):
            validation.run_validation(value,base_dir=cfg.parent,_execution_capability=cap)


def test_guarded_sidecars_must_pass_existing_private_directory_protection(tmp_path, monkeypatch):
    cfg=write_config(tmp_path,config(private=True));ticket=approval(cfg);pid=tmp_path/'worker.pid'
    pid.with_suffix('.guard.json').write_text(json.dumps(ticket))
    monkeypatch.setattr(benchmark,'memory_snapshot',lambda *args:{})
    def forbidden(*args,**kwargs):raise AssertionError('Unsafe sidecars must fail before data access')
    monkeypatch.setattr(validation,'load_validation',forbidden)
    with pytest.raises(ValueError,match='Private'):
        benchmark.worker(cfg,tmp_path/'out.json',pid,ROOT/'reports',ials_validation=True,
                         supervisor_pid=ticket['supervisor_pid'])
    assert not (tmp_path/'out.json').exists()


def test_future_real_smoke_configuration_is_prepared_without_loading_it(monkeypatch):
    value=json.loads((ROOT/'configs/ials_validation_smoke.json').read_text())
    def forbidden(*args,**kwargs):raise AssertionError('Future Steam smoke is not authorized today')
    monkeypatch.setattr(validation,'load_validation',forbidden)
    run=benchmark._validation_run(value)
    assert {k:run[k] for k in ('weight','factors','regularization','beta','iterations','seed','confidence_calibration')} == {
        'weight':'W0','factors':16,'regularization':1.,'beta':20.,'iterations':2,'seed':0,'confidence_calibration':'mean_observed'}
    assert value['evaluation']['batch_size']==256


def test_guarded_worker_reuses_canonical_evaluator_and_opens_only_train_valid(tmp_path, monkeypatch):
    baseline = validation.run_validation(config(private=True))
    cfg = write_config(tmp_path, config(copied_fixture(tmp_path), private=True))
    ticket = approval(cfg); pid = tmp_path/'worker.pid'
    pid.with_suffix('.guard.json').write_text(json.dumps(ticket))
    original = Path.open; opened = []
    def traced(path, *args, **kwargs):
        if path.name.endswith(('_game.txt','_time.txt')):
            opened.append(path.name)
            assert path.name in ('train_game.txt','train_time.txt','valid_game.txt','valid_time.txt')
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', traced)
    actual_evaluate = validation.evaluate; seen = []
    def canonical(*args, **kwargs):
        assert kwargs['seen_matrix'].nnz > args[1].nnz  # W1 zero ownership survives
        seen.append(True); return actual_evaluate(*args, **kwargs)
    monkeypatch.setattr(validation, 'evaluate', canonical)
    monkeypatch.setattr(benchmark, 'memory_snapshot', lambda *args: {
        'peak_working_set_bytes': 1, 'peak_pagefile_usage_bytes': 1})
    output = tmp_path/'public/result.json'; private = tmp_path/'private'
    benchmark.worker(cfg, output, pid, private, ials_validation=True,
                     supervisor_pid=ticket['supervisor_pid'])
    saved = json.loads(output.read_text())
    assert saved['status']=='pending_resource_gate' and saved['selection_eligible'] is False
    assert set(opened)=={'train_game.txt','train_time.txt','valid_game.txt','valid_time.txt'} and seen==[True]
    assert saved['runs'][0]['metrics']==baseline['runs'][0]['metrics']
    assert len(saved['input_files'])==4 and saved['execution_guard']['purpose']=='ials_validation'
    assert {'load_check_and_binary_matrix','fit','scoring','evaluation_excluding_scoring','output_writing'} <= set(saved['benchmark']['phase_seconds'])
    artifact=saved['runs'][0]['per_user_artifact']; target=(output.parent/artifact['file']).resolve()
    assert target.is_relative_to(private) and validation.sha256(target)==artifact['sha256']
    assert 'user_metrics' not in saved['runs'][0]


@pytest.mark.parametrize('case', ['worker_failed', 'timeout', 'memory_ceiling', 'private_memory',
                                  'post_write_memory', 'missing_output'])
def test_validation_supervisor_never_publishes_success_after_failure(tmp_path, monkeypatch, case):
    cfg = write_config(tmp_path, config()); output = tmp_path/'result.json'
    original = benchmark.subprocess.Popen; killed = []; active_at_kill = []
    class SimulatedWorker:
        returncode = None
        def __init__(self, command):
            self.pid_file = Path(command[command.index('--pid-file')+1]); self.pid_file.write_text('123')
            self.polled = False
        def poll(self):
            if not self.polled:self.polled=True;return None
            if case in ('worker_failed','post_write_memory','missing_output'):
                if case != 'missing_output':
                    output.write_text(json.dumps({'status':'pending_resource_gate',
                        'execution_guard':{'purpose':'ials_validation'},
                        'runs':[{'metrics':{'ndcg@20':1.}}], 'benchmark':{'os_memory':{
                            'peak_working_set_bytes':1, 'private_bytes':1,
                            'peak_pagefile_usage_bytes':1792*1024**2+1 if case=='post_write_memory' else 1}}}))
                self.returncode = 7 if case=='worker_failed' else 0
                return self.returncode
            return None
        def kill(self):
            active_at_kill.append((self.pid_file.parent.is_dir(), self.pid_file.with_suffix('.guard.json').exists()))
            self.returncode=-1
        def wait(self):return self.returncode
    def process(command, *args, **kwargs):
        if '--worker' not in command:return original(command,*args,**kwargs)
        assert '--ials-validation' in command and '--supervisor-pid' in command
        return SimulatedWorker(command)
    monkeypatch.setattr(benchmark.subprocess,'Popen',process)
    monkeypatch.setattr(benchmark,'available_memory',lambda:{'available_physical_bytes':4*1024**3})
    monkeypatch.setattr(benchmark,'terminate_worker',lambda pid:killed.append(pid))
    monkeypatch.setattr(benchmark,'memory_snapshot',lambda pid:{
        'peak_working_set_bytes':1792*1024**2+1 if case=='memory_ceiling' else 1,
        'private_bytes':1792*1024**2+1 if case=='private_memory' else 1,
        'peak_pagefile_usage_bytes':1})
    ticks=iter(range(100));monkeypatch.setattr(benchmark.time,'perf_counter',lambda:next(ticks))
    monkeypatch.setattr(benchmark.time,'sleep',lambda seconds:None)
    with pytest.raises(SystemExit):
        benchmark.main(['--ials-validation','--config',str(cfg),'--output',str(output),
                        '--timeout-seconds','.5' if case=='timeout' else '120'])
    saved=json.loads(output.read_text());gate=saved['benchmark']['resource_gate']
    expected='memory_ceiling' if case in ('private_memory','post_write_memory') else 'missing_worker_output' if case=='missing_output' else case
    assert not gate['passed'] and gate['failure_reason']==expected
    assert saved['status']=='benchmark_failed' and saved['validation_result_valid'] is False
    assert 'runs' not in saved and saved['selection_eligible'] is False
    if case in ('timeout','memory_ceiling','private_memory'):
        assert killed==[123] and active_at_kill==[(True,False)]


def test_guarded_full_catalog_ties_masking_and_cold_targets_are_batch_invariant(tmp_path, monkeypatch):
    folder=copied_fixture(tmp_path);train=data.load_validation(folder)
    warm=str(train.users[0]);known=str(train.items[0])
    with (folder/'valid_data/valid_game.txt').open('a') as f:f.write(f'{warm},cold_game\ncold_user,{known}\n')
    with (folder/'valid_data/valid_time.txt').open('a') as f:f.write(f'{warm},1\ncold_user,1\n')
    loaded=data.load_validation(folder)
    from gamerel.ials import ImplicitALS
    monkeypatch.setattr(ImplicitALS,'predict_users',lambda self,rows:np.ones((len(rows),len(loaded.items))))
    measured=[]
    for batch in (1,2):
        cfg=write_config(tmp_path,config(folder,batch=batch))
        with validation._guarded_ials_validation(cfg,approval(cfg),supervisor_check=lambda pid:{}) as (value,cap):
            measured.append(validation.run_validation(value,base_dir=cfg.parent,_execution_capability=cap)['runs'][0]['metrics'])
    assert measured[0]==measured[1] and measured[0]['cold_users_excluded']==1
    assert measured[0]['cold_items_counted_as_misses']==1
    recalls=[];ndcgs=[];recommended=set()
    for user in loaded.users:
        truth=set(loaded.valid.loc[loaded.valid.user_id==user,'item_id'])
        if not truth:continue
        owned=set(loaded.train.loc[loaded.train.user_id==user,'item_id'])
        ranked=[item for item in loaded.items if item not in owned][:20]
        hits=[int(item in truth) for item in ranked];recommended.update(ranked)
        recalls.append(sum(hits)/len(truth))
        dcg=sum(hit/np.log2(rank+2) for rank,hit in enumerate(hits))
        ideal=sum(1/np.log2(rank+2) for rank in range(min(20,len(truth))))
        ndcgs.append(dcg/ideal)
    assert measured[0]['recall@20']==pytest.approx(np.mean(recalls))
    assert measured[0]['ndcg@20']==pytest.approx(np.mean(ndcgs))
    assert measured[0]['coverage_at_max_k']==len(recommended)/len(loaded.items)
