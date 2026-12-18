from pathlib import Path
import re

import pytest

from gamerel.latex_report import generate_numbers, validate_project
from gamerel.report_evidence import EvidenceError, build_index

ROOT=Path(__file__).resolve().parents[1]


def test_explicit_aggregate_only_check_supports_a_history_free_source_export():
    import subprocess
    import sys
    before=(ROOT/'report/numbers.tex').read_bytes()
    result=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/build_ieeetran_report.py'),
                           '--check','--aggregate-only'],capture_output=True,text=True,cwd=ROOT)
    assert result.returncode==0, result.stderr
    assert (ROOT/'report/numbers.tex').read_bytes()==before


@pytest.fixture(scope='module')
def evidence():
    return build_index(ROOT, committed=False)


def test_raw_precision_is_retained_separately_from_readable_display(evidence):
    data=generate_numbers(evidence, [r'\Num{primary/W0/ndcg@20}{.6f}'])
    text=data.decode()
    value=evidence.by_id['primary/W0/ndcg@20'].value
    assert repr(value) in text and format(value,'.6f') in text
    assert 'ReportRaw:' in text and 'ReportDisplay:' in text
    assert 'results/dec04_validation.json' in text


def test_small_differences_and_saved_ci_bounds_keep_six_decimals(evidence):
    key='disjoint/missing/nonempty_user_metrics/ndcg@20/difference_W2_minus_W0'
    data=generate_numbers(evidence,[r'\Num{'+key+r'}{+.6f} \Num{'+key+r'@low}{+.6f}']).decode()
    assert format(evidence.by_id[key].value,'+.6f') in data
    assert format(evidence.by_id[key].ci[0],'+.6f') in data


@pytest.mark.parametrize('source',[r'\Num{not-saved}{.6f}',r'\Num{primary/W0/ndcg@20}{invalid}',
                                    r'\Num{data/train_users@low}{.6f}'])
def test_invalid_required_numbers_fail_visibly(evidence,source):
    with pytest.raises(EvidenceError):generate_numbers(evidence,[source])


def test_generated_macros_are_deterministic_and_unique(evidence):
    source=r'\Num{data/train_users}{,d}'
    first=generate_numbers(evidence,[source,source])
    assert first==generate_numbers(evidence,[source,source])
    assert first.decode().count(r'\csname ReportDisplay:data/train_users:,d\endcsname')==1


def test_revision_support_definitions_resolve_to_authoritative_evidence(evidence):
    from gamerel.latex_report import REVISION_NUMBERS
    point = evidence.figure2[1]
    expected = {(f'primary/{arm}/coverage_at_max_k', '.4f')
                for arm in ('W0', 'W1', 'W2', 'W3', 'GLOBAL')}
    expected |= {(point.id + suffix, '+.6f') for suffix in ('', '@low', '@high')}
    assert set(REVISION_NUMBERS) == expected
    data = generate_numbers(evidence, [], extra_requests=REVISION_NUMBERS).decode()
    for arm in ('W0', 'W1', 'W2', 'W3', 'GLOBAL'):
        entry = evidence.by_id[f'primary/{arm}/coverage_at_max_k']
        assert r'ReportRaw:' + entry.id + r'\endcsname{' + repr(entry.value) + '}' in data
        assert format(entry.value, '.4f') in data
    for suffix, value in zip(('', '@low', '@high'), (point.value, *point.ci)):
        assert r'ReportRaw:' + point.id + suffix + r'\endcsname{' + repr(value) + '}' in data
        assert format(value, '+.6f') in data


def test_extra_requests_merge_deterministically_with_manuscript_usages(evidence):
    key = 'primary/W0/coverage_at_max_k'
    source = r'\Num{' + key + '}{.4f}'
    requested = [(key, '.4f'), (key, '.4f')]
    assert generate_numbers(evidence, [source], extra_requests=requested) == generate_numbers(evidence, [source])


@pytest.mark.parametrize('key,spec', [
    ('spectrum/W0/07/maximum_eigenvalue', '.2f'),
    ('spectrum/W0/07/dominant_second_order_response', '.1f'),
    ('spectrum/W0/05/maximum_eigenvalue', '.2f'),
])
def test_spectral_display_is_concise_without_rounding_raw_values(evidence, key, spec):
    data = generate_numbers(evidence, [r'\Num{' + key + '}{' + spec + '}']).decode()
    value = evidence.by_id[key].value
    assert r'ReportRaw:' + key + r'\endcsname{' + repr(value) + '}' in data
    assert r'ReportDisplay:' + key + ':' + spec + r'\endcsname{' + format(value, spec) + '}' in data


def test_project_uses_conference_mode_and_preserves_primary_figure_and_citation_integrity():
    status=validate_project(ROOT/'report')
    assert status['figures']==3 and status['references']==8
    assert status['academic_revision_comments']==3
    main=(ROOT/'report/main.tex').read_text(encoding='utf-8')
    assert r'\documentclass[conference]{IEEEtran}' in main
    assert 'W2 > GLOBAL > W1' in main
    assert not re.search(r'(?m)^[^%\n]*(?:awaiting student|Student-review|pending student)',main)
    for label in ('graph','filters'):
        block=main.split(r'\label{eq:'+label+'}',1)[1].split(r'\end{equation}',1)[0]
        assert block.count(r'\\')>=2, 'Keep long graph/filter equations on separate aligned rows'


@pytest.mark.parametrize('category,users',[('engaged',21223),('below_or_zero',7733),('missing',6349)])
def test_supplement_uses_its_own_nonempty_user_denominators(evidence,category,users):
    point=evidence.by_id[f'disjoint/{category}/nonempty_user_metrics/ndcg@20/difference_W2_minus_W0']
    assert point.users==users
    source=(ROOT/'report/nonempty_targets.tex').read_text(encoding='utf-8')
    assert point.id+'@users' in source and point.id+'@low' in source and point.id+'@high' in source


@pytest.mark.parametrize('suffix',['.tex','.bib','.cls','.bst'])
@pytest.mark.parametrize('kind',['windows','unix'])
def test_latex_and_bibliography_sources_are_privacy_scanned(tmp_path,suffix,kind):
    from gamerel.privacy import scan_public_files
    relative=Path('report/example'+suffix)
    (tmp_path/relative).parent.mkdir()
    machine_path=(chr(67)+':'+chr(92)+'lab'+chr(92)+'data' if kind=='windows'
                  else '/'+'home'+'/'+'lab'+'/'+'data')
    (tmp_path/relative).write_text('configuration='+machine_path,encoding='utf-8')
    assert any(r['kind']=='absolute_local_path' for r in scan_public_files(tmp_path,[relative]))


def test_portable_dataset_placeholders_are_accepted_in_tex(tmp_path):
    from gamerel.privacy import scan_public_files
    relative=Path('report/example.tex');(tmp_path/relative).parent.mkdir()
    (tmp_path/relative).write_text('% data/raw or ${CPGREC_DATA_DIR}',encoding='utf-8')
    assert scan_public_files(tmp_path,[relative])==[]
