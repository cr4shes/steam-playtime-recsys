import json
import subprocess
from pathlib import Path

import pytest

from gamerel.validation import run_validation, save_validation_result, validate_private_dir


def test_ignored_private_sidecars_can_be_saved_inside_repo_but_not_tracked(tmp_path):
    subprocess.run(['git','init',str(tmp_path)],check=True,capture_output=True)
    (tmp_path/'.gitignore').write_text('/' + 'results/private/' + '\n')
    private = tmp_path/'results/private/experiment'
    assert validate_private_dir(private) == 'ignored_repository_private'
    config = {'data_dir':str((Path(__file__).parent/'fixtures').resolve()),
              'evaluation':{'save_per_user':True,'item_groups':True,'save_targets':True,'tail_share':True},
              'runs':[{'id':'test','model':'turbocf','weight':'W0','filter_order':2}]}
    result = run_validation(config)
    output = tmp_path/'results/public.json'
    save_validation_result(result,output,private_dir=private)
    row = json.loads(output.read_text())['runs'][0]
    assert 'target_metrics' not in row and 'user_metrics' not in row
    target = private/'test_targets.json'
    assert target.exists() and row['per_target_artifact']['storage']=='ignored_repository_private'
    assert json.loads(target.read_text())['target_identity']['count'] > 0
    subprocess.run(['git','-C',str(tmp_path),'add','-f',str(target)],check=True,capture_output=True)
    with pytest.raises(ValueError, match='tracked'):
        validate_private_dir(private)


def test_unignored_repository_private_destination_is_rejected(tmp_path):
    subprocess.run(['git','init',str(tmp_path)],check=True,capture_output=True)
    with pytest.raises(ValueError, match='ignored'):
        validate_private_dir(tmp_path/'results/private/experiment')


def test_colliding_user_and_target_names_fail_before_any_private_file_is_written(tmp_path):
    cfg={'data_dir':str((Path(__file__).parent/'fixtures').resolve()),
         'evaluation':{'save_per_user':True,'item_groups':True,'save_targets':True},
         'runs':[{'id':name,'model':'turbocf'} for name in ('a','a_targets')]}
    result=run_validation(cfg);private=tmp_path/'private'
    with pytest.raises(ValueError,match='collision'):
        save_validation_result(result,tmp_path/'public.json',private_dir=private)
    assert not private.exists()
