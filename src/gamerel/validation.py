"""One reproducible development runner. It has no test-split option or loader."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .data import SPLIT_FILES, load_validation, matrix_from_train
from .evaluation import evaluate
from .models import ItemKNN, MostPopular
from .turbocf import TurboCF
from .weighting import VARIANTS, weight_summary, weights


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _check_keys(value, allowed, label):
    if not isinstance(value, dict) or set(value) - set(allowed):
        raise ValueError(f'Unsupported {label} configuration keys')


def _effective_runs(config):
    requested = config.get('runs')
    if not isinstance(requested, list) or not requested:
        raise ValueError('At least one validation run is required')
    runs = []
    ids = set()
    defaults = {'model': 'itemknn', 'weight': 'W0', 'n_neighbors': 30, 'shrink': 10.0,
                'c_minutes': 60.0, 'lambda': 15.0, 'epsilon': 0.05,
                'weight_scale': 1.0, 'adjust_shrink_for_scale': False,
                'alpha': 0.5, 'power': 1.0, 'filter_order': 1}
    for row in requested:
        _check_keys(row, {*defaults, 'id'}, 'run')
        run = {**defaults, **row}
        identifier = run.get('id')
        if not isinstance(identifier, str) or not identifier or identifier in ids:
            raise ValueError('Every run needs a unique nonempty string id')
        ids.add(identifier)
        if run['model'] not in ('mostpopular', 'itemknn', 'turbocf') or run['weight'] not in VARIANTS:
            raise ValueError('Unsupported model or weight')
        if run['model'] == 'mostpopular' and (run['weight'] != 'W0' or run['weight_scale'] != 1):
            raise ValueError('MostPopular is defined using binary W0 ownership')
        values = [run[key] for key in ('shrink', 'c_minutes', 'lambda', 'epsilon', 'weight_scale')]
        if not np.isfinite(values).all() or run['weight_scale'] <= 0:
            raise ValueError('Run parameters must be finite; weight_scale must be positive')
        ItemKNN(run['n_neighbors'], run['shrink'])  # validate before accessing data
        TurboCF(run['alpha'], run['power'], run['filter_order'])
        if run['c_minutes'] <= 0 or run['lambda'] < 0 or not 0 < run['epsilon'] < 1:
            raise ValueError('Invalid weight parameters')
        if not isinstance(run['adjust_shrink_for_scale'], bool):
            raise ValueError('adjust_shrink_for_scale must be boolean')
        if run['adjust_shrink_for_scale'] and run['model'] != 'itemknn':
            raise ValueError('Scale-adjusted shrinkage is only defined for ItemKNN')
        runs.append(run)
    return runs


def run_validation(config: dict, *, base_dir: str | Path = '.', progress=False) -> dict:
    _check_keys(config, {'data_dir', 'evaluation', 'runs'}, 'top-level')
    runs = _effective_runs(config)
    evaluation = {'k_values': [10, 20], 'batch_size': 256, **config.get('evaluation', {})}
    _check_keys(evaluation, {'k_values', 'batch_size'}, 'evaluation')
    ks = evaluation['k_values']; batch = evaluation['batch_size']
    if not isinstance(ks, list) or not ks or any(not isinstance(k, int) or k < 1 for k in ks):
        raise ValueError('k_values must be a nonempty list of positive integers')
    if not isinstance(batch, int) or batch < 1:
        raise ValueError('batch_size must be a positive integer')
    if 'data_dir' not in config:
        raise ValueError('data_dir is required')
    data_dir = Path(base_dir) / config['data_dir']
    started = time.perf_counter()
    data = load_validation(data_dir)
    binary = matrix_from_train(data.train, data.users, data.items)
    load_seconds = time.perf_counter() - started
    input_files = []
    for split in ('train', 'valid'):
        for relative in SPLIT_FILES[split]:
            path = data_dir / relative
            input_files.append({'file': relative, 'bytes': path.stat().st_size, 'sha256': sha256(path)})
    package_dir = Path(__file__).parent
    mapping_hash = lambda index: hashlib.sha256('\n'.join(map(str, index)).encode('utf-8')).hexdigest()
    result = {
        'schema_version': 1,
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'purpose': 'Fixed declared validation experiments; no test evaluation or automatic selection',
        'requested_configuration': config,
        'configuration_sha256': hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest(),
        'input_files': input_files,
        'source_sha256': {p.name: sha256(p) for p in sorted(package_dir.glob('*.py'))},
        'environment': {'python': platform.python_version(), 'platform': platform.platform(),
                        'packages': {name: importlib.metadata.version(name) for name in
                                     ('steam-playtime-recsys', 'numpy', 'scipy', 'pandas')}},
        'data': {'train_users': len(data.users), 'train_items': len(data.items),
                 'train_interactions': len(data.train), 'valid_users': int(data.valid.user_id.nunique()),
                 'valid_interactions': len(data.valid),
                 'train_missing_durations': int(data.train.playtime_minutes.isna().sum()),
                 'integrity': data.integrity, 'parse': {k: asdict(v) for k, v in data.parse_reports.items()}},
        'mapping': {'order': 'first_occurrence_in_training',
                    'users_sha256': mapping_hash(data.users), 'items_sha256': mapping_hash(data.items)},
        'evaluation': {**evaluation, 'split': 'valid', 'candidate_catalog': 'all_training_items',
                       'seen_mask': 'independent_binary_training_ownership',
                       'tie_break': 'stable_training_catalog_order', 'aggregation': 'macro_per_warm_user',
                       'cold_user_policy': 'exclude_and_report', 'cold_item_policy': 'retain_as_misses',
                       'relevance': 'all_heldout_interactions_binary'},
        'timings_seconds': {'load_check_and_binary_matrix': load_seconds}, 'runs': [],
    }
    cache = {}
    for run in runs:
        run_start = time.perf_counter()
        key = (run['weight'], run['c_minutes'], run['lambda'], run['epsilon'])
        cached = key in cache
        if not cached:
            w = weights(data.train, key[0], c=key[1], lam=key[2], eps=key[3])
            calibration = 1.0
            if run['weight'] == 'W1_CAL':
                raw = weights(data.train, 'W1', c=key[1], lam=key[2], eps=key[3])
                calibration = float(w.mean(dtype=float) / raw.mean(dtype=float))
            cache[key] = (w, calibration)
        base_weights, calibration = cache[key]
        w = (base_weights * run['weight_scale']).astype(np.float32)
        matrix = matrix_from_train(data.train, data.users, data.items, w)
        actual_shrink = run['shrink']
        if run['adjust_shrink_for_scale']:
            actual_shrink *= (calibration * run['weight_scale']) ** 2
        preparation_seconds = time.perf_counter() - run_start
        fit_start = time.perf_counter()
        if run['model'] == 'mostpopular':
            model = MostPopular().fit(binary)
        elif run['model'] == 'itemknn':
            model = ItemKNN(run['n_neighbors'], actual_shrink).fit(matrix)
        else:
            model = TurboCF(run['alpha'], run['power'], run['filter_order']).fit(matrix)
        fit_seconds = time.perf_counter() - fit_start
        eval_start = time.perf_counter()
        metrics = evaluate(model, matrix, data.valid, data.users, data.items,
                           seen_matrix=binary, k_values=ks, batch_size=batch)
        eval_seconds = time.perf_counter() - eval_start
        actual = {**run, 'shrink': actual_shrink, 'w1_calibration_factor': calibration,
                  'dtype_weights': 'float32', 'dtype_gram': 'float64',
                  'all_duration_statistics_fit_on': 'train'}
        if run['model'] == 'itemknn':
            actual.update(dtype_similarity='float32',
                          similarity='weighted_column_cosine_with_additive_denominator_shrinkage',
                          neighbor_pruning='outgoing_source_item_rows_stable_no_symmetrization',
                          unused_parameters=['alpha', 'power', 'filter_order'])
        elif run['model'] == 'turbocf':
            actual.update(dtype_similarity='float64', similarity='degree_normalized_gram_elementwise_power',
                          neighbor_pruning='none', unused_parameters=['n_neighbors', 'shrink'])
        else:
            actual.update(dtype_similarity='not_applicable', similarity='binary_interaction_counts',
                          neighbor_pruning='none',
                          unused_parameters=['n_neighbors', 'shrink', 'alpha', 'power', 'filter_order'])
        row = {'id': run['id'], 'configuration': actual, 'weight_distribution': weight_summary(w),
               'zero_weight_users': int((np.asarray(matrix.sum(axis=1)).ravel() == 0).sum()),
               'zero_weight_items': int((np.asarray(matrix.sum(axis=0)).ravel() == 0).sum()),
               'weights_reused_from_cache': cached, 'metrics': metrics,
               'timings_seconds': {'prepare_weights_and_matrix': preparation_seconds,
                                   'fit': fit_seconds, 'evaluate': eval_seconds,
                                   'total': time.perf_counter() - run_start}}
        result['runs'].append(row)
        if progress:
            print(json.dumps({'id': run['id'], 'metrics': metrics, 'seconds': row['timings_seconds']['total']}), flush=True)
    result['timings_seconds']['total'] = time.perf_counter() - started
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    config = json.loads(args.config.read_text(encoding='utf-8'))
    result = run_validation(config, base_dir=args.config.resolve().parent, progress=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(f'Saved {len(result["runs"])} validation runs to {args.output}')


if __name__ == '__main__':
    main()
