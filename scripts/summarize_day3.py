"""Build the RQ1 preliminary table from public validation records; no data loading."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def render(registry: Path) -> str:
    result = json.loads(registry.read_text(encoding='utf-8'))
    rows = result['runs']
    expected = {(weight, order) for weight in ('W0', 'W1', 'W2', 'W3') for order in (1, 2, 3)}
    actual = [(r['configuration']['weight'], r['configuration']['filter_order']) for r in rows]
    if result['status'] != 'complete' or len(actual) != 12 or set(actual) != expected:
        raise ValueError('A complete 12-run primary comparison is required')
    if result['evaluation']['split'] != 'valid' or result['evaluation']['k_values'] != [10, 20]:
        raise ValueError('Expected validation Recall/NDCG@10/20')
    fixed = {'model': 'turbocf', 'alpha': 0.5, 'power': 1, 'c_minutes': 60,
             'lambda': 15, 'epsilon': 0.05, 'weight_scale': 1}
    if (result['limits'] != {'per_run_timeout_seconds': 120, 'per_run_memory_limit_mib': 1792}
            or result['data']['train_items'] != 2473 or result['cohort']['count'] != 50000
            or result['evaluation']['batch_size'] != 256):
        raise ValueError('Unexpected resource/data/evaluation configuration')
    for row in rows:
        if any(row['configuration'][key] != value for key, value in fixed.items()):
            raise ValueError('Unexpected model or weight parameters')
        if not row['bounded_run']['resource_gate']['passed']:
            raise ValueError('A run failed its resource gate')
        if row['per_user_artifact']['cohort'] != result['cohort']:
            raise ValueError('User cohort differs')
        target = registry.parent / row['run_artifact']['file']
        if hashlib.sha256(target.read_bytes()).hexdigest() != row['run_artifact']['sha256']:
            raise ValueError('Public run artifact changed')
    names = {1: 'linear', 2: 'second-order', 3: 'cubic'}
    lines = ['# RQ1 preliminary controlled Turbo-CF comparison', '',
             f'Public registry: [{registry.name}](../results/{registry.name}).',
             'Validation only; no statistical significance is claimed.', '',
             'Fixed alpha=0.5, power=1, c=60 minutes, lambda=15, epsilon=0.05,',
             'batch size=256 and K={10,20}. Each W0–W3 arm receives three filters.',
             'All runs use identical source/input/mapping hashes, 50,000 warm validation',
             'users, 2,473 training-catalog candidates, independent binary ownership',
             'masking and stable training-catalog tie breaking. Cold-item targets remain',
             'misses. Coverage@20 is distinct recommended items / 2,473.', '',
             'Wall time includes fresh-process startup, data loading and output. Peak',
             'working set and peak private commit are different Windows memory measures.',
             'Private peak below is the maximum of sampled private memory and OS peak',
             'pagefile usage, including the final worker snapshot.', '',
             '| Weight | Filter | Recall@20 | NDCG@20 | Coverage@20 | Wall s | Peak working set MiB | Peak private MiB |',
             '|---|---|---:|---:|---:|---:|---:|---:|']
    for row in rows:
        cfg = row['configuration'];metrics = row['metrics'];b = row['bounded_run'];gate = b['resource_gate']
        private = max(gate['sampled_peak_private_bytes'], b['os_memory']['peak_pagefile_usage_bytes'])
        lines.append(f"| {cfg['weight']} | {names[cfg['filter_order']]} | {metrics['recall@20']:.6f} | "
                     f"{metrics['ndcg@20']:.6f} | {metrics['coverage_at_max_k']:.6f} | "
                     f"{gate['parent_wall_seconds']:.3f} | {b['os_memory']['peak_working_set_bytes']/2**20:.2f} | {private/2**20:.2f} |")
    lines += ['', '## Strongest filter within each arm', '',
              'Selection uses validation NDCG@20; an exact tie chooses the lower filter order.', '',
              '| Weight | Filter | Recall@20 | NDCG@20 | Coverage@20 |', '|---|---|---:|---:|---:|']
    best = []
    for weight in ('W0', 'W1', 'W2', 'W3'):
        row = max((r for r in rows if r['configuration']['weight'] == weight),
                  key=lambda r: (r['metrics']['ndcg@20'], -r['configuration']['filter_order']))
        best.append(row);m = row['metrics'];order = row['configuration']['filter_order']
        lines.append(f"| {weight} | {names[order]} | {m['recall@20']:.6f} | {m['ndcg@20']:.6f} | {m['coverage_at_max_k']:.6f} |")
    winner = max(best, key=lambda r: r['metrics']['ndcg@20'])
    lines += ['', f"The highest observed NDCG@20 is {winner['configuration']['weight']} with the "
              f"{names[winner['configuration']['filter_order']]} filter. This describes this fixed-parameter validation comparison only.", '',
              '## Interpretation and limitations', '',
              'W1 remains the original log(1+t/60) baseline. Its 59,483 zero-minute',
              'interactions receive zero graph weight: 3,549,464 of 3,608,947 observed',
              'training interactions enter its weighted graph. Binary seen-item masking',
              'still includes every owned training item. The 1,314,514 missing durations',
              'use the observed global training median before the log transform.',
              'W1 leaves 38 training users and 9 training items with zero total weight;',
              'these stay in the common mapping/catalog rather than being removed.',
              'W0/W2/W3 retain all observed training interactions. W1_EPS=max(W1,0.05)',
              'is a separate sensitivity variant; it was not run in this primary comparison.',
              'The W1 comparison therefore includes a support difference as well as a',
              'weight-shape difference. W1_CAL is omitted as a redundant global scale arm.', '',
              'Each primary run has a 120-second and 1792 MiB ceiling. The initial 4096 MiB',
              '[preflight](../results/day3_primary_comparison.json) was refused before',
              'data loading because it exceeded half the available physical RAM;',
              'its zero-run record is preserved. A subsequent',
              '[2048 MiB attempt](../results/day3_primary_comparison_2048mib.json) passed',
              'two W0 runs before the same available-RAM preflight blocked the third.',
              'Both diagnostic runs remain saved and are excluded from this table.',
              'The complete primary batch was restarted with the same 1792 MiB limit',
              'for all 12 configurations; no model or weight parameters changed.', '',
              'Full configurations, four train/validation file hashes, environment,',
              'phase timings and source digests are in the registry and referenced run JSON.',
              'User-aligned sidecars remain outside Git under',
              '`_internal_project_records/Day03/paired_metrics/primary_1792mib/`; public records contain',
              'relative references, SHA-256 hashes and one shared cohort digest.', '',
              'No real held-out test data, broad hyperparameter search, iALS or paired',
              'significance analysis was used. Runtime numbers are single local observations,',
              'not repeated hardware benchmarks. RQ2 group effects and W1_EPS comparisons',
              'remain separate follow-up work.', '']
    return '\n'.join(lines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--registry', type=Path, default=Path('results/day3_primary_comparison_1792mib.json'))
    parser.add_argument('--output', type=Path, default=Path('reports/rq1_preliminary.md'))
    args = parser.parse_args()
    text = render(args.registry)
    args.output.write_text(text, encoding='utf-8')
    print(f'Saved {args.output} from 12 public run records; no datasets or private sidecars loaded')
