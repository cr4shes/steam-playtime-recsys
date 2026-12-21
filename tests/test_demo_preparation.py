"""G3a acceptance tests: synthetic inputs and controlled source identities only."""
import copy
import hashlib
import importlib
import json
import subprocess
import traceback
from pathlib import Path

import numpy as np
import pytest

from gamerel import data, demo, demo_preparation as prep
from gamerel.jsonio import json_bytes, write_json


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture
def case(tmp_path, monkeypatch):
    root=tmp_path/'repo';root.mkdir()
    subprocess.run(['git','init','-q',str(root)],check=True)
    (root/'.gitignore').write_text('/'+'results/private/\n')
    inputs=tmp_path/'synthetic';(inputs/'valid_data').mkdir(parents=True)
    text={'train_game.txt':'u3,g31,g32,g33\nu1,g11\nu2,g21,g22\nu4,g41\n',
          'train_time.txt':'u3,0,MISSING,8\nu1,2\nu2,0,MISSING\nu4,1\n'.replace('MISSING',data.MISSING_TOKEN),
          'valid_data/valid_game.txt':'u4,h4\nu3,h3\nu2,h2\ncold,h5\n',
          'valid_data/valid_time.txt':'u4,0\nu3,MISSING\nu2,10\ncold,1\n'.replace('MISSING',data.MISSING_TOKEN)}
    for name,value in text.items():(inputs/name).write_bytes(value.encode())
    state={'head':'a'*40,'dirty':False,'source_sha256':{'demo.py':'b'*64,'demo_preparation.py':'c'*64},
           'g1_source':{'revision':'2767e682f61c736978a669e0e437f3387e05970b',
                        'file':'src/gamerel/demo.py','git_blob_sha256':'d'*64},
           'environment':{'python':'synthetic'}}
    expected={'authority':{'revision':'e'*40,'file':'results/synthetic.json','git_blob_sha256':'f'*64},
              'input_files':[{'file':name,'bytes':len((inputs/name).read_bytes()),'sha256':digest((inputs/name).read_bytes())} for name in text],
              'data':{'train_users':4,'train_items':7,'train_interactions':7,'valid_users':4,'valid_interactions':4},
              'mapping':{'order':'first_occurrence_in_training','users_sha256':digest(b'u3\nu1\nu2\nu4'),
                         'items_sha256':digest(b'g31\ng32\ng33\ng11\ng21\ng22\ng41')},
              'cohort':{'count':3,'index_definition':'zero_based_ascending_training_row_among_warm_validation_users',
                        'sha256':digest(b'["u3","u2","u4"]')}}
    monkeypatch.setattr(prep,'_source_state',lambda:(root,copy.deepcopy(state)))
    monkeypatch.setattr(prep,'_reference_identity',lambda repo:copy.deepcopy(expected))
    configuration={'data_dir':str(inputs),'output':'results/private/demo_abc/selection.json'}
    auth=root/'results/private/demo_abc/g3b_authorization.json';auth.parent.mkdir(parents=True)
    authorization={'schema_version':1,'purpose':'demo_selection_only','execution_authorized':True,
                   'source':copy.deepcopy(state),'expected':copy.deepcopy(expected),
                   'configuration_sha256':digest(json_bytes(configuration)),
                   'data_directory':str(inputs.resolve()),'output':configuration['output'],
                   'storage':{'repository_directory':str(root),'cloud_sync_confirmed_absent':True}}
    def approve():
        write_json(auth,authorization)
        return digest(auth.read_bytes())
    return {'root':root,'inputs':inputs,'state':state,'expected':expected,'config':configuration,
            'authorization':authorization,'auth':auth,'approve':approve,
            'output':root/configuration['output']}


def run(case):
    return prep.prepare_demo_selection(case['config'],authorization_path=case['auth'],
                                       authorization_sha256=case['approve']())


def test_import_and_unapproved_call_never_open_dataset(monkeypatch):
    def forbidden(*args,**kwargs):raise AssertionError('Unapproved data access')
    monkeypatch.setattr(Path,'open',forbidden)
    importlib.reload(prep)
    with pytest.raises(ValueError):prep.prepare_demo_selection({'data_dir':'not-authorized'})


def test_preparation_authenticates_actual_arrays_and_writes_only_private_record(case,monkeypatch):
    seen=[];original=demo.save_demo_selection
    def writer(lengths,warm,*args,**kwargs):
        assert lengths.dtype.kind in 'iu' and warm.dtype.kind=='b'
        assert lengths.tolist()==[3,1,2,1] and warm.tolist()==[True,False,True,True]
        seen.append(True)
        return original(lengths,warm,*args,**kwargs)
    monkeypatch.setattr(demo,'save_demo_selection',writer)
    receipt=run(case)
    record=json.loads(case['output'].read_bytes())
    assert seen==[True] and receipt['status']=='completed'
    assert receipt['file_sha256']==digest(case['output'].read_bytes())
    assert 'selected' not in receipt and 'training_row' not in str(receipt)
    assert record['provenance']['mapping']==case['expected']['mapping']
    assert record['provenance']['cohort']==case['expected']['cohort']
    assert record['selection']['input_sha256']=={
        'history_lengths':digest(json_bytes([3,1,2,1])),
        'warm_mask':digest(json_bytes([True,False,True,True]))}
    selection_digest=record.pop('selection_sha256')
    assert digest(json_bytes(record))==selection_digest==receipt['selection_sha256']


@pytest.mark.parametrize('change',['bytes','sha256','content','file_set'])
def test_bad_input_is_rejected_before_canonical_parsing(case,monkeypatch,change):
    if change=='content':
        path=case['inputs']/'train_game.txt';path.write_bytes(path.read_bytes().replace(b'g31',b'g99'))
    elif change=='file_set':case['expected']['input_files'][0]['file']='test_data/test_game.txt'
    else:case['expected']['input_files'][0][change]=0 if change=='bytes' else '0'*64
    case['authorization']['expected']=copy.deepcopy(case['expected'])
    def forbidden(*args,**kwargs):raise AssertionError('Parsed unverified bytes')
    monkeypatch.setattr(data,'load_validation',forbidden)
    with pytest.raises(ValueError):run(case)
    assert not case['output'].exists()


@pytest.mark.parametrize('field',['source','config','expected','dirty','head','data_directory','purpose','approval','raw_hash','storage','cloud_confirmation'])
def test_wrong_or_missing_execution_identity_fails_before_dataset_access(case,monkeypatch,field):
    if field=='source':case['authorization']['source']['source_sha256']['demo.py']='0'*64
    elif field=='config':case['authorization']['configuration_sha256']='0'*64
    elif field=='expected':case['authorization']['expected']['cohort']['sha256']='0'*64
    elif field=='dirty':case['state']['dirty']=True
    elif field=='head':case['state']['head']='0'*40
    elif field=='data_directory':case['authorization']['data_directory']=str(case['inputs'].parent)
    elif field=='purpose':case['authorization']['purpose']='ials_research_validation'
    elif field=='approval':case['authorization']['execution_authorized']=False
    elif field=='storage':case['authorization']['storage']['repository_directory']=str(case['root'].parent)
    elif field=='cloud_confirmation':case['authorization']['storage']['cloud_sync_confirmed_absent']=False
    def forbidden(*args,**kwargs):raise AssertionError('Dataset accessed before identity gate')
    monkeypatch.setattr(prep,'_read_verified_inputs',forbidden)
    token=case['approve']()
    with pytest.raises(ValueError):
        prep.prepare_demo_selection(case['config'],authorization_path=case['auth'],
                                    authorization_sha256='0'*64 if field=='raw_hash' else token)
    assert not case['output'].exists()


@pytest.mark.parametrize('field',['mapping','cohort','data'])
def test_actual_derived_identity_mismatch_never_writes_selection(case,field):
    key={'mapping':'users_sha256','cohort':'sha256','data':'train_interactions'}[field]
    case['expected'][field][key]=99 if field=='data' else '0'*64
    case['authorization']['expected']=copy.deepcopy(case['expected'])
    with pytest.raises(ValueError):run(case)
    assert not case['output'].exists()


def test_only_four_preverified_inputs_open_and_snapshot_is_used_for_parsing(case,monkeypatch):
    original=Path.open;opened=[]
    def trace(path,*args,**kwargs):
        if path.is_relative_to(case['inputs']):opened.append(path.relative_to(case['inputs']).as_posix())
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',trace)
    original_loader=data.load_validation
    def loader(directory,**kwargs):
        for denied in ('test_data/test_game.txt','results/private/users.json'):
            with pytest.raises(ValueError):kwargs['_read_bytes'](case['inputs']/denied)
        # Change disk AFTER all bytes were verified. Parser must use verified snapshot.
        path=case['inputs']/'train_time.txt';path.write_bytes(b'corrupted after verification')
        return original_loader(directory,**kwargs)
    monkeypatch.setattr(data,'load_validation',loader)
    run(case)
    assert sorted(opened)==sorted([r['file'] for r in case['expected']['input_files']]+['train_time.txt'])


def test_validation_outcomes_do_not_change_selection_inputs(case):
    run(case);first=json.loads(case['output'].read_bytes())['selection'];case['output'].unlink()
    # Reset only this synthetic scenario; production attempt evidence is never removed.
    case['output'].with_name('selection.g3b_attempt.json').unlink()
    for name,content in [('valid_data/valid_game.txt',b'u4,other4\nu3,other3\nu2,other2\ncold,other5\n'),
                         ('valid_data/valid_time.txt',b'u4,999\nu3,0\nu2,MISSING\ncold,200\n'.replace(b'MISSING',data.MISSING_TOKEN.encode()))]:
        (case['inputs']/name).write_bytes(content)
        entry=next(r for r in case['expected']['input_files'] if r['file']==name)
        entry.update(bytes=len(content),sha256=digest(content))
    case['authorization']['expected']=copy.deepcopy(case['expected'])
    run(case)
    assert json.loads(case['output'].read_bytes())['selection']==first


@pytest.mark.parametrize('output',['reports/selection.json','results/private/elsewhere.json'])
def test_other_destinations_are_not_accepted(case,output):
    case['config']['output']=output;case['authorization']['output']=output
    case['authorization']['configuration_sha256']=digest(json_bytes(case['config']))
    with pytest.raises(ValueError):run(case)
    assert not (case['root']/output).exists()


def test_external_cloud_and_unignored_destinations_fail_closed(case,monkeypatch):
    monkeypatch.setenv('OneDrive',str(case['root']))
    with pytest.raises(ValueError):run(case)
    monkeypatch.delenv('OneDrive')
    (case['root']/'.gitignore').write_text('# no private exclusion\n')
    with pytest.raises(ValueError):run(case)
    assert not case['output'].exists()


def test_existing_output_refused_before_data_access_and_no_retry(case,monkeypatch):
    case['output'].write_bytes(b'preserve original')
    def forbidden(*args,**kwargs):raise AssertionError('Unexpected data access or retry')
    monkeypatch.setattr(prep,'_read_verified_inputs',forbidden)
    with pytest.raises(FileExistsError):run(case)
    assert case['output'].read_bytes()==b'preserve original'


def test_preparation_never_fits_scores_or_evaluates(case,monkeypatch):
    from gamerel import evaluation,ials,turbocf,validation
    def forbidden(*args,**kwargs):raise AssertionError('G3 called a model/evaluator')
    monkeypatch.setattr(evaluation,'evaluate',forbidden);monkeypatch.setattr(validation,'run_validation',forbidden)
    for cls in (ials.ImplicitALS,turbocf.TurboCF):
        for name in ('fit','predict','predict_users'):
            if hasattr(cls,name):monkeypatch.setattr(cls,name,forbidden)
    run(case)


def test_canonical_byte_reader_preserves_crlf_zero_missing_and_mapping(case):
    ordinary=data.load_validation(case['inputs'])
    snapshot={str((case['inputs']/r['file']).resolve()):(case['inputs']/r['file']).read_bytes().replace(b'\n',b'\r\n') for r in case['expected']['input_files']}
    restored=data.load_validation(case['inputs'],_read_bytes=lambda path:snapshot[str(path.resolve())])
    assert ordinary.train.equals(restored.train) and ordinary.valid.equals(restored.valid)
    assert ordinary.users.equals(restored.users) and ordinary.integrity==restored.integrity


def test_authoritative_requirements_are_metadata_only_and_full_length():
    expected=prep.preparation_requirements()
    assert expected['data']['train_users']==149377
    assert expected['data']['train_interactions']==3608947
    assert expected['cohort']['count']==50000
    assert len(expected['input_files'])==4
    assert all(len(r['sha256'])==64 and r['bytes']>0 for r in expected['input_files'])


def test_private_sidecar_cannot_be_used_as_authorization(case,monkeypatch):
    pin=case['approve']();sidecar=case['auth'].with_name('existing_users.json')
    sidecar.write_bytes(b'{"private":"synthetic"}')
    original=Path.open
    def forbidden(path,*args,**kwargs):
        if path==sidecar:raise AssertionError('Opened an unrelated private sidecar')
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',forbidden)
    with pytest.raises(ValueError):
        prep.prepare_demo_selection(case['config'],authorization_path=sidecar,authorization_sha256=pin)


def test_failed_attempt_is_preserved_and_cannot_be_retried(case,monkeypatch):
    path=case['inputs']/'train_game.txt';path.write_bytes(b'mismatch')
    with pytest.raises(ValueError):run(case)
    marker=case['output'].with_name('selection.g3b_attempt.json');original=marker.read_bytes()
    def forbidden(*args,**kwargs):raise AssertionError('Retried data access')
    monkeypatch.setattr(prep,'_read_verified_inputs',forbidden)
    with pytest.raises(FileExistsError):run(case)
    assert marker.read_bytes()==original and not case['output'].exists()


def test_duplicate_training_pair_is_rejected_by_canonical_integrity(case):
    for name,raw in [('train_game.txt',b'u3,g31,g32,g33,g31\nu1,g11\nu2,g21,g22\nu4,g41\n'),
                     ('train_time.txt',b'u3,0,MISSING,8,2\nu1,2\nu2,0,MISSING\nu4,1\n'.replace(b'MISSING',data.MISSING_TOKEN.encode()))]:
        (case['inputs']/name).write_bytes(raw)
        entry=next(r for r in case['expected']['input_files'] if r['file']==name)
        entry.update(bytes=len(raw),sha256=digest(raw))
    case['authorization']['expected']=copy.deepcopy(case['expected'])
    with pytest.raises(ValueError):run(case)
    assert not case['output'].exists()


@pytest.mark.parametrize('change',['authorization','source'])
def test_identity_change_during_preparation_stops_before_output(case,monkeypatch,change):
    original=data.load_validation
    def loader(*args,**kwargs):
        result=original(*args,**kwargs)
        if change=='authorization':case['auth'].write_bytes(b'changed authorization')
        else:case['state']['source_sha256']['demo.py']='0'*64
        return result
    monkeypatch.setattr(data,'load_validation',loader)
    with pytest.raises(ValueError):run(case)
    assert not case['output'].exists()


def test_wrong_g1_input_fingerprint_stops_before_writer(case,monkeypatch):
    original=demo.select_demo_users
    def select(*args):
        result=original(*args);result['input_sha256']['warm_mask']='0'*64;return result
    monkeypatch.setattr(demo,'select_demo_users',select)
    with pytest.raises(ValueError):run(case)
    assert not case['output'].exists()


def test_no_raw_user_identifier_is_exposed_in_failure(case,monkeypatch):
    def loader(*args,**kwargs):raise ValueError('synthetic-user-secret')
    monkeypatch.setattr(data,'load_validation',loader)
    with pytest.raises(ValueError) as caught:run(case)
    assert 'synthetic-user-secret' not in str(caught.value)


def test_external_output_is_rejected_even_when_pinned(case):
    target=case['root'].parent/'external.json'
    case['config']['output']=str(target);case['authorization']['output']=str(target)
    case['authorization']['configuration_sha256']=digest(json_bytes(case['config']))
    with pytest.raises(ValueError):run(case)
    assert not target.exists()


@pytest.mark.parametrize('error_type', [RuntimeError, IndexError, OSError, ValueError, KeyError, TypeError])
def test_post_attempt_failure_sanitizes_normal_traceback_and_prevents_retry(case, monkeypatch, capsys, error_type):
    fake_user = 'FAKE_USER_FIX_G3a_1'
    generic = 'G3 preparation failed; private attempt preserved for review'
    calls = []
    def loader(*args, **kwargs):
        calls.append(True)
        raise error_type(fake_user)
    monkeypatch.setattr(data, 'load_validation', loader)
    with pytest.raises(ValueError) as caught:
        run(case)
    failure = caught.value
    assert type(failure) is ValueError and failure.args == (generic,)
    assert failure.__suppress_context__ is True and failure.__cause__ is None
    rendered = ''.join(traceback.format_exception(type(failure), failure, failure.__traceback__))
    assert fake_user not in rendered
    assert traceback.format_exception_only(type(failure), failure) == ['ValueError: '+generic+'\n']
    before = capsys.readouterr()
    assert before.out == before.err == ''
    # Exercise the ordinary traceback renderer, not a custom chain-hiding filter.
    traceback.print_exception(type(failure), failure, failure.__traceback__)
    displayed = capsys.readouterr()
    assert displayed.out == '' and fake_user not in displayed.err
    assert displayed.err == rendered
    assert displayed.err.count('Traceback (most recent call last):') == 1
    marker = case['output'].with_name('selection.g3b_attempt.json')
    marker_bytes = marker.read_bytes()
    assert not case['output'].exists()
    with pytest.raises(FileExistsError):
        run(case)
    assert calls == [True] and marker.read_bytes() == marker_bytes
    assert not case['output'].exists()
    retry_output = capsys.readouterr()
    assert retry_output.out == retry_output.err == ''
