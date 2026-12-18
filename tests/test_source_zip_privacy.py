"""Source ZIPs must keep a privacy boundary without pretending to have Git."""
from pathlib import Path

import pytest

from gamerel import validation

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def project(tmp_path, monkeypatch):
    root=tmp_path/'normal-extracted-project';root.mkdir()
    (root/'README.md').write_text('Synthetic source distribution')
    (root/'pyproject.toml').write_text('[project]\nname="steam-playtime-recsys"\n')
    (root/'.gitignore').write_text('/'+'results/private/\n')
    for name in ('__init__.py','validation.py','data.py','ials.py'):
        p=root/'src/gamerel'/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('# fixture')
    monkeypatch.setattr(validation,'repository_root',lambda path,**kw:None)
    return root


def test_zip_rejects_private_output_outside_reserved_private_directory(project):
    with pytest.raises(ValueError,match='outside'):
        validation.validate_private_dir(project/'results/new_users')


def test_zip_private_directory_requires_explicit_root_ignore_rule(project):
    directory=project/'results/private/example'
    assert validation.validate_private_dir(directory)=='source_distribution_private'
    (project/'.gitignore').write_text('# no private exclusion\n')
    with pytest.raises(ValueError,match='ignored'):
        validation.validate_private_dir(directory)


def test_zip_cannot_default_to_adjacent_user_sidecars(project):
    cfg={'data_dir':str(ROOT/'tests/fixtures'),'evaluation':{'save_per_user':True},
         'runs':[{'id':'zip_private','model':'mostpopular','weight':'W0'}]}
    result=validation.run_validation(cfg)
    with pytest.raises(ValueError,match='private'):
        validation.save_validation_result(result,project/'outputs/result.json')
    assert not (project/'outputs').exists()


def test_zip_rejects_an_unignore_rule_that_makes_privacy_unprovable(project):
    (project/'.gitignore').write_text('/'+'results/private/\n!results/private/**\n')
    with pytest.raises(ValueError,match='ignored'):
        validation.validate_private_dir(project/'results/private/example')


def test_zip_rejects_a_manifest_that_exports_private_files(project):
    import json
    (project/'snapshot_manifest.json').write_text(json.dumps({'files':[{'file':'results/private/example/a.json'}]}))
    with pytest.raises(ValueError,match='exported'):
        validation.validate_private_dir(project/'results/private/example')
