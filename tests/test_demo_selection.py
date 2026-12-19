"""Synthetic G1 selection and private-writing contracts; no data or scoring."""
import copy
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

from gamerel import demo
from gamerel.jsonio import json_bytes


def test_linear_quantiles_use_all_training_users_not_only_warm_users():
    # Sorted lengths: 0,10,20,30,40,50 -> linear quartiles 12.5,25,37.5.
    lengths = np.array([0, 10, 20, 30, 40, 50])
    warm = np.array([False, True, False, True, True, True])
    result = demo.select_demo_users(lengths, warm)
    assert result['thresholds'] == [12.5, 25.0, 37.5]
    assert result['training_user_count'] == 6 and result['warm_user_count'] == 4
    assert result['selected'] == [
        {'label': 'A', 'training_row': 1, 'history_length': 10},
        {'label': 'B', 'training_row': 3, 'history_length': 30},
        {'label': 'C', 'training_row': 4, 'history_length': 40}]
    assert demo.select_demo_users(lengths, warm) == result
    assert lengths.tolist() == [0, 10, 20, 30, 40, 50]
    assert warm.tolist() == [False, True, False, True, True, True]


def test_nearest_without_replacement_and_ties_use_original_row_order():
    result = demo.select_demo_users([10, 10, 10, 10], [True]*4)
    assert [u['training_row'] for u in result['selected']] == [0, 1, 2]
    # Unsorted rows, equidistant lengths: row order wins over smaller length.
    result = demo.select_demo_users([30, 10, 20, 0, 40], [True, True, False, True, False])
    assert result['thresholds'] == [10.0, 20.0, 30.0]
    assert [u['training_row'] for u in result['selected']] == [1, 0, 3]


@pytest.mark.parametrize('lengths,warm', [
    ([], []), ([1, 2, 3], [False]*3), ([1, 2, 3], [True, True, False]),
    ([1, 2, 3], [True]), ([1, -2, 3], [True]*3),
    ([1.0, 2.0, 3.0], [True]*3), ([True]*3, [True]*3),
    ([1, 2, 3], [0, 1, 2]), ([[1, 2, 3]], [[True]*3]),
    ([1, float('nan'), 3], [True]*3)])
def test_bad_or_undersized_input_fails_closed(lengths, warm):
    with pytest.raises(ValueError):
        demo.select_demo_users(lengths, warm)


def test_selector_never_opens_files_or_accepts_outcome_inputs(monkeypatch):
    import builtins
    def forbidden(*args, **kwargs):
        raise AssertionError('Selection attempted file access')
    monkeypatch.setattr(builtins, 'open', forbidden)
    monkeypatch.setattr(Path, 'open', forbidden)
    result = demo.select_demo_users([1, 4, 8], [True]*3)
    assert [u['training_row'] for u in result['selected']] == [0, 1, 2]
    with pytest.raises(TypeError):
        demo.select_demo_users([1, 4, 8], [True]*3, validation_hits=[1, 0, 1])
    with pytest.raises(TypeError):
        demo.select_demo_users([1, 4, 8], [True]*3, recommendation_scores=[9, 2, 3])


def test_input_fingerprints_cover_unselected_rows_and_membership():
    original = demo.select_demo_users([0, 10, 20, 30, 40, 50], [True]*6)
    changed = demo.select_demo_users([1, 10, 20, 30, 40, 50], [True]*6)
    cohort = demo.select_demo_users([0, 10, 20, 30, 40, 50], [False, True, True, True, True, True])
    assert original['input_sha256']['history_lengths'] != changed['input_sha256']['history_lengths']
    assert original['input_sha256']['warm_mask'] != cohort['input_sha256']['warm_mask']


@pytest.fixture
def provenance():
    # Digests describe synthetic identities only; no Steam IDs or local paths.
    return {'input_files': [{'file': 'synthetic_training', 'sha256': '1'*64},
                            {'file': 'synthetic_validation_membership', 'sha256': '2'*64}],
            'source_sha256': {'demo.py': '3'*64},
            'configuration': {'stage': 'G1', 'dataset': 'synthetic'},
            'mapping': {'order': 'first_occurrence_in_training', 'users_sha256': '4'*64},
            'cohort': {'sha256': '5'*64, 'definition': 'warm_validation_membership_only'},
            'code_revision': {'head': '6'*40, 'dirty': False},
            'environment': {'python': 'synthetic'}}


def test_private_record_is_deterministic_complete_and_exclusive(tmp_path, provenance):
    before = copy.deepcopy(provenance)
    first, second = tmp_path/'one.json', tmp_path/'two.json'
    digest = demo.save_demo_selection([1, 4, 8], [True]*3, first, provenance=provenance)
    assert digest == demo.save_demo_selection([1, 4, 8], [True]*3, second, provenance=provenance)
    assert first.read_bytes() == second.read_bytes()
    assert b'\r\n' not in first.read_bytes()
    record = json.loads(first.read_bytes())
    assert record.pop('selection_sha256') == digest
    assert digest == hashlib.sha256(json_bytes(record)).hexdigest()
    assert record['provenance'] == before and provenance == before
    assert record['configuration_sha256'] == hashlib.sha256(json_bytes(before['configuration'])).hexdigest()
    assert record['selection']['quantile_method'] == 'linear'
    assert record['selection']['tie_break'] == 'ascending_training_row'
    with pytest.raises(FileExistsError):
        demo.save_demo_selection([1, 4, 8], [True]*3, first, provenance=provenance)
    assert first.read_bytes() == second.read_bytes()


@pytest.mark.parametrize('field', ['input_files', 'source_sha256', 'configuration', 'mapping', 'cohort',
                                 'code_revision', 'environment'])
def test_missing_provenance_never_creates_an_artifact(tmp_path, provenance, field):
    provenance.pop(field)
    destination = tmp_path/'absent'/'record.json'
    with pytest.raises(ValueError):
        demo.save_demo_selection([1, 4, 8], [True]*3, destination, provenance=provenance)
    assert not destination.parent.exists()


def test_changed_provenance_changes_record_digest(tmp_path, provenance):
    first = demo.save_demo_selection([1, 4, 8], [True]*3, tmp_path/'one.json', provenance=provenance)
    provenance['input_files'][0]['sha256'] = '7'*64
    second = demo.save_demo_selection([1, 4, 8], [True]*3, tmp_path/'two.json', provenance=provenance)
    assert first != second


def test_public_destination_is_rejected_and_ignored_storage_allowed(tmp_path, provenance):
    # Real disposable Git rules; no staging, commits, original-tree writes or data.
    repo = tmp_path/'repo'; repo.mkdir()
    subprocess.run(['git', 'init', '-q', str(repo)], check=True)
    (repo/'.gitignore').write_text('/'+'results/private/\n')
    public = repo/'reports'/'selection.json'
    with pytest.raises(ValueError, match='private'):
        demo.save_demo_selection([1, 4, 8], [True]*3, public, provenance=provenance)
    assert not public.parent.exists()
    private = repo/'results/private/demo/selection.json'
    demo.save_demo_selection([1, 4, 8], [True]*3, private, provenance=provenance)
    assert subprocess.run(['git', '-C', str(repo), 'check-ignore', '--quiet', str(private)]).returncode == 0
    # Revoking the ignore rule must block a fresh private output.
    (repo/'.gitignore').write_text('# no private permission\n')
    with pytest.raises(ValueError, match='ignored'):
        demo.save_demo_selection([1, 4, 8], [True]*3, private.with_name('other.json'), provenance=provenance)


def test_invalid_cohort_does_not_create_private_directory(tmp_path, provenance):
    target = tmp_path/'not-created'/'selection.json'
    with pytest.raises(ValueError):
        demo.save_demo_selection([1, 4, 8], [True, False, False], target, provenance=provenance)
    assert not target.parent.exists()


def test_selection_record_cannot_pass_public_privacy_scan(tmp_path, provenance):
    from gamerel.privacy import scan_public_files
    private = tmp_path/'private-selection.json'
    demo.save_demo_selection([1, 4, 8], [True]*3, private, provenance=provenance)
    # Simulate an accidental public copy without writing to the real repository.
    public = tmp_path/'reports/selection.json'; public.parent.mkdir()
    public.write_bytes(private.read_bytes())
    assert scan_public_files(tmp_path, [Path('reports/selection.json')]) == [
        {'file': 'reports/selection.json', 'kind': 'private_user_metrics'}]
    record = json.loads(public.read_bytes())
    record.pop('artifact_type')
    public.write_bytes(json_bytes(record))
    assert scan_public_files(tmp_path, [Path('reports/selection.json')]) == [
        {'file': 'reports/selection.json', 'kind': 'private_user_metrics'}]


@pytest.mark.parametrize('section,key', [('input_files', 'sha256'), ('source_sha256', 'demo.py'),
                                       ('mapping', 'users_sha256'), ('cohort', 'sha256')])
def test_malformed_provenance_digest_is_rejected(tmp_path, provenance, section, key):
    if section == 'input_files':
        provenance[section][0][key] = 'not-a-digest'
    else:
        provenance[section][key] = 'not-a-digest'
    with pytest.raises(ValueError):
        demo.save_demo_selection([1, 4, 8], [True]*3, tmp_path/'absent/selection.json', provenance=provenance)
    assert not (tmp_path/'absent').exists()


def test_writer_does_not_call_data_loaders_evaluation_or_model_fit(tmp_path, provenance, monkeypatch):
    from gamerel import data, evaluation, ials, turbocf, validation
    def forbidden(*args, **kwargs):
        raise AssertionError('G1 attempted data loading, evaluation or model fitting')
    for name in ('read_split', 'load_training', 'load_validation', 'read_all'):
        monkeypatch.setattr(data, name, forbidden)
    monkeypatch.setattr(validation, 'run_validation', forbidden)
    monkeypatch.setattr(evaluation, 'evaluate', forbidden)
    # Keep all available fit entry points unusable; no real model is constructed.
    for module in (ials, turbocf):
        for obj in vars(module).values():
            if isinstance(obj, type) and obj.__module__ == module.__name__:
                for name in ('fit', 'predict', 'predict_users'):
                    if hasattr(obj, name):
                        monkeypatch.setattr(obj, name, forbidden)
    demo.save_demo_selection([1, 4, 8], [True]*3, tmp_path/'selection.json', provenance=provenance)


def test_nonfinite_configuration_does_not_leave_an_artifact(tmp_path, provenance):
    provenance['configuration']['invalid'] = float('nan')
    with pytest.raises(ValueError):
        demo.save_demo_selection([1, 4, 8], [True]*3, tmp_path/'absent/selection.json', provenance=provenance)
    assert not (tmp_path/'absent').exists()


def test_private_record_requires_a_scannable_json_filename(tmp_path, provenance):
    with pytest.raises(ValueError, match='JSON'):
        demo.save_demo_selection([1, 4, 8], [True]*3, tmp_path/'absent/selection.txt', provenance=provenance)
    assert not (tmp_path/'absent').exists()
