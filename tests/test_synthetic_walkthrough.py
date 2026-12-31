"""Teaching view must agree with the real implementation on synthetic inputs."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest

from gamerel import data, demo_preparation, validation
from gamerel.data import ITEM, TIME, USER, matrix_from_train
from gamerel.evaluation import evaluate
from gamerel.turbocf import TurboCF
from gamerel.weighting import weights

SCRIPT = Path(__file__).resolve().parents[1]/'examples/synthetic_walkthrough.py'


def load_example():
    spec = importlib.util.spec_from_file_location('synthetic_walkthrough', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_import_is_silent_and_does_not_fit(monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        raise AssertionError('Import fitted a model')
    monkeypatch.setattr(TurboCF, 'fit', forbidden)
    load_example()
    captured = capsys.readouterr()
    assert captured.out == captured.err == ''


@pytest.mark.parametrize('variant', ['W0', 'W1', 'W2', 'W3'])
def test_example_matches_direct_core_calls(variant):
    module = load_example()
    train, valid, traces = module.run_walkthrough()
    users = train[USER].drop_duplicates()
    items = train[ITEM].drop_duplicates()
    # Independent integration route through the existing production functions.
    import pandas as pd
    users, items = pd.Index(users), pd.Index(items)
    values = weights(train, variant)
    history = matrix_from_train(train, users, items, values)
    ownership = matrix_from_train(train, users, items)
    original = TurboCF(alpha=.5, power=1, filter_order=2).fit(history)
    expected = evaluate(original, history, valid, users, items, seen_matrix=ownership,
                        k_values=(2,), batch_size=2, return_per_user=True)
    trace = traces[variant]
    np.testing.assert_array_equal(trace['weights'], values)
    np.testing.assert_allclose(trace['raw_scores'], original.predict(history[:1])[0], rtol=1e-12, atol=1e-12)
    assert trace['metrics'] == expected
    # Check display ranking against the original evaluator's per-user outputs.
    truth = set(valid.loc[valid[USER] == users[0], ITEM])
    hits = [int(item in truth) for item in trace['recommendations']]
    recall = sum(hits)/len(truth)
    dcg = sum(hit/np.log2(rank+2) for rank, hit in enumerate(hits))
    ideal = sum(1/np.log2(rank+2) for rank in range(min(2, len(truth))))
    assert recall == pytest.approx(expected['per_user']['recall@2'][0])
    assert dcg/ideal == pytest.approx(expected['per_user']['ndcg@2'][0])


def test_hand_checked_weights_and_zero_ownership_mask():
    _, _, traces = load_example().run_walkthrough()
    np.testing.assert_array_equal(traces['W0']['weights'], np.ones(11, dtype=np.float32))
    assert traces['W1']['weights'][0] == 0
    assert traces['W1']['weights'][7] == pytest.approx(np.log(2))  # Missing uses train median 60.
    assert traces['W2']['weights'][0] == pytest.approx(.2875)
    assert traces['W2']['weights'][7] == pytest.approx(.525)
    assert traces['W3']['weights'][0] == pytest.approx(.05+.95*(2/17))
    for trace in traces.values():
        assert np.isneginf(trace['masked_scores'][:2]).all()
        assert np.isfinite(trace['raw_scores']).all()
        np.testing.assert_array_equal(trace['masked_scores'][2:], trace['raw_scores'][2:])
        assert not {'oyun_A', 'oyun_B'} & set(trace['recommendations'])


def test_no_dataset_loader_runner_or_demo_selection_is_called(monkeypatch):
    module = load_example()
    def forbidden(*args, **kwargs):
        raise AssertionError('Teaching example attempted a real-data execution path')
    for name in ('read_split', 'read_all', 'load_training', 'load_validation', 'load_splits'):
        monkeypatch.setattr(data, name, forbidden)
    monkeypatch.setattr(validation, 'run_validation', forbidden)
    monkeypatch.setattr(demo_preparation, 'prepare_demo_selection', forbidden)
    train, valid, traces = module.run_walkthrough()
    assert len(train) == 11 and len(valid) == 5 and list(traces) == ['W0', 'W1', 'W2', 'W3']
    assert len(train.loc[train[TIME].isna()]) == 1


def test_deterministic_example_and_explicit_teaching_output(capsys):
    module = load_example()
    first = module.run_walkthrough()[2]
    second = module.run_walkthrough()[2]
    for variant in first:
        np.testing.assert_array_equal(first[variant]['raw_scores'], second[variant]['raw_scores'])
        assert first[variant]['recommendations'] == second[variant]['recommendations']
        assert first[variant]['metrics'] == second[variant]['metrics']
    module.main()
    output = capsys.readouterr().out
    assert 'SYNTHETIC TEACHING EXAMPLE' in output
    assert 'AI' in output and 'Recall@2' in output and 'NDCG@2' in output


def test_w0_fixed_synthetic_teaching_results():
    """Hand-checked teaching results only; these are not research metrics."""
    _, _, traces = load_example().run_walkthrough()
    w0 = traces['W0']
    assert w0['recommendations'] == ['oyun_C', 'oyun_D']
    metrics = w0['metrics']
    assert metrics['per_user']['recall@2'][0] == .5
    assert metrics['per_user']['ndcg@2'][0] == pytest.approx(.613147, rel=0, abs=5e-7)
    assert metrics['recall@2'] == .875
    assert metrics['ndcg@2'] == pytest.approx(.903287, rel=0, abs=5e-7)
