import json
import subprocess
import sys
import shutil
from pathlib import Path

import pytest

from gamerel.validation import run_validation

FIXTURES = Path(__file__).parent / 'fixtures'
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(params=['source_zip', 'steam-playtime-recsys-main'])
def gitless_project(tmp_path, monkeypatch, request):
    """A real temporary source-tree copy, with no Git metadata/binary available."""
    import gamerel.validation as validation
    copied = tmp_path/request.param; copied.mkdir()
    for name in ('pyproject.toml', 'README.md'):
        shutil.copy2(ROOT/name, copied/name)
    (copied/'src/gamerel').mkdir(parents=True)
    for source in (ROOT/'src/gamerel').glob('*.py'):
        shutil.copy2(source, copied/'src/gamerel'/source.name)
    for name in ('train_game.txt', 'train_time.txt', 'valid_data/valid_game.txt', 'valid_data/valid_time.txt'):
        target = copied/'tests/fixtures'/name; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(FIXTURES/name, target)
    original = validation.subprocess.check_output
    def without_git(command, *args, **kwargs):
        if Path(command[0]).stem.lower() == 'git':raise FileNotFoundError('Git unavailable in source ZIP')
        return original(command, *args, **kwargs)
    monkeypatch.setattr(validation.subprocess, 'check_output', without_git)
    return copied


def zip_configuration():
    return {'data_dir': 'tests/fixtures', 'runs': [{'id': 'zip_synthetic', 'model': 'ials',
        'weight': 'W1', 'factors': 2, 'iterations': 1, 'confidence_calibration': 'mean_observed'}]}


def test_gitless_source_tree_runs_verified_synthetic_fixture(gitless_project):
    import gamerel.validation as validation
    result = validation.run_validation(zip_configuration(), base_dir=gitless_project)
    assert result['data']['train_interactions'] == 6 and result['runs'][0]['metrics']['evaluated_users'] == 2
    assert result['code_revision']['head'] is None and result['code_revision']['dirty'] is None
    assert result['requested_configuration']['data_dir'] == 'tests/fixtures'
    assert result['requested_configuration_path_base'] == 'repository_root'
    assert validation.repository_root(gitless_project) is None  # no invented Git membership
    assert validation.repository_root(gitless_project/'src/gamerel', allow_source_layout=True) == gitless_project


@pytest.mark.parametrize('name', ['train_game.txt', 'train_time.txt', 'valid_data/valid_game.txt', 'valid_data/valid_time.txt'])
def test_gitless_allowed_fixture_path_still_rejects_any_modified_content(gitless_project, monkeypatch, name):
    import gamerel.validation as validation
    fixture = gitless_project/'tests/fixtures'/name
    fixture.write_bytes(fixture.read_bytes()+b'\n')
    def forbidden(*args, **kwargs):raise AssertionError('Modified fixture must not load')
    monkeypatch.setattr(validation, 'load_validation', forbidden)
    with pytest.raises(ValueError, match='guard'):
        validation.run_validation(zip_configuration(), base_dir=gitless_project)


def test_gitless_arbitrary_dataset_location_is_not_a_synthetic_exemption(gitless_project, monkeypatch):
    import gamerel.validation as validation
    other = gitless_project/'other_dataset'
    shutil.copytree(gitless_project/'tests/fixtures', other)
    original = validation.sha256
    def guarded(path):
        assert not path.is_relative_to(other), 'Location check must precede dataset reads'
        return original(path)
    monkeypatch.setattr(validation, 'sha256', guarded)
    cfg = zip_configuration(); cfg['data_dir'] = str(other)
    with pytest.raises(ValueError, match='guard'):
        validation.run_validation(cfg, base_dir=gitless_project)


@pytest.mark.parametrize('marker', ['README.md', 'src/gamerel/ials.py', 'project_name'])
def test_source_layout_fallback_requires_recognizable_project_markers(gitless_project, marker):
    import gamerel.validation as validation
    if marker == 'project_name':
        p = gitless_project/'pyproject.toml'
        p.write_text(p.read_text().replace('steam-playtime-recsys', 'unrelated-project'))
    else:(gitless_project/marker).unlink()
    assert validation.repository_root(gitless_project, allow_source_layout=True) is None
    assert not validation._bundled_ials_fixture(gitless_project/'tests/fixtures', gitless_project)


def test_source_layout_fallback_does_not_override_available_git_membership(gitless_project, monkeypatch):
    import gamerel.validation as validation
    git_root = gitless_project.parent
    monkeypatch.setattr(validation.subprocess, 'check_output', lambda *args, **kwargs: str(git_root)+'\n')
    assert validation.repository_root(gitless_project, allow_source_layout=True) == git_root


def configuration():
    return {'data_dir': str(FIXTURES.resolve()),
            'evaluation': {'k_values': [10, 20], 'batch_size': 2},
            'runs': [{'id': 'pop', 'model': 'mostpopular', 'weight': 'W0'},
                     {'id': 'knn', 'model': 'itemknn', 'weight': 'W3', 'n_neighbors': 2}]}


def test_runner_records_effective_config_hashes_and_no_test_access(monkeypatch):
    import gamerel.data as data
    original = data.read_split
    accessed = []

    def guarded(folder, split):
        accessed.append(split)
        assert split in ('train', 'valid')
        return original(folder, split)

    monkeypatch.setattr(data, 'read_split', guarded)
    result = run_validation(configuration())
    assert accessed == ['train', 'valid']
    assert len(result['input_files']) == 4
    assert all(len(row['sha256']) == 64 for row in result['input_files'])
    assert result['evaluation']['candidate_catalog'] == 'all_training_items'
    assert result['evaluation']['seen_mask'] == 'independent_binary_training_ownership'
    assert result['runs'][1]['configuration']['shrink'] == 10
    assert result['runs'][1]['configuration']['c_minutes'] == 60
    assert result['runs'][1]['configuration']['lambda'] == 15
    assert result['runs'][1]['configuration']['epsilon'] == 0.05
    assert result['runs'][1]['timings_seconds']['evaluate'] >= 0
    assert result['source_sha256']


@pytest.mark.parametrize('bad', [{'eval_split': 'test'}, {'surprise': True}])
def test_unknown_or_test_configuration_is_rejected(bad):
    config = configuration(); config.update(bad)
    with pytest.raises(ValueError):
        run_validation(config)


def test_installed_cli_runs_outside_checkout_without_import_workarounds(tmp_path):
    config = tmp_path / 'config.json'; output = tmp_path / 'result.json'
    config.write_text(json.dumps(configuration()), encoding='utf-8')
    completed = subprocess.run([sys.executable, '-I', '-B', '-m', 'gamerel.validation',
                                '--config', str(config), '--output', str(output)],
                               cwd=tmp_path, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    result = json.loads(output.read_text(encoding='utf-8'))
    assert len(result['runs']) == 2
    assert result['runs'][0]['metrics']['evaluated_users'] > 0
