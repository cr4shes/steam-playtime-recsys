"""History-free exports must be allowlisted, immutable and fail closed."""
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath, PureWindowsPath

import pytest

ROOT = Path(__file__).resolve().parents[1]


def exporter():
    script = ROOT/'scripts/prepare_public_snapshot.py'
    assert script.is_file(), 'Reviewed allowlist export is required'
    spec = importlib.util.spec_from_file_location('snapshot_export_test', script)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


@pytest.fixture
def source(tmp_path):
    root = tmp_path/'source'; root.mkdir()
    files = {'.gitattributes': b'*.json text eol=lf\n', 'README.md': b'# Scientific source\n',
             'results/old.json': b'{\r\n  "metric": 0.51414740689\r\n}\r\n',
             'src/gamerel/example.py': b'print("synthetic")\n'}
    for name, raw in files.items():
        p=root/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(raw)
    (root/'.git').mkdir(); (root/'.git/private').write_text('must never be copied')
    (root/'data').mkdir(); (root/'data/secret.txt').write_text('not read')
    plan={'files':list(files), 'reviewed_binary_sha256':{},
          'legacy_json_sha256':{'results/old.json':hashlib.sha256(files['results/old.json']).hexdigest()}}
    return root, plan, tmp_path/'snapshot'


def test_exact_allowlist_and_historical_bytes_survive_without_git_history(source):
    root,plan,dest=source; api=exporter()
    manifest=api.export_snapshot(root,dest,plan)
    assert not (dest/'.git').exists() and not (dest/'data').exists()
    assert (dest/'results/old.json').read_bytes()==(root/'results/old.json').read_bytes()
    assert b'results/old.json -text' in (dest/'.gitattributes').read_bytes()
    assert api.verify_snapshot(dest)['files']==len(plan['files'])
    assert len(manifest['files'])==len(plan['files'])
    with pytest.raises(FileExistsError):api.export_snapshot(root,dest,plan)


@pytest.mark.parametrize('name', ['.git/config','data/train_game.txt',
    'results/private/users.json','results/example_users/users.json','../escape.txt'])
def test_forbidden_allowlist_entries_fail_before_export(source,name):
    root,plan,dest=source;plan['files'].append(name)
    with pytest.raises(ValueError):exporter().export_snapshot(root,dest,plan)
    assert not dest.exists()


@pytest.mark.parametrize('content', ['credential','unix_path','windows_path','approval','changed_legacy'])
def test_sensitive_content_or_changed_legacy_bytes_cannot_be_exported(source,content):
    root,plan,dest=source
    if content=='credential':
        (root/'src/gamerel/example.py').write_text('key="'+'ghp_'+'A'*36+'"')
    elif content in ('unix_path', 'windows_path'):
        value = str(PurePosixPath('/')/'synthetic'/'private') if content=='unix_path' else str(PureWindowsPath('X:', '/', 'synthetic', 'private'))
        (root/'README.md').write_text('Dataset: '+value)
    elif content=='approval':
        p=root/'approval.json';p.write_text(json.dumps({'execution_authorized':True,'status':'APPROVED'}))
        plan['files'].append(p.name)
    else:(root/'results/old.json').write_text('{"metric": 0.5}')
    with pytest.raises(ValueError):exporter().export_snapshot(root,dest,plan)
    assert not dest.exists()


def test_verifier_rejects_extra_files_and_payload_mutations(source):
    root,plan,dest=source;api=exporter();api.export_snapshot(root,dest,plan)
    p=dest/'unexpected.txt';p.write_text('unreviewed')
    with pytest.raises(ValueError):api.verify_snapshot(dest)
    p.unlink();(dest/'results/old.json').write_bytes(b'{"metric":0.5}\n')
    with pytest.raises(ValueError):api.verify_snapshot(dest)


def test_text_export_normalizes_newlines_but_retains_pinned_fixture_bytes(source):
    root,plan,dest=source
    (root/'README.md').write_bytes(b'# Scientific source\r\n')
    fixture=root/'tests/fixtures/line.txt';fixture.parent.mkdir(parents=True)
    fixture.write_bytes(b'synthetic,1,2\r\ncutoff')
    plan['files'].append('tests/fixtures/line.txt')
    plan['reviewed_binary_sha256']['tests/fixtures/line.txt']=hashlib.sha256(fixture.read_bytes()).hexdigest()
    exporter().export_snapshot(root,dest,plan)
    assert (dest/'README.md').read_bytes()==b'# Scientific source\n'
    assert (dest/'tests/fixtures/line.txt').read_bytes()==fixture.read_bytes()
