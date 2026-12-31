"""AI-assisted synthetic teaching example, not a research experiment runner.

Construct in-memory data and call existing gamerel functions to show scores,
ownership masking, and metrics. No Steam files, configurations, or real users.
"""
import numpy as np
import pandas as pd

from gamerel.data import ITEM, TIME, USER, check_integrity, matrix_from_train
from gamerel.evaluation import evaluate
from gamerel.turbocf import TurboCF
from gamerel.weighting import weights


def synthetic_data():
    """Return four synthetic users and six games, keeping zero and missing distinct."""
    train = pd.DataFrame([
        ('oyuncu_1', 'oyun_A', 0), ('oyuncu_1', 'oyun_B', 60),
        ('oyuncu_2', 'oyun_A', 120), ('oyuncu_2', 'oyun_C', 60), ('oyuncu_2', 'oyun_D', 30),
        ('oyuncu_3', 'oyun_B', 180), ('oyuncu_3', 'oyun_C', 0), ('oyuncu_3', 'oyun_E', np.nan),
        ('oyuncu_4', 'oyun_D', 240), ('oyuncu_4', 'oyun_E', 120), ('oyuncu_4', 'oyun_F', 30),
    ], columns=[USER, ITEM, TIME])
    valid = pd.DataFrame([
        ('oyuncu_1', 'oyun_C', 15), ('oyuncu_1', 'oyun_E', 0),
        ('oyuncu_2', 'oyun_B', 30), ('oyuncu_3', 'oyun_A', 60), ('oyuncu_4', 'oyun_C', 10),
    ], columns=[USER, ITEM, TIME])
    return train, valid


def run_walkthrough():
    """Apply W0–W3 to the same data; the existing evaluator computes metrics."""
    train, valid = synthetic_data()
    check_integrity({'train': train, 'valid': valid})
    users = pd.Index(pd.unique(train[USER]))
    items = pd.Index(pd.unique(train[ITEM]))
    ownership = matrix_from_train(train, users, items)
    traces = {}
    for variant in ('W0', 'W1', 'W2', 'W3'):
        interaction_weights = weights(train, variant)
        history = matrix_from_train(train, users, items, interaction_weights)
        model = TurboCF(alpha=.5, power=1, filter_order=2).fit(history)
        raw_scores = model.predict(history[:1])[0]

        # Display the first synthetic user; this view does not compute metrics.
        masked_scores = raw_scores.copy()
        masked_scores[ownership[0].indices] = -np.inf
        eligible = np.flatnonzero(np.isfinite(masked_scores))
        order = eligible[np.argsort(-masked_scores[eligible], kind='stable')[:2]]
        recommendations = items[order].tolist()

        metrics = evaluate(model, history, valid, users, items, seen_matrix=ownership,
                           k_values=(2,), batch_size=2, return_per_user=True)
        traces[variant] = {'weights': interaction_weights, 'items': items.tolist(),
                           'raw_scores': raw_scores, 'masked_scores': masked_scores,
                           'recommendations': recommendations, 'metrics': metrics}
    return train, valid, traces


def main():
    print('SYNTHETIC TEACHING EXAMPLE — AI-assisted; not actual Steam research findings.')
    train, valid, traces = run_walkthrough()
    print('\n1. Synthetic interactions (minutes; NaN = missing, 0 = observed zero):')
    print(train.to_string(index=False))
    print('\nSynthetic validation targets (duration is not used as a relevance weight):')
    print(valid.to_string(index=False))
    weighted = train.copy()
    for variant, trace in traces.items():
        weighted[variant] = trace['weights']
    print('\n2. W0–W3 weights from the existing weights function:')
    print(weighted.to_string(index=False, float_format=lambda value: f'{value:.6f}'))
    for variant, trace in traces.items():
        print(f'\n3–4. {variant}: scores and ownership mask for the first synthetic user:')
        view = pd.DataFrame({'item': trace['items'], 'raw_score': trace['raw_scores'],
                             'masked_score': trace['masked_scores']})
        print(view.to_string(index=False, float_format=lambda value: f'{value:.6f}'))
        print('Displayed top-2:', ', '.join(trace['recommendations']))
        metrics = trace['metrics']
        print(f"5. Existing evaluator: Recall@2={metrics['recall@2']:.6f}, NDCG@2={metrics['ndcg@2']:.6f}")
        detail = pd.DataFrame({'user': pd.unique(train[USER]),
                               'Recall@2': metrics['per_user']['recall@2'],
                               'NDCG@2': metrics['per_user']['ndcg@2']})
        print(detail.to_string(index=False, float_format=lambda value: f'{value:.6f}'))
        print('These metrics are macro means over four synthetic users, not actual Steam research findings.')
    print('\nThis example is not G3b/G4 and does not alter production code or recorded experiments.')


if __name__ == '__main__':
    main()
