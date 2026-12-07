import json
from pathlib import Path
import shutil

import pytest

from gamerel.report_evidence import EvidenceError, Ref, Sources, build_index

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def aggregate_sources(tmp_path_factory):
    directory = tmp_path_factory.mktemp('report-aggregate-only')
    for path in (ROOT/'results').rglob('*.json'):
        if 'private' in path.parts or any(p.endswith('_users') for p in path.parts):
            continue
        target = directory/path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(path, target)
    target = directory/'reports/data_audit.json'; target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT/'reports/data_audit.json', target)
    assert not (directory/'data').exists() and not (directory/'results/private').exists()
    return directory


def test_report_figure_inputs_are_reconciled_using_only_public_aggregates(aggregate_sources):
    index = build_index(aggregate_sources, committed=False)
    assert [p.arm for p in index.figure1] == ['W0', 'W1', 'W2', 'W3', 'GLOBAL']
    assert [p.users for p in index.figure2] == [50000, 21223]
    assert [p.users for p in index.figure3] == [21223]*3
    assert [p.targets for p in index.figure3] == [34106, 20717, 21463]
    assert index.figure2[0].value < 0 < index.figure2[1].value
    assert index.figure3[1].value != index.nonempty[1].value
    assert all(not any('test' in str(k).lower() for k in r.keys) for e in index.entries for r in e.references)


@pytest.mark.parametrize('mutation', ['missing_coverage', 'wrong_inputs', 'wrong_alpha', 'wrong_cohort', 'wrong_difference',
                                     'missing_ci', 'wrong_averaging', 'wrong_mask', 'wrong_max_k', 'invalid_metric_range', 'wrong_dataset_count'])
def test_missing_or_contradictory_aggregate_evidence_fails_visibly(aggregate_sources, tmp_path, mutation):
    shutil.copytree(aggregate_sources, tmp_path, dirs_exist_ok=True)
    filename = {'missing_coverage': 'results/dec05_controls/dec05_GLOBAL_1E9.json',
                'wrong_inputs': 'results/dec05_controls/dec05_GLOBAL_1E9.json',
                'wrong_alpha': 'results/dec04_validation.json',
                'wrong_cohort': 'results/engaged_paired/median_A.json',
                'wrong_difference': 'results/dec06_analysis.json', 'missing_ci': 'results/dec06_analysis.json',
                'wrong_averaging': 'results/dec06_analysis.json',
                'wrong_mask': 'results/dec05_controls/dec05_GLOBAL_1E9.json',
                'wrong_max_k': 'results/dec05_controls/dec05_GLOBAL_1E9.json',
                'invalid_metric_range': 'results/dec05_controls/dec05_GLOBAL_1E9.json',
                'wrong_dataset_count': 'reports/data_audit.json'}[mutation]
    path = tmp_path/filename; record = json.loads(path.read_text())
    if mutation == 'missing_coverage': del record['runs'][0]['metrics']['coverage_at_max_k']
    elif mutation == 'wrong_inputs': record['input_files'][0]['sha256'] = 'contradictory'
    elif mutation == 'wrong_alpha': record['runs'][0]['configuration']['alpha'] = .7
    elif mutation == 'wrong_cohort': record['users'] = 50000
    elif mutation == 'wrong_difference': record['partition'][1]['fixed_user_metrics']['ndcg@20']['difference_W2_minus_W0'] = .2
    elif mutation == 'missing_ci': record['partition'][1]['fixed_user_metrics']['ndcg@20']['ci95'].pop()
    elif mutation == 'wrong_averaging': record['partition'][1]['empty_truth_policy'] = 'drop_empty_users'
    elif mutation == 'wrong_mask': record['evaluation']['seen_mask'] = 'weighted_edges_only'
    elif mutation == 'wrong_max_k': record['evaluation']['k_values'] = [10, 50]
    elif mutation == 'invalid_metric_range': record['runs'][0]['metrics']['coverage_at_max_k'] = 1.5
    else: record['splits']['train']['users'] = 1
    path.write_text(json.dumps(record))
    with pytest.raises(EvidenceError): build_index(tmp_path, committed=False)


def test_relevant_values_and_intervals_resolve_to_exact_saved_fields(aggregate_sources):
    index = build_index(aggregate_sources, committed=False)
    raw = json.loads((aggregate_sources/'results/dec06_analysis.json').read_text())
    for point, part in zip(index.figure3, raw['partition']):
        expected = part['fixed_user_metrics']['ndcg@20']
        assert point.value == expected['difference_W2_minus_W0']
        assert point.ci == tuple(expected['ci95'])
    for entry in index.entries:
        assert entry.references and entry.settings_reference
        assert entry.split in {'train', 'valid'}
        assert 'exploratory' in entry.status


def test_raw_and_private_files_cannot_be_evidence_sources(aggregate_sources):
    sources = Sources(aggregate_sources, committed=False)
    for name in ('results/private/example.json', 'data/raw/example.json'):
        with pytest.raises(EvidenceError): sources.load(name)


def test_historical_test_summary_fields_cannot_be_exported(aggregate_sources):
    with pytest.raises(EvidenceError):
        Sources(aggregate_sources, committed=False).number(Ref('reports/data_audit.json', ('splits', 'test', 'users')))


def test_publication_exports_are_deterministic_from_aggregate_only_sources(aggregate_sources):
    import runpy
    generate = runpy.run_path(str(ROOT/'scripts/build_report_evidence.py'), run_name='report_test')['generate']
    index = build_index(aggregate_sources, committed=False)
    first = generate(index); second = generate(index)
    assert first == second and len(first) == 7
    assert sum(k.endswith('.pdf') for k in first) == 3
    assert sum(k.endswith('.png') for k in first) == 3
    assert all(v.startswith(b'%PDF-') for k,v in first.items() if k.endswith('.pdf'))


def test_paired_context_cites_sensitivity_and_control_arm_parameters(aggregate_sources):
    import runpy
    settings = runpy.run_path(str(ROOT/'scripts/build_report_evidence.py'), run_name='context_test')['settings']
    index = build_index(aggregate_sources, committed=False)
    eps = settings(index.by_id['eps-ci/0'])
    assert 'W1_EPS' in eps and 'w1_floor' in eps and 'results/dec04_validation.json' in eps
    control = next(e for e in index.entries if e.section.startswith('12 ') and e.arm == 'W2-GLOBAL')
    assert '1000000000.0' in settings(control)
