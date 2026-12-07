from pathlib import Path

import pytest

from gamerel.manuscript import resolve_numbers, check_structure
from gamerel.report_evidence import EvidenceError, build_index

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def evidence():
    return build_index(ROOT, committed=False)


def test_values_and_pointwise_bounds_resolve_from_exact_index_entries(evidence):
    entry = evidence.figure2[0]
    text, refs = resolve_numbers('{{' + entry.id + '::+.6f}} / {{' + entry.id + '@low::+.6f}}', evidence)
    assert text == f'{entry.value:+.6f} / {entry.ci[0]:+.6f}'
    assert len(refs) == 2 and all(r['id'] == entry.id for r in refs)
    assert refs[1]['field'] == entry.interval[0].field


def test_metric_at_k_ids_and_full_manuscript_resolve(evidence):
    entry = evidence.by_id['primary/W0/ndcg@20']
    value, _ = resolve_numbers('{{primary/W0/ndcg@20::.6f}}', evidence)
    assert value == f'{entry.value:.6f}'
    text, refs = resolve_numbers((ROOT/'docs/intermediate_report_skeleton.md').read_text(encoding='utf-8'), evidence)
    assert len(refs) > 80 and '{{' not in text


@pytest.mark.parametrize('token', ['{{missing-entry::.6f}}', '{{data/train_users::bad}}',
                                  '{{data/train_users@low::.6f}}', '{{data/train_users}}'])
def test_invalid_or_missing_numerical_evidence_fails_visibly(evidence, token):
    with pytest.raises(EvidenceError): resolve_numbers(token, evidence)


def test_document_keeps_sections_figures_citations_and_provenance():
    source = (ROOT/'docs/intermediate_report_skeleton.md').read_text(encoding='utf-8')
    info = check_structure(source, ROOT/'docs')
    assert info['sections'] == ['Abstract', 'Introduction', 'Related Work', 'Proposed Work',
                                'Experimental Results', 'Conclusion', 'References']
    assert info['figures'] == 3 and info['references'] == 8


@pytest.mark.parametrize('mutation', ['duplicate_figure', 'missing_reference', 'missing_section'])
def test_document_checks_reject_broken_structure(mutation):
    source = (ROOT/'docs/intermediate_report_skeleton.md').read_text(encoding='utf-8')
    if mutation == 'duplicate_figure': source = source.replace('Figure 2.', 'Figure 1.')
    elif mutation == 'missing_reference': source = source.replace('## Introduction', 'Unsupported [99].\n\n## Introduction')
    else: source = source.replace('## Conclusion', '## Discussion')
    with pytest.raises(EvidenceError): check_structure(source, ROOT/'docs')
