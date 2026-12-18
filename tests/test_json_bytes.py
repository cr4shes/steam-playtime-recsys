"""Byte-level output contracts, using synthetic data only."""
import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

from gamerel import sweep, validation
from gamerel.report_evidence import EvidenceError, Sources

ROOT = Path(__file__).resolve().parents[1]


def require_git_metadata():
    check = subprocess.run(['git', '--no-optional-locks', 'rev-parse', '--show-toplevel'],
                           cwd=ROOT, capture_output=True)
    if check.returncode:
        pytest.skip('Git attribute/filter check requires Git metadata; byte tests still run in source ZIPs')


def test_saved_public_and_private_artifacts_have_identical_lf_bytes_after_git_export(tmp_path):
    result = validation.run_validation({
        'data_dir': str(ROOT/'tests/fixtures'),
        'evaluation': {'save_per_user': True},
        'runs': [{'id': 'byte_fixture', 'model': 'mostpopular', 'weight': 'W0'}]})
    output = tmp_path/'public.json'
    validation.save_validation_result(result, output, private_dir=tmp_path/'private')
    saved = json.loads(output.read_bytes())
    artifact = output.parent/saved['runs'][0]['per_user_artifact']['file']
    for path in (output, artifact):
        raw = path.read_bytes()
        assert raw.endswith(b'\n') and b'\r\n' not in raw
        assert raw == raw.replace(b'\r\n', b'\n')
    assert validation.sha256(artifact) == saved['runs'][0]['per_user_artifact']['sha256']
    assert saved['runs'][0]['metrics'] == result['runs'][0]['metrics']


def test_atomic_registry_checkpoint_is_lf_and_preserves_full_numeric_values(tmp_path):
    path = tmp_path/'registry.json'
    value = {'metrics': {'small': -0.004020692638, 'objective': 75788219.10435858},
             'unicode': 'Çelik', 'embedded_newline': 'one\ntwo'}
    sweep._checkpoint(value, path)
    assert b'\r\n' not in path.read_bytes()
    assert json.loads(path.read_bytes()) == value


def test_future_json_git_attributes_preserve_fixtures_and_upstream_bytes():
    require_git_metadata()
    names = ['results/future.json', 'configs/future.json',
             'tests/fixtures/synthetic.json', 'report/IEEEtran.cls', 'report/IEEEtran.bst']
    raw = subprocess.check_output(['git', '--no-optional-locks', 'check-attr',
                                   'text', 'eol', '--', *names], cwd=ROOT).decode()
    assert 'results/future.json: eol: lf' in raw
    assert 'configs/future.json: eol: lf' in raw
    for name in names[2:]:
        assert name + ': text: unset' in raw


def test_binary_json_writer_is_deterministic_exclusive_and_rejects_nonfinite(tmp_path):
    assert importlib.util.find_spec('gamerel.jsonio') is not None, 'Byte-stable writer is required'
    from gamerel.jsonio import json_bytes, write_json
    value = {'z': [1.2345678901234567, 0, None], 'a': 'Çelik\nnext'}
    path = tmp_path/'data.json'
    write_json(path, value, exclusive=True)
    assert path.read_bytes() == json_bytes(value) == json_bytes(dict(reversed(list(value.items()))))
    assert json.loads(path.read_bytes()) == value
    with pytest.raises(FileExistsError): write_json(path, value, exclusive=True)
    with pytest.raises(ValueError): write_json(tmp_path/'nonfinite.json', {'x': float('nan')})
    assert not (tmp_path/'nonfinite.json').exists()


def test_git_clean_filter_preserves_future_artifact_bytes(tmp_path):
    require_git_metadata()
    from gamerel.jsonio import write_json
    path = tmp_path/'data.json'; write_json(path, {'metric': 0.51414740689})
    # Git clean filtering must leave the artifact's exact bytes/hash unchanged.
    actual = subprocess.check_output(['git', '--no-optional-locks', '-c', 'core.autocrlf=true',
                                     'hash-object', '--stdin', '--path=results/future.json'],
                                    input=path.read_bytes(), cwd=ROOT).decode().strip()
    raw = path.read_bytes()
    expected = hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    assert actual == expected


@pytest.mark.parametrize('mutation', ['content', 'newline'])
def test_exact_public_reference_verification_still_rejects_mutation(tmp_path, mutation):
    assert importlib.util.find_spec('gamerel.jsonio') is not None
    from gamerel.jsonio import write_json
    directory = tmp_path/'results'; directory.mkdir()
    child = directory/'child.json'; parent = directory/'parent.json'
    write_json(child, {'metric': 0.51414740689})
    write_json(parent, {'source': {'file': child.name, 'sha256': validation.sha256(child)}})
    def verify():
        sources = Sources(tmp_path, committed=False)
        sources.load('results/parent.json'); sources.verify_public_references()
    verify()
    if mutation == 'content': write_json(child, {'metric': 0.5})
    else: child.write_bytes(child.read_bytes().replace(b'\n', b'\r\n'))
    with pytest.raises(EvidenceError, match='hash mismatch'): verify()
