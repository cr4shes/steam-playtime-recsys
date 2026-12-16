"""Research approvals are temporary and fixture-bound; never authorize Steam."""
import copy
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path

import pytest

from gamerel import benchmark, validation, sweep

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT/'tests/fixtures'
PURPOSE = 'ials_research_validation'
POLICY = {'timeout_seconds':150, 'readiness_seconds':120,
          'memory_limit_mib':1792, 'readiness_memory_mib':1433.6}


def api():
    assert importlib.util.find_spec('gamerel.research') is not None, 'Research approval API is required'
    return importlib.import_module('gamerel.research')


def write(path, value):
    path.write_text(json.dumps(value, indent=2)+'\n', encoding='utf-8')
    return path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def approved(tmp_path, monkeypatch):
    for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
        monkeypatch.setenv(key,'1')
    design=json.loads((ROOT/'configs/ials_equal_budget_proposed.json').read_text())
    base={**design['execution_configuration_base'],'data_dir':str(FIX)}
    reference=validation.run_validation({**base,'runs':[design['primary_candidates'][0]]})
    expected={key:reference[key] for key in ('input_files','source_sha256','environment','data',
              'mapping','evaluation','item_group_definition','tail_definition')}
    expected['code_head']=reference['code_revision']['head']
    expected['cohort']=reference['runs'][0]['user_metrics']['cohort']
    manifest={'schema_version':1,'status':'APPROVED','execution_authorized':True,
              'purpose':PURPOSE,'campaign_id':'synthetic_campaign',
              'dataset_class':'synthetic_fixture','configuration_base':base,
              'candidates':design['primary_candidates'],'policy':POLICY,'provenance':expected}
    path=write(tmp_path/'approved.json',manifest)
    scope={'scope_id':'synthetic_scope','purpose':PURPOSE,'execution_authorized':True,
           'manifest_sha256':digest(path),'candidate_ids':[r['id'] for r in manifest['candidates']],
           'dataset_class':'synthetic_fixture','registry_file':str(tmp_path/'registry.json'),
           'private_directory':str(tmp_path/'private')}
    scope_path=write(tmp_path/'scope.json',scope)
    return path,scope_path,manifest,scope


def load(approved):
    p,s,_,_=approved
    return api().load_approval(p,digest(p),s,digest(s))


def test_exact_manifest_and_independent_scope_required(approved):
    grant=load(approved)
    assert grant.manifest_sha256==digest(approved[0])
    assert grant.scope_sha256==digest(approved[1])
    config={**approved[2]['configuration_base'],'runs':[approved[2]['candidates'][0]]}
    assert grant.verify_member(config,Path.cwd())==config['runs'][0]['id']


@pytest.mark.parametrize('change',[
    {'status':'PROPOSED'},{'execution_authorized':False},{'purpose':'ials_validation'},
    {'policy':{**POLICY,'timeout_seconds':151}},
])
def test_unapproved_or_wrong_policy_manifest_is_rejected(approved,change):
    p,s,m,scope=approved;write(p,{**m,**change})
    write(s,{**scope,'manifest_sha256':digest(p)})
    with pytest.raises(ValueError):load(approved)


def test_missing_altered_or_unpinned_approval_is_rejected(approved):
    p,s,_,_=approved;research=api()
    for args in [(p,'0'*64,s,digest(s)),(p,digest(p),s,'0'*64),
                 (p,digest(p),s.with_name('missing.json'),digest(s))]:
        with pytest.raises(ValueError):research.load_approval(*args)
    with pytest.raises(ValueError):
        research.load_approval(ROOT/'configs/ials_equal_budget_proposed.json',
                               digest(ROOT/'configs/ials_equal_budget_proposed.json'),s,digest(s))


def test_duplicate_candidate_and_nonmember_are_rejected(approved):
    grant=load(approved);m=approved[2]
    bad={**m['configuration_base'],'runs':[copy.deepcopy(m['candidates'][0])]}
    bad['runs'][0]['beta']=99
    with pytest.raises(ValueError):grant.verify_member(bad,Path.cwd())
    p,s,m,scope=approved;m=copy.deepcopy(m);m['candidates'][1]=m['candidates'][0]
    write(p,m);write(s,{**scope,'manifest_sha256':digest(p)})
    with pytest.raises(ValueError):load(approved)


def test_changed_source_or_scope_hash_fails_closed(approved):
    grant=load(approved);p,s,m,scope=approved
    write(s,{**scope,'purpose':'training_only'})
    with pytest.raises(ValueError):grant.recheck()
    write(s,scope);m=copy.deepcopy(m);m['provenance']['source_sha256']['ials.py']='0'*64
    write(p,m);write(s,{**scope,'manifest_sha256':digest(p)})
    with pytest.raises(ValueError):load(approved)


def test_synthetic_scope_cannot_read_another_dataset(approved,tmp_path,monkeypatch):
    p,s,m,scope=approved;m=copy.deepcopy(m)
    m['configuration_base']['data_dir']=str(tmp_path/'unapproved_dataset')
    write(p,m);write(s,{**scope,'manifest_sha256':digest(p)})
    monkeypatch.setattr(validation,'load_validation',lambda *a:pytest.fail('No outside fixture loading'))
    with pytest.raises(ValueError):load(approved)


def ticket(grant,cfg):
    member=json.loads(cfg.read_text())['runs'][0]['id']
    return {'purpose':PURPOSE,'worker_pid':os.getpid(),'supervisor_pid':os.getpid()+100,
            'config_sha256':digest(cfg),'timeout_seconds':150,'memory_ceiling_bytes':1792*1024**2,
            'resource_preflight':{'passed':True,'available_physical_bytes':8*1024**3,
                                  'memory_ceiling_bytes':1792*1024**2},**grant.identity(member)}


def test_research_capability_is_distinct_and_single_use(approved,tmp_path):
    assert hasattr(validation,'_guarded_ials_research'), 'Separate scoped research capability required'
    grant=load(approved);cfg=write(tmp_path/'member.json',grant.member_config(approved[2]['candidates'][0]['id']))
    approval=ticket(grant,cfg)
    with pytest.raises(ValueError):
        with validation._guarded_ials_validation(cfg,approval,supervisor_check=lambda pid:{}):
            pytest.fail('Research cannot masquerade as feasibility')
    with validation._guarded_ials_research(cfg,approval,grant,supervisor_check=lambda pid:{}) as (value,cap):
        result=validation.run_validation(value,base_dir=cfg.parent,_execution_capability=cap)
        assert result['execution_guard']['purpose']==PURPOSE
        assert result['execution_guard']['manifest_sha256']==grant.manifest_sha256
        with pytest.raises(ValueError):
            validation.run_validation(value,base_dir=cfg.parent,_execution_capability=cap)
    with pytest.raises(ValueError):
        validation.run_validation(value,base_dir=cfg.parent,_execution_capability=cap)


@pytest.mark.parametrize('change',[
    {'purpose':'ials_validation'},{'worker_pid':1},{'supervisor_pid':os.getpid()},
    {'config_sha256':'0'*64},{'manifest_sha256':'0'*64},{'timeout_seconds':120},
    {'memory_ceiling_bytes':1792*1024**2+1},{'resource_preflight':{'passed':False}},
])
def test_bad_research_capability_never_loads_data(approved,tmp_path,monkeypatch,change):
    assert hasattr(validation,'_guarded_ials_research')
    grant=load(approved);cfg=write(tmp_path/'member.json',grant.member_config(approved[2]['candidates'][0]['id']))
    approval={**ticket(grant,cfg),**change}
    monkeypatch.setattr(validation,'load_validation',lambda *a:pytest.fail('Invalid guard reached loader'))
    with pytest.raises(ValueError):
        with validation._guarded_ials_research(cfg,approval,grant,supervisor_check=lambda pid:{}):
            pytest.fail('Invalid guard issued a capability')


def supervisor_case(approved,tmp_path,monkeypatch,case='success',wall=10,memory_bytes=None):
    grant=load(approved);cfg=write(tmp_path/'member.json',grant.member_config(approved[2]['candidates'][0]['id']))
    member=json.loads(cfg.read_text())['runs'][0]['id']
    output=tmp_path/'registry_runs'/(member+'.json');private=tmp_path/'private'/member
    original=benchmark.subprocess.Popen;clock=[0.];launches=[]
    memory={'peak_working_set_bytes':1024**2,'private_bytes':1024**2,'peak_pagefile_usage_bytes':1024**2}
    if memory_bytes is not None:
        memory.update(peak_working_set_bytes=memory_bytes[0],private_bytes=memory_bytes[1],peak_pagefile_usage_bytes=memory_bytes[1])
    class Worker:
        pid=456;returncode=None
        def __init__(self,command):
            self.pidfile=Path(command[command.index('--pid-file')+1]);self.pidfile.write_text('123')
            self.polls=0
        def poll(self):
            if self.returncode is not None:return self.returncode
            self.polls+=1
            if self.polls==1:return None
            if case in ('working_memory','private_memory','timeout'):
                clock[0]=151 if case=='timeout' else 0
                return None
            clock[0]=wall
            if case=='worker_failure':self.returncode=7;return 7
            if case=='missing_output':self.returncode=0;return 0
            output.parent.mkdir(parents=True,exist_ok=True)
            if case=='malformed_output':output.write_text('[]');self.returncode=0;return 0
            value=json.loads(cfg.read_text());result=validation.run_validation(value,base_dir=cfg.parent)
            activation=json.loads(self.pidfile.with_suffix('.guard.json').read_text())
            result.update(status='pending_resource_gate',validation_result_valid=False,
                          selection_eligible=False,execution_purpose=PURPOSE,
                          execution_guard={**activation,'single_use_capability':True,'resource_preflight_passed':True})
            result['benchmark']={'worker_wall_seconds':1,'phase_seconds':{},'os_memory':dict(memory)}
            if case=='wrong_purpose':result['execution_guard']['purpose']='ials_validation'
            if case=='wrong_cohort':result['runs'][0]['user_metrics']['cohort']['sha256']='0'*64
            if case=='bad_objective':
                # Invalid objective diagnostics must never be admitted.
                result['runs'][0]['ials_diagnostics']['objective_history'][1]=-1
            validation.save_validation_result(result,output,private_dir=private)
            self.returncode=0
            if case in ('bad_sidecar','missing_sidecar'):
                saved=json.loads(output.read_text());p=(output.parent/saved['runs'][0]['per_user_artifact']['file']).resolve()
                if case=='missing_sidecar':p.unlink()
                else:p.write_text(p.read_text()+' ')
            if case=='nonfinite_objective':
                saved=json.loads(output.read_text());saved['runs'][0]['ials_diagnostics']['objective_history'][1]=float('nan')
                output.write_text(json.dumps(saved))
            return 0
        def kill(self):self.returncode=-1
        def wait(self):return self.returncode
    def process(command,*args,**kwargs):
        if '--worker' not in command:return original(command,*args,**kwargs)
        assert '--ials-research-validation' in command
        assert kwargs['env']['OMP_NUM_THREADS']=='1'
        launches.append(command)
        return Worker(command)
    def snapshot(pid=None):
        value=dict(memory)
        if case=='working_memory':value['peak_working_set_bytes']=1792*1024**2+1
        if case=='private_memory':value['private_bytes']=1792*1024**2+1
        return value
    monkeypatch.setattr(benchmark.subprocess,'Popen',process)
    monkeypatch.setattr(benchmark,'available_memory',lambda:{'available_physical_bytes':8*1024**3})
    monkeypatch.setattr(benchmark,'memory_snapshot',snapshot)
    monkeypatch.setattr(benchmark,'terminate_worker',lambda pid:None)
    monkeypatch.setattr(benchmark.time,'perf_counter',lambda:clock[0])
    monkeypatch.setattr(benchmark.time,'sleep',lambda seconds:None)
    p,s,_,_=approved
    args=['--ials-research-validation','--config',str(cfg),'--output',str(output),
          '--private-dir',str(private),'--approved-manifest',str(p),'--manifest-sha256',digest(p),
          '--execution-scope',str(s),'--scope-sha256',digest(s)]
    return args,output,private,launches


def test_parent_promotes_only_a_fully_verified_research_result(approved,tmp_path,monkeypatch):
    args,out,private,launches=supervisor_case(approved,tmp_path,monkeypatch)
    benchmark.main(args)
    saved=json.loads(out.read_text())
    assert saved['status']=='completed' and saved['selection_eligible'] is True
    assert saved['validation_result_valid'] is True and saved['readiness_gate']['passed']
    assert saved['benchmark']['resource_gate']['timeout_seconds']==150
    assert saved['provenance_gate']['passed'] and len(launches)==1


@pytest.mark.parametrize('case',['worker_failure','missing_output','malformed_output','working_memory',
                               'private_memory','timeout','bad_sidecar','missing_sidecar','wrong_purpose',
                               'wrong_cohort','bad_objective','nonfinite_objective'])
def test_failed_research_result_is_never_selectable(approved,tmp_path,monkeypatch,case):
    args,out,private,launches=supervisor_case(approved,tmp_path,monkeypatch,case)
    with pytest.raises(SystemExit):benchmark.main(args)
    saved=json.loads(out.read_text())
    assert saved['selection_eligible'] is False and saved['validation_result_valid'] is False
    assert len(launches)==1


@pytest.mark.parametrize('wall',[120.0001,149])
def test_readiness_miss_preserves_completed_valid_record_and_stops(approved,tmp_path,monkeypatch,wall):
    args,out,private,launches=supervisor_case(approved,tmp_path,monkeypatch,wall=wall)
    with pytest.raises(SystemExit):benchmark.main(args)
    saved=json.loads(out.read_text())
    assert saved['status']=='completed' and saved['validation_result_valid'] is True
    assert saved['benchmark']['resource_gate']['passed'] is True
    assert saved['readiness_gate']['passed'] is False and saved['selection_eligible'] is False


def complete_fixture_member(cfg,out,private,grant,monkeypatch,wall=10):
    """Real scoped worker/evaluator/writer and parent gates; mocked OS resources."""
    pid=cfg.with_suffix('.pid');approval=ticket(grant,cfg)
    pid.with_suffix('.guard.json').write_text(json.dumps(approval))
    memory={'peak_working_set_bytes':1024**2,'private_bytes':1024**2,'peak_pagefile_usage_bytes':1024**2}
    monkeypatch.setattr(benchmark,'memory_snapshot',lambda pid=None:dict(memory))
    benchmark.worker(cfg,out,pid,private,ials_research_validation=True,research_approval=grant,
                     supervisor_pid=approval['supervisor_pid'],timeout_seconds=150,memory_limit_mib=1792)
    saved=json.loads(out.read_text())
    assert saved['selection_eligible'] is False and saved['status']=='pending_resource_gate'
    saved['benchmark']['resource_gate']={'passed':True,'failure_reason':None,'worker_exit_code':0,
        'monitoring_error':None,'timeout_seconds':150,'memory_ceiling_bytes':1792*1024**2,
        'parent_wall_seconds':wall,'sampled_peak_working_set_bytes':1024**2,'sampled_peak_private_bytes':1024**2}
    passed=api().finalize_result(grant,saved,json.loads(cfg.read_text()),cfg.parent,out,private,
                 worker_pid=approval['worker_pid'],supervisor_pid=approval['supervisor_pid'],config_sha256=digest(cfg))
    write(out,saved)
    return 0 if passed else 1


def test_incomplete_registry_cannot_select_a_winner(approved,tmp_path):
    assert hasattr(sweep,'select_research'), 'Complete registry admission is required'
    grant=load(approved);p=write(tmp_path/'registry.json',{'status':'running','members':[]})
    with pytest.raises(ValueError):sweep.select_research(grant,p,tmp_path/'private')


def test_exact_16_member_synthetic_registry_and_tie_rules(approved,tmp_path,monkeypatch):
    assert hasattr(sweep,'execute_research'), 'Approved sequential research orchestration required'
    grant=load(approved);calls=[]
    def execute(cfg,out,private,actual_grant):
        calls.append(json.loads(cfg.read_text())['runs'][0]['id'])
        return complete_fixture_member(cfg,out,private,actual_grant,monkeypatch)
    monkeypatch.setattr(sweep,'run_research_guarded',execute)
    out=tmp_path/'registry.json';private=tmp_path/'private'
    result=sweep.execute_research(grant,out,private_dir=private)
    assert len(calls)==16 and result['status']=='complete' and result['selection_ready'] is True
    assert len(result['members'])==16
    selected=sweep.select_research(grant,out,private)
    assert set(selected)=={'W0','W1','W2','W3'}
    # The tiny full catalog gives tied scores: retain larger regularization, smaller beta.
    for winner in selected.values():
        assert winner['configuration']['regularization']==1. and winner['configuration']['beta']==5
    first=json.loads((out.parent/result['members'][0]['file']).read_text())
    sidecar=((out.parent/result['members'][0]['file']).parent/first['runs'][0]['per_user_artifact']['file']).resolve()
    original=sidecar.read_bytes();sidecar.write_bytes(original+b' ')
    with pytest.raises(ValueError):sweep.select_research(grant,out,private)
    sidecar.write_bytes(original)
    broken=copy.deepcopy(result);broken['members'][1]=broken['members'][0];write(out,broken)
    with pytest.raises(ValueError):sweep.select_research(grant,out,private)


def test_sequential_failure_preserves_completed_members_and_never_selects(approved,tmp_path,monkeypatch):
    assert hasattr(sweep,'execute_research')
    grant=load(approved);calls=[]
    def execute(cfg,out,private,actual_grant):
        calls.append(json.loads(cfg.read_text())['runs'][0]['id'])
        return complete_fixture_member(cfg,out,private,actual_grant,monkeypatch,wall=121 if len(calls)==3 else 10)
    monkeypatch.setattr(sweep,'run_research_guarded',execute)
    out=tmp_path/'registry.json';private=tmp_path/'private'
    with pytest.raises(RuntimeError):sweep.execute_research(grant,out,private_dir=private)
    saved=json.loads(out.read_text())
    assert len(calls)==3 and len(saved['members'])==2
    assert saved['status']=='failed' and saved['selection_ready'] is False and 'selection' not in saved
    with pytest.raises(ValueError):sweep.select_research(grant,out,private)


def test_scope_cannot_be_reused_with_another_output_namespace(approved,tmp_path):
    grant=load(approved)
    assert hasattr(grant,'verify_destinations'), 'Execution scope must pin output identity'
    member=approved[2]['candidates'][0]['id']
    with pytest.raises(ValueError):
        grant.verify_destinations(tmp_path/'another_result.json',tmp_path/'another_private',member)


@pytest.mark.parametrize('increment',[0,1])
@pytest.mark.parametrize('counter',[0,1])
def test_exact_readiness_memory_and_wall_boundaries(approved,tmp_path,monkeypatch,increment,counter):
    values=[1024**2,1024**2];values[counter]=int(1433.6*1024**2)+increment
    args,out,private,launches=supervisor_case(approved,tmp_path,monkeypatch,wall=120,memory_bytes=values)
    if increment:
        with pytest.raises(SystemExit):benchmark.main(args)
    else:benchmark.main(args)
    saved=json.loads(out.read_text())
    assert saved['validation_result_valid'] is True and saved['benchmark']['resource_gate']['passed']
    assert saved['selection_eligible'] is (increment==0)


def test_research_worker_traces_only_exact_fixture_inputs_and_stays_pending(approved,tmp_path,monkeypatch):
    grant=load(approved);member=approved[2]['candidates'][0]['id']
    cfg=write(tmp_path/'member.json',grant.member_config(member));pid=tmp_path/'worker.pid'
    approval=ticket(grant,cfg);write(pid.with_suffix('.guard.json'),approval)
    monkeypatch.setattr(benchmark,'memory_snapshot',lambda pid=None:{'peak_working_set_bytes':1,'private_bytes':1,'peak_pagefile_usage_bytes':1})
    original=Path.open;opened=[]
    allowed={(FIX/name).resolve() for name in api().INPUT_NAMES}
    def observed(path,*args,**kwargs):
        if path.name.endswith(('_game.txt','_time.txt')):
            opened.append(path.resolve());assert path.resolve() in allowed
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',observed)
    out=tmp_path/'registry_runs'/(member+'.json');private=tmp_path/'private'/member
    benchmark.worker(cfg,out,pid,private,ials_research_validation=True,research_approval=grant,
                     supervisor_pid=approval['supervisor_pid'],timeout_seconds=150,memory_limit_mib=1792)
    saved=json.loads(out.read_text())
    assert set(opened)==allowed
    assert saved['selection_eligible'] is False and saved['status']=='pending_resource_gate'
    assert saved['runs'][0]['ials_diagnostics']['iterations_completed']==10


@pytest.mark.parametrize('change',[{'worker_pid':1},{'supervisor_pid':os.getpid()},
    {'purpose':'ials_validation'},{'config_sha256':'0'*64},{'scope_sha256':'0'*64},
    {'timeout_seconds':149},{'timeout_seconds':float('nan')},{'memory_ceiling_bytes':True}])
def test_research_startup_ticket_is_bound_before_loader(approved,tmp_path,monkeypatch,change):
    grant=load(approved);cfg=write(tmp_path/'member.json',grant.member_config(approved[2]['candidates'][0]['id']))
    expected=ticket(grant,cfg);pid=tmp_path/'worker.pid';write(pid.with_suffix('.guard.json'),{**expected,**change})
    monkeypatch.setattr(validation,'load_validation',lambda *a:pytest.fail('Invalid ticket loaded data'))
    monkeypatch.setattr(benchmark,'memory_snapshot',lambda pid=None:{})
    with pytest.raises(ValueError):
        benchmark.worker(cfg,tmp_path/'unused.json',pid,ials_research_validation=True,research_approval=grant,
                         supervisor_pid=expected['supervisor_pid'],timeout_seconds=150,memory_limit_mib=1792)


def test_dead_supervisor_and_modified_fixture_fail_closed(approved,tmp_path,monkeypatch):
    grant=load(approved);cfg=write(tmp_path/'member.json',grant.member_config(approved[2]['candidates'][0]['id']))
    def dead(pid):raise OSError('Dead supervisor')
    with pytest.raises(ValueError):
        with validation._guarded_ials_research(cfg,ticket(grant,cfg),grant,supervisor_check=dead):
            pytest.fail('Dead supervisor issued capability')
    original=validation.sha256
    monkeypatch.setattr(validation,'sha256',lambda p:'0'*64 if Path(p).resolve()==(FIX/'train_game.txt').resolve() else original(p))
    with pytest.raises(ValueError):grant.verify_member(json.loads(cfg.read_text()),cfg.parent)


def test_loaded_mapping_mismatch_stops_before_als_fit(approved,tmp_path,monkeypatch):
    p,s,m,scope=approved;m=copy.deepcopy(m);m['provenance']['mapping']['items_sha256']='0'*64
    write(p,m);write(s,{**scope,'manifest_sha256':digest(p)})
    grant=load(approved);cfg=write(tmp_path/'member.json',grant.member_config(m['candidates'][0]['id']))
    monkeypatch.setattr(validation.ImplicitALS,'fit',lambda *a,**kw:pytest.fail('Wrong mapping reached ALS fit'))
    with validation._guarded_ials_research(cfg,ticket(grant,cfg),grant,supervisor_check=lambda pid:{}) as (value,cap):
        with pytest.raises(ValueError):validation.run_validation(value,base_dir=cfg.parent,_execution_capability=cap)


@pytest.mark.parametrize('mode',['--training-only','--ials-validation'])
def test_legacy_purposes_still_reject_150_seconds_before_loading(approved,tmp_path,monkeypatch,mode):
    cfg=write(tmp_path/'member.json',{**approved[2]['configuration_base'],'runs':[approved[2]['candidates'][0]]})
    monkeypatch.setattr(validation,'load_validation',lambda *a:pytest.fail('Legacy excessive limit read data'))
    with pytest.raises(ValueError):benchmark.main([mode,'--config',str(cfg),'--output',str(tmp_path/'unused.json'),
                                                 '--timeout-seconds','150'])


@pytest.mark.parametrize('malformed',[False,True])
def test_missing_or_malformed_research_handshake_times_out_without_waiting(approved,tmp_path,monkeypatch,malformed):
    grant=load(approved);cfg=write(tmp_path/'member.json',grant.member_config(approved[2]['candidates'][0]['id']))
    pid=tmp_path/'worker.pid'
    if malformed:pid.with_suffix('.guard.json').write_text('{')
    clock=[0]
    def tick():clock[0]+=6;return clock[0]
    monkeypatch.setattr(benchmark.time,'perf_counter',tick)
    monkeypatch.setattr(benchmark.time,'sleep',lambda seconds:None)
    with pytest.raises(ValueError,match='handshake'):
        benchmark._await_guard(pid,cfg,purpose=PURPOSE,supervisor_pid=os.getpid()+100,
             timeout_seconds=150,memory_limit_mib=1792,research_identity=grant.identity(approved[2]['candidates'][0]['id']))


def test_research_deadline_includes_parent_admission(approved,tmp_path,monkeypatch):
    args,out,private,launches=supervisor_case(approved,tmp_path,monkeypatch)
    research=api();original=research.finalize_result
    def slow_admission(*args,**kwargs):
        result=original(*args,**kwargs)
        monkeypatch.setattr(benchmark.time,'perf_counter',lambda:151.)
        return result
    monkeypatch.setattr(research,'finalize_result',slow_admission)
    with pytest.raises(SystemExit):benchmark.main(args)
    saved=json.loads(out.read_text())
    assert saved['benchmark']['resource_gate']['failure_reason']=='timeout'
    assert saved['benchmark']['resource_gate']['parent_wall_seconds']==151
    assert saved['selection_eligible'] is False and saved['validation_result_valid'] is False


def test_proposed_manifest_cannot_launch_research_cli(approved,tmp_path,monkeypatch):
    path=ROOT/'configs/ials_equal_budget_proposed.json';scope=approved[1]
    monkeypatch.setattr(sweep,'run_research_guarded',lambda *a:pytest.fail('Proposed campaign launched'))
    with pytest.raises(ValueError):
        sweep.main(['--research-manifest',str(path),'--manifest-sha256',digest(path),
                    '--execution-scope',str(scope),'--scope-sha256',digest(scope),'--execute',
                    '--output',str(tmp_path/'registry.json'),'--private-dir',str(tmp_path/'private')])


def test_ram_refusal_never_starts_worker(approved,tmp_path,monkeypatch):
    args,out,private,launches=supervisor_case(approved,tmp_path,monkeypatch)
    monkeypatch.setattr(benchmark,'available_memory',lambda:{'available_physical_bytes':2*1024**3})
    with pytest.raises(SystemExit):benchmark.main(args)
    saved=json.loads(out.read_text())
    assert not launches and saved['selection_eligible'] is False
    assert saved['benchmark']['resource_gate']['failure_reason']=='available_ram_preflight'


def test_training_parent_cannot_accept_worker_claim_of_selection_eligibility(approved,tmp_path,monkeypatch):
    cfg=write(tmp_path/'training.json',{'data_dir':str(FIX),'runs':[approved[2]['candidates'][0]]})
    out=tmp_path/'training_result.json';original=benchmark.subprocess.Popen
    memory={'peak_working_set_bytes':1,'private_bytes':1,'peak_pagefile_usage_bytes':1}
    class Worker:
        returncode=None
        def __init__(self,command):
            self.pidfile=Path(command[command.index('--pid-file')+1]);self.pidfile.write_text('123');self.polled=False
        def poll(self):
            if not self.polled:self.polled=True;return None
            write(out,{'selection_eligible':True,'benchmark':{'os_memory':memory}})
            self.returncode=0;return 0
        def wait(self):return 0
    def process(command,*args,**kwargs):
        return Worker(command) if '--worker' in command else original(command,*args,**kwargs)
    monkeypatch.setattr(benchmark.subprocess,'Popen',process)
    monkeypatch.setattr(benchmark,'memory_snapshot',lambda pid=None:dict(memory))
    monkeypatch.setattr(benchmark,'available_memory',lambda:{'available_physical_bytes':8*1024**3})
    monkeypatch.setattr(benchmark.time,'sleep',lambda seconds:None)
    benchmark.main(['--training-only','--config',str(cfg),'--output',str(out)])
    assert json.loads(out.read_text())['selection_eligible'] is False


def test_execution_scope_cannot_change_namespace_by_relocation(approved):
    p,s,m,scope=approved
    write(s,{**scope,'registry_file':'registry.json','private_directory':'private'})
    with pytest.raises(ValueError):load(approved)
