import copy
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest

from gamerel.paths import DATA_DIR_REFERENCE, is_local_absolute_path, public_configuration, resolve_data_dir
from gamerel.privacy import scan_public_files
from gamerel.validation import run_validation, save_validation_result


ABSOLUTE_EXAMPLES = [str(PureWindowsPath('X:', '/', 'synthetic', 'dataset')),
                     str(PurePosixPath('/') / 'synthetic' / 'dataset')]


@pytest.mark.parametrize('value', ABSOLUTE_EXAMPLES)
def test_public_serializer_never_exports_windows_or_unix_absolute_dataset_paths(tmp_path,value):
    result={'requested_configuration':{'data_dir':value,'runs':[{'id':'a','weight':'W0'}]},
            'configuration_sha256':'original-local-digest',
            'runs':[{'id':'a','metrics':{'ndcg@20':.5},'timings_seconds':{'fit':1.25}}]}
    original=copy.deepcopy(result);output=tmp_path/'result.json'
    save_validation_result(result,output)
    saved=json.loads(output.read_text())
    assert saved['requested_configuration']['data_dir']==DATA_DIR_REFERENCE
    assert saved['runs']==original['runs'] and result==original
    assert saved['configuration_sha256']==hashlib.sha256(json.dumps(saved['requested_configuration'],sort_keys=True).encode()).hexdigest()
    assert value not in json.dumps(saved)


def test_in_repository_dataset_is_serialized_relative_to_declared_repository_root(tmp_path):
    data=tmp_path/'data/raw/cpgrec_steam';data.mkdir(parents=True)
    original={'data_dir':str(data.resolve()),'runs':[{'id':'a','permutation_seed':2}]}
    metadata=public_configuration(original,repository=tmp_path,runtime_data_dir=data)
    assert metadata['requested_configuration']['data_dir']=='data/raw/cpgrec_steam'
    assert metadata['requested_configuration_path_base']=='repository_root'
    assert metadata['requested_configuration']['runs']==original['runs']
    assert original['data_dir']==str(data.resolve())


def test_environment_reference_resolves_at_execution_without_exporting_its_value(monkeypatch):
    fixture=(Path(__file__).parent/'fixtures').resolve()
    monkeypatch.setenv('CPGREC_DATA_DIR',str(fixture))
    config={'data_dir':DATA_DIR_REFERENCE,'runs':[{'id':'fixture','model':'turbocf'}]}
    assert resolve_data_dir(DATA_DIR_REFERENCE,Path.cwd())==fixture
    result=run_validation(config)
    assert result['requested_configuration']['data_dir']==DATA_DIR_REFERENCE
    assert result['runs'][0]['metrics']['evaluated_users']==2
    assert str(fixture) not in json.dumps(result)


def test_unset_dataset_environment_reference_fails_before_loading(monkeypatch):
    monkeypatch.delenv('CPGREC_DATA_DIR',raising=False)
    with pytest.raises(ValueError,match='CPGREC_DATA_DIR'):
        resolve_data_dir(DATA_DIR_REFERENCE,Path.cwd())


@pytest.mark.parametrize('value', ABSOLUTE_EXAMPLES)
def test_privacy_scan_rejects_absolute_dataset_paths_without_echoing_them(tmp_path,value):
    path=Path('result.json');(tmp_path/path).write_text(json.dumps({'requested_configuration':{'data_dir':value}}))
    findings=scan_public_files(tmp_path,[path])
    assert findings[0]['kind']=='absolute_local_path'
    assert value not in str(findings)


def test_relative_and_environment_metadata_are_portable():
    for value in ('../data/raw/cpgrec_steam','data/raw/cpgrec_steam',DATA_DIR_REFERENCE):
        assert not is_local_absolute_path(value)


def test_sweep_uses_absolute_runtime_input_but_keeps_failed_public_summary_portable(tmp_path,monkeypatch):
    import gamerel.sweep as sweep
    runtime=(tmp_path/'external_dataset').resolve()
    config={'data_dir':str(runtime),'runs':[{'id':'a','model':'turbocf','weight':'W0'}]}
    def failed_worker(path,output,*args):
        assert json.loads(path.read_text())['data_dir']==str(runtime)
        output.write_text(json.dumps({'benchmark':{'resource_gate':{'passed':False}}}))
        return 1
    monkeypatch.setattr(sweep,'run_guarded',failed_worker)
    output=tmp_path/'summary.json'
    with pytest.raises(RuntimeError,match='stopped'):
        sweep.execute_bounded(config,output,private_dir=tmp_path/'private')
    saved=json.loads(output.read_text())
    assert saved['requested_configuration']['data_dir']==DATA_DIR_REFERENCE
    assert str(runtime) not in json.dumps(saved)


@pytest.mark.parametrize('value', ABSOLUTE_EXAMPLES)
def test_benchmark_failure_record_does_not_export_absolute_dataset_path(tmp_path,monkeypatch,value):
    from gamerel import benchmark
    config=tmp_path/'config.json';config.write_text(json.dumps({'data_dir':value,'runs':[]}))
    output=tmp_path/'failure.json'
    class ExitedProcess:
        returncode=1
        def __init__(self,*args,**kwargs):pass
        def poll(self):return 1
        def wait(self):return 1
    monkeypatch.setattr(benchmark.subprocess,'Popen',ExitedProcess)
    monkeypatch.setattr('gamerel.validation.repository_root',lambda path:None)
    monkeypatch.setattr('gamerel.validation.code_revision',lambda path:{'head':None,'dirty':None})
    monkeypatch.setattr(benchmark,'available_memory',lambda:{'available_physical_bytes':8*1024**3})
    with pytest.raises(SystemExit):
        benchmark.main(['--config',str(config),'--output',str(output)])
    saved=json.loads(output.read_text())
    assert saved['requested_configuration']['data_dir']==DATA_DIR_REFERENCE
    assert value not in json.dumps(saved)
