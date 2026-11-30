"""Render aggregate validation JSON to a reviewable report; never load datasets."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    names = ('day1_validation', 'scale_controls', 'turbocf_smoke')
    documents = {name: json.loads((ROOT / 'results' / f'{name}.json').read_text(encoding='utf-8'))
                 for name in names}
    base = documents[names[0]]
    source = ROOT / 'src/gamerel'
    current = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(source.glob('*.py'))}
    for document in documents.values():
        assert document['input_files'] == base['input_files'], 'Input provenance differs'
        assert document['mapping'] == base['mapping'], 'Training mappings differ'
        assert document['source_sha256'] == current, 'Rerun experiments after source changes'
        assert document['evaluation'] == base['evaluation'], 'Evaluation protocol differs'
        assert all(row['metrics']['evaluated_users'] == 50000 for row in document['runs'])
    rows = {row['id']: row for document in documents.values() for row in document['runs']}
    for variant in ('W0', 'W3'):
        a = rows[f'itemknn30_{variant}']['configuration']
        b = rows[f'itemknn100_{variant}']['configuration']
        ignore = {'id', 'n_neighbors'}
        assert {k: v for k, v in a.items() if k not in ignore} == {k: v for k, v in b.items() if k not in ignore}
    lines = ['# Validation results and scale controls', '',
             'ItemKNN neighborhood sensitivity is reported at 30 and 100 neighbors.', '',
             '| Configuration | Recall@20 | NDCG@20 |', '|---|---:|---:|']
    for key in ('itemknn30_W0', 'itemknn30_W3', 'itemknn100_W0', 'itemknn100_W3'):
        m = rows[key]['metrics']; lines.append(f"| {key} | {m['recall@20']:.10f} | {m['ndcg@20']:.10f} |")
    lines += ['', 'The two neighborhood settings change only n_neighbors for each weight variant.',
              'All metrics were measured using the canonical train/validation runner.', '',
              '## Exact comparison settings', '',
              '| Setting | Both configurations |', '|---|---|',
              '| Model | weighted column cosine; Gram/(L2 outer product + 10) |',
              '| Pruning/scoring | stable outgoing top-k rows, zero diagonal, no symmetrization; history @ similarity |',
              '| Arithmetic | float32 weights/similarities/scores; float64 Gram/cosine |',
              '| Users/targets | all 50,000 validation users; 116,314 interactions |',
              '| Candidates | all 2,473 training items, no sampled negatives |',
              '| Mask | independent binary training ownership, including zero-weight owned items |',
              '| Maps/ties | first occurrence in train; stable training-catalog tie order |',
              '| W0 | binary ones |',
              '| W3 | c=60 minutes (unused by percentile), lambda=15, epsilon=0.05; train-only midranks/global CDF |',
              '| Cold handling | exclude/report cold users (0); retain cold-item targets as misses (10) |',
              '| Sole changed model parameter | n_neighbors=30 versus 100 |', '',
              'Full configurations, source/input/mapping hashes, package versions, counts, distributions',
              'and timings are saved in the three JSON files under `../results/`.', '',
              '## Original and calibrated weights', '',
              '| Variant | Min | Mean | Median | Max | Zero weights |', '|---|---:|---:|---:|---:|---:|']
    for key in ('itemknn30_W0', 'itemknn30_W1', 'itemknn30_W1_CAL', 'itemknn30_W2', 'itemknn30_W3'):
        row = rows[key]; d = row['weight_distribution']
        lines.append(f"| {row['configuration']['weight']} | {d['min']:.6f} | {d['mean']:.6f} | {d['quantiles']['0.5']:.6f} | {d['max']:.6f} | {d['zero_count']} |")
    lines += ['', 'W1 is the original proposal log transform. W1_CAL multiplies it by one',
              'training-fitted factor to match W2 mean; neither adds epsilon to W1.',
              'Zero graph weights retain binary ownership masking. See the protocol for fallback cases.', '',
              '## All fixed validation runs', '',
              '| Run | Recall@20 | NDCG@20 | Coverage@20 | Total seconds |', '|---|---:|---:|---:|---:|']
    for document in documents.values():
        for row in document['runs']:
            m = row['metrics']
            lines.append(f"| {row['id']} | {m['recall@20']:.8f} | {m['ndcg@20']:.8f} | {m['coverage_at_max_k']:.6f} | {row['timings_seconds']['total']:.2f} |")
    lines += ['', '## Scale-control conclusions', '']
    for a, b, label in [
        ('itemknn30_W0', 'W0_scaled_fixed_shrink', 'W0 scaled to 0.525 with fixed shrinkage'),
        ('itemknn30_W0', 'W0_scaled_adjusted_shrink', 'W0 scaled with shrinkage adjusted by scale squared'),
        ('itemknn30_W1', 'itemknn30_W1_CAL', 'Original W1 versus W1_CAL at fixed shrinkage'),
        ('itemknn30_W1', 'W1_CAL_adjusted_shrink', 'W1_CAL with calibration-adjusted shrinkage'),
        ('cosine_W1', 'cosine_W1_CAL', 'W1 versus W1_CAL under pure cosine')]:
        delta = rows[b]['metrics']['ndcg@20'] - rows[a]['metrics']['ndcg@20']
        lines.append(f'- {label}: NDCG@20 delta {delta:+.10f}.')
    lines += ['', 'Scale has a measurable effect at fixed shrinkage; the adjusted controls recover',
              'the original aggregate metrics exactly. Pure-cosine W1/W1_CAL metrics also match.',
              'Thus those differences are scale/hyperparameter effects, not a changed weighting shape.',
              'W2/W3 still differ from W0 with pure cosine: global scale alone does not explain',
              'all scheme differences. These fixed diagnostics do not establish statistical significance.', '',
              '## Turbo-CF status and limitations', '',
              'All three CPU filters passed independent small scalar-reference calculations before',
              'the real validation smoke run. This run uses the linear filter, alpha=0.5, power=1,',
              'float64 graph/filter scores, batch size 256, and the same binary mask/catalog/cohort.',
              'W3 has slightly higher Recall@20 but lower NDCG@20 than W0 here. No general improvement',
              'claim follows. Published benchmark reproduction, equal-budget tuning, iALS, peak memory,',
              'group/missingness analyses, significance and final test evaluation remain unfinished.',
              'Recorded wall times are not isolated hardware benchmarks.', '']
    target = ROOT / 'reports/validation_reconciliation.md'
    target.write_text('\n'.join(lines), encoding='utf-8')
    print(f'Wrote report for {len(rows)} validation configurations; source/input/evaluation identities checked.')


if __name__ == '__main__':
    main()
