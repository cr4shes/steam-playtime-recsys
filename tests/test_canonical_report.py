from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]


def main_source():
    return (ROOT/'report/main.tex').read_text(encoding='utf-8')


def test_main_has_factual_nonempty_summary_without_a_dangling_s1_requirement():
    source=main_source()
    after=source.split(r'\SameUserTargetsFigure',1)[1]
    assert 'Conditional nonempty-user means' in after
    for category in ('engaged','below_or_zero','missing'):
        key='/'.join(('disjoint',category,'nonempty_user_metrics','ndcg@20','difference_W2_minus_W0'))
        assert r'\Num{'+key+'}{+.6f}' in after
        assert r'\Num{'+key+'@users}{,d}' in after
    assert 'Supplementary Table S1 reports' not in source
    assert 'Supplementary Table~S1' not in (ROOT/'report/figures.tex').read_text(encoding='utf-8')
    assert r'\input{nonempty_targets.tex}' not in source


def test_only_descriptive_values_change_precision():
    source=main_source()
    assert r'\Num{primary/W2/ndcg@20}{.4f}' in source
    assert r'\Num{baseline/mostpopular_W0/recall@20}{.4f}' in source
    assert r'\Num{alpha/e05_W0_a03/ndcg@20}{.4f}' in source
    assert r'\Num{alpha/selected-W3-minus-W2}{.6f}' in source
    assert r'\Num{lambda/0/ndcg@20}{.6f}' in source
    assert r'\Num{spectrum/W0/07/maximum_eigenvalue}{.2f}' in source
    assert r'\Num{spectrum/W0/07/dominant_second_order_response}{.1f}' in source
    assert r'\Num{spectrum/W0/05/maximum_eigenvalue}{.2f}' in source
    abstract=re.search(r'\\begin\{abstract\}(.*?)\\end\{abstract\}',source,re.S)[1]
    assert r'\Num{primary/W0/ndcg@20}{.4f}' in abstract


def test_documentation_declares_one_canonical_source():
    readme=(ROOT/'report/README.md').read_text(encoding='utf-8')
    assert 'canonical' in readme.lower() and 'report/main.tex' in readme
    assert 'historical/provisional' in readme
    assert (ROOT/'report/STUDENT_REVISION.md').is_file()
