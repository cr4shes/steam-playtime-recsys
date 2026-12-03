"""Prepare equal-budget Turbo-CF grids without launching experiments."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import itertools
import json
from pathlib import Path

from .validation import _effective_runs, run_validation, save_validation_result


def expand_grid(grid):
    allowed = {'data_dir', 'evaluation', 'core_variants', 'sensitivity_variants',
               'alpha', 'power', 'filters', 'weight_parameters'}
    if set(grid) - allowed:
        raise ValueError('Unknown grid keys')
    if grid.get('core_variants') != ['W0', 'W1', 'W2', 'W3']:
        raise ValueError('Core arms must explicitly be W0/W1/W2/W3 in canonical order')
    variants = grid['core_variants'] + grid.get('sensitivity_variants', [])
    if 'W1_CAL' in variants:
        raise ValueError('Constant-rescaling W1_CAL is redundant for Turbo-CF; no repeated arm')
    if len(set(variants)) != len(variants) or any(v not in {'W0', 'W1', 'W2', 'W3', 'W1_EPS'} for v in variants):
        raise ValueError('Invalid or duplicate weight arms')
    for name in ('alpha', 'power', 'filters'):
        values = grid.get(name)
        if not isinstance(values, list) or not values or len(set(values)) != len(values):
            raise ValueError(f'Empty or duplicate {name} grid points')
    parameters = grid.get('weight_parameters', {})
    if set(parameters) - {'c_minutes', 'lambda', 'epsilon', 'w1_floor'}:
        raise ValueError('Unknown weight parameters')
    runs = []
    for variant, alpha, power, order in itertools.product(variants, grid['alpha'], grid['power'], grid['filters']):
        index = len(runs)
        runs.append({'id': f'{variant}_grid{index:03d}', 'model': 'turbocf', 'weight': variant,
                     'alpha': alpha, 'power': power, 'filter_order': order, **parameters})
    config = {'data_dir': grid['data_dir'], 'evaluation': grid.get('evaluation', {}), 'runs': runs}
    _effective_runs(config)
    return config


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--execute', action='store_true', help='Reserved; disabled until per-run resource guards are available')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    grid = json.loads(args.config.read_text(encoding='utf-8'))
    config = expand_grid(grid)
    plan = {'mode': 'execute' if args.execute else 'plan_only_no_data_loading',
            'run_count': len(config['runs']), 'budget_by_variant': dict(Counter(r['weight'] for r in config['runs'])),
            'expanded_config_sha256': hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()}
    print(json.dumps(plan, indent=2), flush=True)
    if not args.execute:
        if args.output is not None:
            raise ValueError('--output is only accepted with --execute; planning writes no result files')
        return 0
    raise ValueError('Sweep execution is disabled until per-run timeout/memory guards are implemented; planning only')


if __name__ == '__main__':
    raise SystemExit(main())
