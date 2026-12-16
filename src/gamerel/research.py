"""Pinned research approval and artifact gates; no loader, evaluator or solver.

Approval is explicit misuse protection, not a sandbox against privileged code or
control-file tampering. No approved Steam manifest/scope is bundled or minted.
"""
from __future__ import annotations

import copy
import hashlib
import itertools
import json
import math
import re
from pathlib import Path

PURPOSE = 'ials_research_validation'
POLICY = {'timeout_seconds':150, 'readiness_seconds':120,
          'memory_limit_mib':1792, 'readiness_memory_mib':1433.6}
INPUT_NAMES = {'train_game.txt','train_time.txt','valid_data/valid_game.txt','valid_data/valid_time.txt'}
FINGERPRINT_KEYS = ('input_files','source_sha256','environment','data','mapping',
                    'evaluation','item_group_definition','tail_definition')


def _finite_tree(value):
    if isinstance(value,float) and not math.isfinite(value):
        raise ValueError('Nonfinite research metadata')
    if isinstance(value,dict):
        for child in value.values():_finite_tree(child)
    elif isinstance(value,list):
        for child in value:_finite_tree(child)


def _read(path, expected_hash=None):
    try:
        raw=Path(path).read_bytes()
        if expected_hash is not None:
            if (not isinstance(expected_hash,str) or len(expected_hash)!=64
                    or hashlib.sha256(raw).hexdigest()!=expected_hash):
                raise ValueError('Research approval file hash mismatch')
        value=json.loads(raw)
        _finite_tree(value)
        return value
    except (OSError,UnicodeError,json.JSONDecodeError) as error:
        raise ValueError('Missing or malformed research artifact') from error


def fingerprint(result):
    row=result['runs'][0]
    cohort=(row.get('user_metrics') or row.get('per_user_artifact'))['cohort']
    return {**{key:copy.deepcopy(result[key]) for key in FINGERPRINT_KEYS},
            'code_head':result['code_revision']['head'],'cohort':copy.deepcopy(cohort)}


class _Approval:
    def __init__(self,path,manifest_sha,scope_path,scope_sha,manifest,scope):
        from .paths import resolve_data_dir
        self.path,self.scope_path=Path(path).resolve(),Path(scope_path).resolve()
        self.manifest_sha256,self.scope_sha256=manifest_sha,scope_sha
        self._manifest,self._scope=copy.deepcopy(manifest),copy.deepcopy(scope)
        self.data_dir=resolve_data_dir(manifest['configuration_base']['data_dir'],self.path.parent)

    @property
    def manifest(self):return copy.deepcopy(self._manifest)

    def identity(self,member):
        return {'manifest_sha256':self.manifest_sha256,'scope_sha256':self.scope_sha256,
                'campaign_id':self._manifest['campaign_id'],'scope_id':self._scope['scope_id'],
                'member_id':member}

    def verify_destinations(self,output,private_dir,member=None):
        registry=(self.scope_path.parent/self._scope['registry_file']).resolve()
        private=(self.scope_path.parent/self._scope['private_directory']).resolve()
        expected_output=registry if member is None else registry.parent/(registry.stem+'_runs')/(member+'.json')
        expected_private=private if member is None else private/member
        if Path(output).resolve()!=expected_output or Path(private_dir).resolve()!=expected_private:
            raise ValueError('Research output namespace differs from explicit execution scope')

    def verify_loaded(self,result):
        """Reject changed maps/data/policy before ALS fitting, using canonical load."""
        expected=self._manifest['provenance']
        if (any(result[key]!=expected[key] for key in FINGERPRINT_KEYS)
                or result['code_revision']['head']!=expected['code_head']):
            raise ValueError('Research loaded-data/source/environment/mapping provenance mismatch')

    def recheck(self, *, worker=False):
        from . import validation
        from .paths import resolve_data_dir
        if (_read(self.path,self.manifest_sha256)!=self._manifest
                or _read(self.scope_path,self.scope_sha256)!=self._scope):
            raise ValueError('Research approval changed')
        m=self._manifest;expected=m['provenance']
        if resolve_data_dir(m['configuration_base']['data_dir'],self.path.parent)!=self.data_dir:
            raise ValueError('Research data resolution changed')
        sources={p.name:validation.sha256(p) for p in sorted(Path(__file__).parent.glob('*.py'))}
        if sources!=expected['source_sha256']:
            raise ValueError('Research source hashes changed')
        if validation.code_revision(self.path.parent)['head']!=expected['code_head']:
            raise ValueError('Research code revision changed')
        environment=validation.environment_metadata()
        if not worker:
            # The supervisor sets these for its isolated child, not itself.
            environment['thread_environment']={key:'1' for key in environment['thread_environment']}
        if environment!=expected['environment'] or any(v!='1' for v in environment['thread_environment'].values()):
            raise ValueError('Research numerical environment changed')
        if m['dataset_class']=='synthetic_fixture' and not validation._bundled_ials_fixture(self.data_dir,self.path.parent):
            raise ValueError('Synthetic research approval requires exact bundled fixture location/content')
        try:
            actual=[{'file':entry['file'],'bytes':(self.data_dir/entry['file']).stat().st_size,
                     'sha256':validation.sha256(self.data_dir/entry['file'])} for entry in expected['input_files']]
        except OSError as error:raise ValueError('Research train/valid inputs are missing or unreadable') from error
        if actual!=expected['input_files']:
            raise ValueError('Research train/valid input hashes changed')
        return self

    def member_config(self,member):
        rows=[r for r in self._manifest['candidates'] if r['id']==member]
        if len(rows)!=1:raise ValueError('Unknown research member')
        base=copy.deepcopy(self._manifest['configuration_base'])
        return {**base,'data_dir':str(self.data_dir),'runs':[copy.deepcopy(rows[0])]}

    def verify_member(self,config,base_dir, *, worker=False):
        from .paths import resolve_data_dir
        if (set(config)!={'data_dir','evaluation','runs'} or len(config.get('runs',[]))!=1
                or config['evaluation']!=self._manifest['configuration_base']['evaluation']
                or resolve_data_dir(config['data_dir'],base_dir)!=self.data_dir):
            raise ValueError('Research execution configuration identity mismatch')
        matches=[r for r in self._manifest['candidates'] if r==config['runs'][0]]
        if len(matches)!=1:raise ValueError('Configuration is not an approved research member')
        self.recheck(worker=worker)
        return matches[0]['id']


def _parse_approval(path,manifest_sha256,scope_path,scope_sha256):
    """Require independently pinned raw hashes AND exact explicit execution scope."""
    from . import validation
    m=_read(path,manifest_sha256);s=_read(scope_path,scope_sha256)
    try:
        if (type(m['schema_version']) is not int or m['schema_version']!=1 or m['status']!='APPROVED' or m['execution_authorized'] is not True
                or m['purpose']!=PURPOSE or m['policy']!=POLICY
                or m['dataset_class'] not in ('synthetic_fixture','cpgrec_train_valid')
                or s['purpose']!=PURPOSE or s['execution_authorized'] is not True
                or s['manifest_sha256']!=manifest_sha256 or s['dataset_class']!=m['dataset_class']
                or not isinstance(m['campaign_id'],str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,79}',m['campaign_id'])
                or not isinstance(s['scope_id'],str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,79}',s['scope_id'])):
            raise ValueError('Unapproved research manifest/scope/policy')
        validation.validate_private_dir(Path(scope_path).resolve().parent)
        if not all(isinstance(s.get(k),str) and s[k] and Path(s[k]).is_absolute()
                   for k in ('registry_file','private_directory')):
            raise ValueError('Private research scope must pin absolute public/private output identity')
        rows=m['candidates']
        if (len(rows)!=16 or len({r['id'] for r in rows})!=16
                or s['candidate_ids']!=[r['id'] for r in rows]):
            raise ValueError('Research scope requires all 16 unique exact candidates')
        fixed={'model':'ials','factors':16,'iterations':10,'seed':0,'tolerance':None,
               'confidence_calibration':'mean_observed','weight_scale':1.,
               'c_minutes':60.,'lambda':15.,'epsilon':.05}
        if ({(r['weight'],r['regularization'],r['beta']) for r in rows}
                !=set(itertools.product(('W0','W1','W2','W3'),(.1,1.),(5,20)))):
            raise ValueError('Research grid differs from the original equal-budget design')
        for row in rows:
            if set(row)!=set(fixed)|{'id','weight','regularization','beta'} or any(row[k]!=v for k,v in fixed.items()):
                raise ValueError('Research candidate changes the fixed scientific settings')
        base=m['configuration_base']
        if set(base)!={'data_dir','evaluation'}:
            raise ValueError('Research configuration base is incomplete')
        if base['evaluation']!={'k_values':[10,20],'batch_size':256,'save_per_user':True,
                               'item_groups':True,'save_targets':False,'tail_share':True}:
            raise ValueError('Research evaluation differs from the declared protocol')
        validation._effective_runs({**base,'runs':rows});validation._evaluation_settings(base)
        provenance=m['provenance']
        if set(provenance)!=set(FINGERPRINT_KEYS)|{'code_head','cohort'}:
            raise ValueError('Incomplete research provenance')
        if m['dataset_class']=='cpgrec_train_valid' and not re.fullmatch(r'[a-f0-9]{40}',str(provenance['code_head'])):
            raise ValueError('Real research approval requires an identified reviewed Git revision')
        inputs=provenance['input_files']
        if len(inputs)!=4 or {r['file'] for r in inputs}!=INPUT_NAMES:
            raise ValueError('Research permits exactly four train/valid inputs')
        grant=_Approval(path,manifest_sha256,scope_path,scope_sha256,m,s)
        return grant
    except (KeyError,TypeError,IndexError,AttributeError,OSError) as error:
        raise ValueError('Invalid research approval schema/provenance') from error


def load_approval(path,manifest_sha256,scope_path,scope_sha256):
    return _parse_approval(path,manifest_sha256,scope_path,scope_sha256).recheck()


def verify_result(grant,result,config,base_dir,output,private_dir):
    """Parent/registry admission gates; never trust a worker eligibility boolean."""
    from . import validation
    from .paths import public_configuration
    if not isinstance(grant,_Approval):raise ValueError('Pinned research approval is required')
    member=grant.verify_member(config,base_dir)
    grant.verify_destinations(output,private_dir,member)
    try:
        _finite_tree(result)
        if len(result['runs'])!=1 or fingerprint(result)!=grant._manifest['provenance']:
            raise ValueError('Research result provenance/cohort differs from approval')
        expected=public_configuration(config,repository=validation.repository_root(Path(__file__).parent,allow_source_layout=True),
                                      runtime_data_dir=grant.data_dir)
        if any(result[k]!=expected[k] for k in ('requested_configuration','configuration_sha256','requested_configuration_path_base')):
            raise ValueError('Research result configuration hash/identity mismatch')
        row=result['runs'][0]
        if row['id']!=member or row['configuration']['requested']!=config['runs'][0]:
            raise ValueError('Research result member identity mismatch')
        if any(row['configuration'].get(k)!=v for k,v in validation._effective_runs(config)[0].items()):
            raise ValueError('Research effective configuration mismatch')
        diagnostics=row['ials_diagnostics'];history=diagnostics['objective_history']
        if (diagnostics['iterations_completed']!=10 or len(history)!=11
                or any(not isinstance(v,(int,float)) or isinstance(v,bool) or not math.isfinite(v) or v<0 for v in history)
                or any(b>a+1e-8*max(1.,abs(a)) for a,b in zip(history,history[1:]))):
            raise ValueError('Research objective/iteration diagnostics failed')
        confidence=diagnostics['confidence']
        if (confidence['calibration']!='mean_observed'
                or confidence['owned_interactions']!=result['data']['train_interactions']
                or confidence['calibration_fitted_on']!='training_owned_edges_including_zero_weights'
                or abs(confidence['effective_observed_confidence']['mean_excess']-row['configuration']['beta'])>1e-10):
            raise ValueError('Research confidence contract mismatch')
        a=row['per_user_artifact'];directory=Path(private_dir).resolve()
        validation.validate_private_dir(directory)
        artifact=(Path(output).parent/a['file']).resolve()
        if not artifact.is_relative_to(directory) or validation.sha256(artifact)!=a['sha256']:
            raise ValueError('Research private artifact location/hash mismatch')
        sidecar=_read(artifact)
        for key,value in {'cohort':a['cohort'],'configuration':row['configuration'],
                          'input_files':result['input_files'],'source_sha256':result['source_sha256'],
                          'code_revision':result['code_revision'],'environment':result['environment'],
                          'policy':result['evaluation'],'aggregate_metrics':row['metrics']}.items():
            if sidecar[key]!=value:raise ValueError('Research private artifact metadata mismatch')
        count=a['cohort']['count']
        if count<=0 or sidecar['user_count']!=count or sidecar['values']['evaluation_index']!=list(range(count)):
            raise ValueError('Research private user alignment mismatch')
        for metric in ('recall@20','ndcg@20'):
            values=sidecar['values'][metric]
            if len(values)!=count or any(not isinstance(v,(int,float)) or not 0<=v<=1 for v in values) or abs(sum(values)/count-row['metrics'][metric])>1e-12:
                raise ValueError('Research private metrics do not reconcile')
        if row['metrics']['evaluated_users']!=count:
            raise ValueError('Research evaluated user count mismatch')
        return member
    except (KeyError,TypeError,IndexError,AttributeError,OSError) as error:
        raise ValueError('Missing or malformed research result/private artifact') from error


def readiness_gate(result):
    gate=result['benchmark']['resource_gate'];memory=result['benchmark']['os_memory']
    ws=max(gate['sampled_peak_working_set_bytes'],memory['peak_working_set_bytes'])
    private=max(gate['sampled_peak_private_bytes'],memory['private_bytes'],memory.get('peak_pagefile_usage_bytes',0))
    ready=gate['parent_wall_seconds']<=120 and max(ws,private)<=1433.6*1024**2
    return {'passed':ready,'parent_wall_seconds_limit':120,'peak_memory_limit_mib':1433.6}


def execution_bytes(config):
    return (json.dumps(config,sort_keys=True,indent=2,allow_nan=False)+'\n').encode('utf-8')


def finalize_result(grant,result,config,base_dir,output,private_dir,*,worker_pid,supervisor_pid,config_sha256):
    """Called only by the supervising path after its hard resource gate."""
    if not isinstance(grant,_Approval):raise ValueError('Pinned research approval required')
    result.update(selection_eligible=False,execution_purpose=PURPOSE)
    if not result['benchmark']['resource_gate']['passed']:
        result.update(status='benchmark_failed',validation_result_valid=False)
        return False
    try:
        guard=result['execution_guard']
        expected={**grant.identity(config['runs'][0]['id']),'purpose':PURPOSE,
                  'worker_pid':worker_pid,'supervisor_pid':supervisor_pid,'config_sha256':config_sha256,
                  'timeout_seconds':150,'memory_ceiling_bytes':1792*1024**2,
                  'resource_preflight_passed':True,'single_use_capability':True}
    except (KeyError,TypeError):
        expected=None
    # Raw execution hash is checked by the supervisor against its actual config;
    # membership/public normalized hash and all scientific provenance are checked here.
    try:
        if result['status']!='pending_resource_gate' or expected is None:
            raise ValueError('Research worker did not return a pending result')
        for key,value in expected.items():
            if guard.get(key)!=value:
                raise ValueError('Research guard identity mismatch')
        verify_result(grant,result,config,base_dir,output,private_dir)
        result['provenance_gate']={'passed':True}
    except (ValueError,KeyError,TypeError,OSError) as error:
        result.update(status='research_validation_rejected',validation_result_valid=False,
                      provenance_gate={'passed':False,'failure_reason':str(error)})
        return False
    result['readiness_gate']=readiness_gate(result)
    ready=result['readiness_gate']['passed']
    result.update(status='completed',validation_result_valid=True,selection_eligible=ready)
    return ready


def verify_completed(grant,result,config,output,private_dir):
    """Registry re-verification is required even after supervisor admission."""
    member=verify_result(grant,result,config,Path(output).parent,output,private_dir)
    try:
        gate=result['benchmark']['resource_gate'];guard=result['execution_guard']
        if (result['status']!='completed' or result['selection_eligible'] is not True
                or result['execution_purpose']!=PURPOSE
                or result['validation_result_valid'] is not True or gate['passed'] is not True
                or gate['worker_exit_code']!=0 or gate['failure_reason'] is not None
                or gate['monitoring_error'] is not None or gate['timeout_seconds']!=150
                or gate['memory_ceiling_bytes']!=1792*1024**2
                or result['readiness_gate']!=readiness_gate(result) or not result['readiness_gate']['passed']
                or result['provenance_gate']['passed'] is not True):
            raise ValueError('Research registry cannot admit an unsuccessful/ineligible member')
        expected={**grant.identity(member),'purpose':PURPOSE,'timeout_seconds':150,
                  'memory_ceiling_bytes':1792*1024**2,'resource_preflight_passed':True,
                  'single_use_capability':True,'config_sha256':hashlib.sha256(execution_bytes(config)).hexdigest()}
        if any(guard.get(k)!=v for k,v in expected.items()):
            raise ValueError('Research registry guard/config identity mismatch')
        worker,supervisor=guard['worker_pid'],guard['supervisor_pid']
        if (not all(isinstance(v,int) and not isinstance(v,bool) and 0<v<=2**32-1 for v in (worker,supervisor))
                or worker==supervisor):raise ValueError('Research registry PID identity invalid')
        return member
    except (KeyError,TypeError,IndexError) as error:
        raise ValueError('Malformed completed research record') from error
