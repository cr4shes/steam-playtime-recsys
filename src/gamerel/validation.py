"""One reproducible development runner. It has no test-split option or loader."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import platform
import os
import re
import subprocess
import copy
import time
from dataclasses import asdict
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from .data import SPLIT_FILES, load_validation, matrix_from_train
from .evaluation import evaluate
from .models import ItemKNN, MostPopular
from .turbocf import TurboCF
from .ials import ImplicitALS
from .weighting import VARIANTS, weight_summary, weights, shuffle_w2_weights
from .grouping import observed_playtime_groups, popularity_tail
from .paths import is_local_absolute_path, public_configuration, resolve_data_dir
from .jsonio import write_json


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
                'alpha': 0.5, 'power': 1.0, 'filter_order': 1, 'w1_floor': 0.05, 'permutation_seed':None}
    als_defaults = {'factors': 16, 'regularization': .1, 'iterations': 10, 'beta': 40.,
                    'seed': 0, 'tolerance': None, 'confidence_calibration': 'mean_observed'}
    for row in requested:
        _check_keys(row, {*defaults, *als_defaults, 'id'}, 'run')
        run = {**defaults, **row}
        if run['model'] == 'ials':
            if run['weight_scale'] != 1 or run['weight'] == 'W1_CAL':
                raise ValueError('iALS requires weight_scale=1 and rejects W1_CAL; use explicit confidence calibration')
            run = {**als_defaults, **run}
            ImplicitALS(**{key: run[key] for key in als_defaults})
        elif set(row) & set(als_defaults):
            raise ValueError('iALS settings require model=ials')
        identifier = run.get('id')
        reserved = {'con', 'prn', 'aux', 'nul'} | {f'{p}{i}' for p in ('com', 'lpt') for i in range(1, 10)}
        if not isinstance(identifier, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,79}', identifier) or identifier.casefold() in ids or identifier.casefold() in reserved:
            raise ValueError('Run id must be unique and contain only safe filename characters')
        ids.add(identifier.casefold())
        if run['model'] not in ('mostpopular', 'itemknn', 'turbocf', 'ials') or run['weight'] not in VARIANTS:
            raise ValueError('Unsupported model or weight')
        seed = run['permutation_seed']
        if run['weight']=='W2_SHUF':
            if isinstance(seed,bool) or not isinstance(seed,int) or not 0 <= seed <= 2**32-1:
                raise ValueError('W2_SHUF requires an explicit nonnegative integer permutation_seed')
        elif seed is not None:
            raise ValueError('permutation_seed is only defined for W2_SHUF')
        if run['model'] == 'mostpopular' and (run['weight'] != 'W0' or run['weight_scale'] != 1):
            raise ValueError('MostPopular is defined using binary W0 ownership')
        values = [run[key] for key in ('shrink', 'c_minutes', 'lambda', 'epsilon', 'weight_scale', 'w1_floor')]
        if not np.isfinite(values).all() or run['weight_scale'] <= 0 or run['w1_floor'] <= 0:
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


_ACTIVE_IALS_EXECUTIONS = {}


def _configuration_digest(config):
    return hashlib.sha256(json.dumps(config, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


@contextmanager
def _issue_ials_execution(config_path, approval, *, supervisor_check,
                          purpose='ials_validation', research_approval=None):
    """Issue one opaque, process/config-bound capability after supervisor approval.

    Internal worker API, not a public real-data bypass or an adversarial sandbox.
    No dataset is read here. The token expires on scope exit and on its first use.
    """
    config_path = Path(config_path).resolve()
    raw_config = config_path.read_bytes()
    research=purpose=='ials_research_validation'
    if purpose not in ('ials_validation','ials_research_validation'):
        raise ValueError('Invalid validation guard purpose')
    if (not isinstance(approval, dict) or approval.get('purpose') != purpose
            or approval.get('worker_pid') != os.getpid()
            or approval.get('config_sha256') != hashlib.sha256(raw_config).hexdigest()):
        raise ValueError('Invalid validation guard capability approval')
    preflight = approval.get('resource_preflight')
    supervisor = approval.get('supervisor_pid')
    timeout = approval.get('timeout_seconds')
    ceiling = approval.get('memory_ceiling_bytes')
    if (not isinstance(preflight, dict) or preflight.get('passed') is not True
            or not isinstance(supervisor, int) or isinstance(supervisor, bool)
            or not 0 < supervisor <= 2**32-1 or supervisor == os.getpid()
            or not isinstance(timeout, (int, float)) or isinstance(timeout, bool) or not 0 < timeout <= (150 if research else 120)
            or not isinstance(ceiling, (int, float)) or isinstance(ceiling, bool) or not 0 < ceiling <= 1792*1024**2
            or not isinstance(preflight.get('available_physical_bytes'), int)
            or isinstance(preflight.get('available_physical_bytes'), bool)
            or preflight.get('memory_ceiling_bytes') != ceiling
            or ceiling > preflight.get('available_physical_bytes', 0)//2):
        raise ValueError('Validation guard requires successful bounded resource preflight')
    value = json.loads(raw_config)
    if research:
        from .research import _Approval
        if not isinstance(research_approval,_Approval) or timeout!=150 or ceiling!=1792*1024**2:
            raise ValueError('Research guard requires pinned approval and exact research limits')
        try:supervisor_check(supervisor)
        except OSError as error:raise ValueError('Research guard supervisor is not live') from error
        try:member=value['runs'][0]['id']
        except (KeyError,IndexError,TypeError) as error:raise ValueError('Invalid research member') from error
        if any(approval.get(k)!=v for k,v in research_approval.identity(member).items()):
            raise ValueError('Research guard manifest/scope/member identity mismatch')
        research_approval.verify_member(value,config_path.parent,worker=True)
    token = object()
    context = {'config_path': config_path, 'raw_sha256': approval['config_sha256'],
        'digest': _configuration_digest(value), 'base_dir': config_path.parent,
        'data_dir': resolve_data_dir(value['data_dir'], config_path.parent),
        'worker_pid': os.getpid(), 'supervisor_pid': approval['supervisor_pid'],
        'supervisor_check': supervisor_check, 'approval': copy.deepcopy(approval),
        'purpose':purpose,'research_approval':research_approval}
    _ACTIVE_IALS_EXECUTIONS[token] = context
    try:
        yield value, token
    finally:
        _ACTIVE_IALS_EXECUTIONS.pop(token, None)


@contextmanager
def _guarded_ials_validation(config_path, approval, *, supervisor_check):
    with _issue_ials_execution(config_path,approval,supervisor_check=supervisor_check) as value:
        yield value


@contextmanager
def _guarded_ials_research(config_path, approval, grant, *, supervisor_check):
    with _issue_ials_execution(config_path,approval,supervisor_check=supervisor_check,
            purpose='ials_research_validation',research_approval=grant) as value:
        yield value


def _consume_ials_execution(token, config, base_dir, data_dir):
    try:
        context = _ACTIVE_IALS_EXECUTIONS.pop(token, None)
    except TypeError:
        context = None
    if (context is None or context['worker_pid'] != os.getpid()
            or context['base_dir'] != Path(base_dir).resolve()
            or context['data_dir'] != data_dir.resolve()
            or context['digest'] != _configuration_digest(config)
            or context['raw_sha256'] != sha256(context['config_path'])):
        raise ValueError('Missing, expired or mismatched iALS validation guard capability')
    try:
        context['supervisor_check'](context['supervisor_pid'])
    except OSError as error:
        raise ValueError('Validation guard supervisor exited before data loading') from error
    approval = context['approval']
    identity={}
    if context['research_approval'] is not None:
        grant=context['research_approval']
        member=grant.verify_member(config,base_dir,worker=True)
        identity={**grant.identity(member),'worker_pid':os.getpid(),'supervisor_pid':context['supervisor_pid']}
    return {'purpose': context['purpose'], 'config_sha256': context['raw_sha256'],
        'timeout_seconds': approval['timeout_seconds'],
        'memory_ceiling_bytes': approval['memory_ceiling_bytes'],
        'resource_preflight_passed': True, 'single_use_capability': True,**identity},context['research_approval']


def _evaluation_settings(config):
    evaluation = {'k_values': [10, 20], 'batch_size': 256, 'save_per_user': False,
                  'item_groups': False, 'save_targets': False, 'tail_share': False, **config.get('evaluation', {})}
    _check_keys(evaluation, {'k_values', 'batch_size', 'save_per_user', 'item_groups','save_targets','tail_share'}, 'evaluation')
    ks = evaluation['k_values']; batch = evaluation['batch_size']
    if not isinstance(ks, list) or not ks or any(not isinstance(k, int) or k < 1 for k in ks):
        raise ValueError('k_values must be a nonempty list of positive integers')
    if not isinstance(batch, int) or batch < 1:
        raise ValueError('batch_size must be a positive integer')
    if any(not isinstance(evaluation[key], bool) for key in ('save_per_user', 'item_groups','save_targets','tail_share')):
        raise ValueError('save_per_user and item_groups must be boolean')
    if evaluation['save_per_user'] and 20 not in ks:
        raise ValueError('Per-user output requires Recall@20 and NDCG@20')
    if evaluation['save_targets'] and not (evaluation['save_per_user'] and evaluation['item_groups'] and 20 in ks):
        raise ValueError('Target output requires per-user output, item groups and K=20')
    if evaluation['tail_share'] and 20 not in ks:
        raise ValueError('Tail Share requires K=20')
    return evaluation


def environment_metadata():
    """The same numerical-environment identity for approval and saved results."""
    return {'python': platform.python_version(), 'platform': platform.platform(),
            'cpu_count': os.cpu_count(), 'processor': platform.processor(),
            'thread_environment': {name: os.environ.get(name) for name in
                ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS')},
            'packages': {name: importlib.metadata.version(name) for name in
                ('steam-playtime-recsys', 'numpy', 'scipy', 'pandas')}}


def run_validation(config: dict, *, base_dir: str | Path = '.', progress=False,
                   _execution_capability=None) -> dict:
    _check_keys(config, {'data_dir', 'evaluation', 'runs'}, 'top-level')
    runs = _effective_runs(config)
    evaluation = _evaluation_settings(config)
    ks, batch = evaluation['k_values'], evaluation['batch_size']
    if 'data_dir' not in config:
        raise ValueError('data_dir is required')
    data_dir = resolve_data_dir(config['data_dir'],base_dir)
    execution_guard = None
    research_approval = None
    if _execution_capability is not None:
        execution_guard,research_approval = _consume_ials_execution(_execution_capability, config, base_dir, data_dir)
        if len(runs) != 1 or runs[0]['model'] != 'ials':
            raise ValueError('Validation guard permits one iALS run only')
    elif any(run['model'] == 'ials' for run in runs) and not _bundled_ials_fixture(data_dir, base_dir):
        raise ValueError('Real-data iALS requires a purpose-bound validation guard')
    started = time.perf_counter()
    data = load_validation(data_dir)
    binary = matrix_from_train(data.train, data.users, data.items)
    groups = observed_playtime_groups(data.train, data.items) if evaluation['item_groups'] else None
    tail, tail_definition = popularity_tail(data.train,data.items) if evaluation['tail_share'] else (None,None)
    load_seconds = time.perf_counter() - started
    input_files = []
    for split in ('train', 'valid'):
        for relative in SPLIT_FILES[split]:
            path = data_dir / relative
            input_files.append({'file': relative, 'bytes': path.stat().st_size, 'sha256': sha256(path)})
    package_dir = Path(__file__).parent
    mapping_hash = lambda index: hashlib.sha256('\n'.join(map(str, index)).encode('utf-8')).hexdigest()
    result = {
        'schema_version': 2,
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'purpose': 'Fixed declared validation experiments; no test evaluation or automatic selection',
        **public_configuration(config,repository=repository_root(base_dir, allow_source_layout=True)
                               or repository_root(package_dir, allow_source_layout=True),
                               runtime_data_dir=data_dir),
        'input_files': input_files,
        'source_sha256': {p.name: sha256(p) for p in sorted(package_dir.glob('*.py'))},
        'code_revision': code_revision(base_dir),
        'environment': environment_metadata(),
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
    if groups is not None:
        assignments = [next(name for name, members in groups.items() if item in members) for item in data.items]
        result['item_group_definition'] = {'fitted_on': 'observed_training_durations_including_zero',
            'bands': ['n<30', '30<=n<100', 'n>=100'],
            'catalog_items': {name: len(members) for name, members in groups.items()},
            'assignment_sha256': hashlib.sha256(json.dumps(assignments, separators=(',', ':')).encode()).hexdigest()}
    if execution_guard is not None:
        result['execution_guard'] = execution_guard
    if tail_definition is not None:
        result['tail_definition'] = tail_definition
    if research_approval is not None:
        research_approval.verify_loaded(result)
    result['cache_policy'] = 'one active weighted matrix and graph with polynomial powers; evict on key change'
    matrix_key = graph_key = None
    matrix = graph = powers = None
    permutation = None
    dataset_identity = hashlib.sha256(json.dumps([input_files, result['mapping']], sort_keys=True).encode()).hexdigest()
    for run in runs:
        model = None
        run_start = time.perf_counter()
        key = (dataset_identity, run['weight'], run['c_minutes'], run['lambda'], run['epsilon'], run['w1_floor'], run['weight_scale'],run['permutation_seed'])
        cached = key == matrix_key
        if not cached:
            matrix = graph = powers = None
            graph_key = None
            w = weights(data.train, 'W2' if run['weight']=='W2_SHUF' else run['weight'], c=run['c_minutes'], lam=run['lambda'],
                        eps=run['epsilon'], floor=run['w1_floor'])
            permutation = None
            if run['weight']=='W2_SHUF':
                w,permutation = shuffle_w2_weights(data.train,w,run['permutation_seed'])
            calibration = 1.0
            if run['weight'] == 'W1_CAL':
                raw = weights(data.train, 'W1', c=run['c_minutes'], lam=run['lambda'], eps=run['epsilon'])
                calibration = float(w.mean(dtype=float) / raw.mean(dtype=float))
            w = (w * run['weight_scale']).astype(np.float32)
            matrix = matrix_from_train(data.train, data.users, data.items, w)
            matrix_key = key
        actual_shrink = run['shrink']
        if run['adjust_shrink_for_scale']:
            actual_shrink *= (calibration * run['weight_scale']) ** 2
        preparation_seconds = time.perf_counter() - run_start
        fit_start = time.perf_counter()
        graph_reused = False
        if run['model'] == 'mostpopular':
            model = MostPopular().fit(binary)
        elif run['model'] == 'itemknn':
            model = ItemKNN(run['n_neighbors'], actual_shrink).fit(matrix)
        elif run['model'] == 'ials':
            model = ImplicitALS(**{key: run[key] for key in
                ('factors', 'regularization', 'iterations', 'beta', 'seed', 'tolerance',
                 'confidence_calibration')}).fit(matrix, ownership=binary)
        else:
            model = TurboCF(run['alpha'], run['power'], run['filter_order'])
            requested_graph = (key, run['alpha'], run['power'], 'float64')
            graph_reused = requested_graph == graph_key
            if graph_reused:
                model.fit_from_graph(graph, powers)
            else:
                graph = powers = None
                model.fit(matrix)
                graph, powers, graph_key = model.graph, model.polynomial_cache_, requested_graph
        fit_seconds = time.perf_counter() - fit_start
        eval_start = time.perf_counter()
        metrics = evaluate(model, matrix, data.valid, data.users, data.items,
                           seen_matrix=binary, k_values=ks, batch_size=batch,
                           return_per_user=evaluation['save_per_user'], item_groups=groups,
                           return_targets=evaluation['save_targets'], tail_items=tail)
        eval_seconds = time.perf_counter() - eval_start
        actual = {**run, 'shrink': actual_shrink, 'w1_calibration_factor': calibration,
                  'dtype_weights': 'float32', 'dtype_gram': 'float64',
                  'all_duration_statistics_fit_on': 'train',
                  'requested': next(row for row in config['runs'] if row['id'] == run['id']),
                  'missing_duration_policy': 'global_training_median_then_transform' if run['weight'] in ('W1', 'W1_EPS', 'W1_CAL') else 'neutral_percentile_0.5' if run['weight'] in ('W2', 'W3','W2_SHUF') else 'binary'}
        if run['model'] == 'itemknn':
            actual.update(dtype_similarity='float32',
                          similarity='weighted_column_cosine_with_additive_denominator_shrinkage',
                          neighbor_pruning='outgoing_source_item_rows_stable_no_symmetrization',
                          unused_parameters=['alpha', 'power', 'filter_order'])
        elif run['model'] == 'turbocf':
            actual.update(dtype_similarity='float64', similarity='degree_normalized_gram_elementwise_power',
                          neighbor_pruning='none', unused_parameters=['n_neighbors', 'shrink'])
        elif run['model'] == 'ials':
            actual.update(dtype_similarity='not_applicable', similarity='latent_factor_inner_product',
                          confidence_comparison_role='primary_scale_controlled' if run['confidence_calibration']=='mean_observed'
                              else 'fixed_setting_sensitivity',
                          dtype_factors='float64', preference='independent_binary_training_ownership',
                          unobserved_preference=0, unobserved_confidence=1,
                          regularization_policy='plain_L2_not_degree_scaled', solver='direct_numpy_solve',
                          initialization='PCG64_normal_mean_0_std_0.01_users_then_items',
                          stopping_rule='fixed_iterations' if run['tolerance'] is None else
                              'relative_training_objective_improvement_over_max_1_abs_previous',
                          implementation_status='development_vertical_slice_not_full_data_validated',
                          neighbor_pruning='none',
                          unused_parameters=['n_neighbors', 'shrink', 'alpha', 'power', 'filter_order'])
        else:
            actual.update(dtype_similarity='not_applicable', similarity='binary_interaction_counts',
                          neighbor_pruning='none',
                          unused_parameters=['n_neighbors', 'shrink', 'alpha', 'power', 'filter_order'])
        user_metrics = None
        if evaluation['save_per_user']:
            user_metrics = {'cohort': metrics.pop('cohort'), 'values': metrics.pop('per_user')}
        target_metrics = None
        if evaluation['save_targets']:
            target_metrics = {'cohort': user_metrics['cohort'], 'target_identity':metrics.pop('target_identity'),
                              'values':metrics.pop('per_target')}
        zero_duration = data.train.playtime_minutes.eq(0).to_numpy()
        row = {'id': run['id'], 'configuration': actual, 'weight_distribution': weight_summary(w),
               'weight_support': {'training_interactions': len(data.train), 'graph_interactions': int(matrix.nnz),
                                  'zero_duration_interactions': int(zero_duration.sum()),
                                  'zero_duration_zero_weights': int((zero_duration & (w == 0)).sum()),
                                  'missing_duration_interactions': int(data.train.playtime_minutes.isna().sum())},
               'zero_weight_users': int((np.asarray(matrix.sum(axis=1)).ravel() == 0).sum()),
               'zero_weight_items': int((np.asarray(matrix.sum(axis=0)).ravel() == 0).sum()),
               'weights_reused_from_cache': cached, 'metrics': metrics,
               'cache': {'matrix_reused': cached, 'graph_reused': graph_reused,
                         'polynomial_square_reused': bool(getattr(model, 'polynomial_square_reused_', False))},
               'timings_seconds': {'prepare_weights_and_matrix': preparation_seconds,
                                   'fit': fit_seconds, 'evaluate': eval_seconds,
                                   'total': time.perf_counter() - run_start}}
        if user_metrics is not None:
            row['user_metrics'] = user_metrics
        if target_metrics is not None:
            row['target_metrics'] = target_metrics
        if permutation is not None:
            row['permutation_control'] = permutation
        if run['model'] in ('turbocf', 'ials'):
            row['timings_seconds'].update(model.fit_timings_)
            row['timings_seconds']['scoring'] = model.scoring_seconds_
            row['timings_seconds']['evaluation_excluding_scoring'] = max(0, eval_seconds - model.scoring_seconds_)
        if run['model'] == 'ials':
            row['ials_diagnostics'] = {'confidence': model.confidence_summary_,
                'objective_history': model.objective_history_,
                'objective_definition': 'sum_all_pairs_c_times_squared_B_minus_score_plus_plain_L2',
                'objective_increase_relative_guard': 1e-8,
                'iterations_completed': model.n_iter_, 'converged_by_tolerance': model.converged_,
                'factor_bytes': model.user_factors_.nbytes + model.item_factors_.nbytes,
                'prediction_batches': model.prediction_batches_}
            row['weight_support']['weighted_input_interactions'] = row['weight_support'].pop('graph_interactions')
        result['runs'].append(row)
        if progress:
            print(json.dumps({'id': run['id'], 'metrics': metrics, 'seconds': row['timings_seconds']['total']}), flush=True)
    result['timings_seconds']['total'] = time.perf_counter() - started
    return result


def _bundled_ials_fixture(data_dir, base_dir):
    """Only the exact bundled synthetic files may bypass the real-data guard.

    Location is checked BEFORE reading any dataset bytes; run IDs grant no access.
    Hashes prevent a real dataset substituted under a fixture name from qualifying.
    """
    root = repository_root(base_dir, allow_source_layout=True) or repository_root(
        Path(__file__).parent, allow_source_layout=True)
    if root is None or data_dir.resolve() != (root/'tests/fixtures').resolve():
        return False
    expected = {
        'train_game.txt': '27f0c84f059235fcfbb5e3a0c51a37bb455b938f20e047a62977636c5b9c9285',
        'train_time.txt': 'e5df36ade3df1a7daf9a1d5ede764ff20805c59aa89d5bc539355b6c382b490e',
        'valid_data/valid_game.txt': 'e0e230e37296333a47721676b34312ba6ddba0604620f3955d1dbb91534f3436',
        'valid_data/valid_time.txt': 'ff49e866ea48fadb514ac7b4218a3430397848d38890e61236ddb66e6c0269a3'}
    return all((data_dir/name).is_file() and sha256(data_dir/name)==digest for name,digest in expected.items())


def code_revision(base_dir):
    # Sweep inputs live in temporary directories. Prefer the source checkout,
    # then configuration/calling directory for a separately installed package.
    for directory in (Path(__file__).parent, Path(base_dir), Path.cwd()):
        try:
            command = ['git', '--no-optional-locks', '-C', str(directory.resolve())]
            head = subprocess.check_output([*command, 'rev-parse', 'HEAD'], stderr=subprocess.DEVNULL, text=True).strip()
            status = subprocess.check_output([*command, 'status', '--porcelain=v1'], stderr=subprocess.DEVNULL, text=True)
            return {'head': head, 'dirty': bool(status), 'source_hashes_are_authoritative': True}
        except (OSError, subprocess.CalledProcessError):
            continue
    return {'head': None, 'dirty': None, 'source_hashes_are_authoritative': True}


def _source_tree_root(path):
    """Recognize this source distribution, not an arbitrary data directory."""
    markers = ('README.md', 'src/gamerel/__init__.py', 'src/gamerel/validation.py',
               'src/gamerel/data.py', 'src/gamerel/ials.py')
    for candidate in (path, *path.parents):
        if not all((candidate/name).is_file() for name in markers):
            continue
        try:
            metadata = (candidate/'pyproject.toml').read_text(encoding='utf-8')
        except OSError:
            continue
        project = re.search(r'(?ms)^\[project\][ \t]*\n(.*?)(?=^\[|\Z)', metadata)
        if project and re.search(r'''(?m)^name\s*=\s*["']steam-playtime-recsys["'][ \t]*(?:#.*)?$''', project[1]):
            return candidate
    return None


def repository_root(path, *, allow_source_layout=False):
    """Find Git membership; opt-in layout fallback is for source ZIP metadata/fixtures.

    The Git-only default does not invent membership. Private-output code also
    recognizes source layouts as a privacy boundary, without inventing a revision
    or waiving the fixture location/content-hash checks.
    """
    path = Path(path).resolve()
    while not path.exists():
        path = path.parent
    if path.is_file():
        path = path.parent
    try:
        value = subprocess.check_output(['git', '--no-optional-locks', '-C', str(path),
                                         'rev-parse', '--show-toplevel'], stderr=subprocess.DEVNULL, text=True)
        return Path(value.strip()).resolve()
    except (OSError, subprocess.CalledProcessError):
        return _source_tree_root(path) if allow_source_layout else None


def validate_private_dir(directory):
    """Allow external storage or an ignored, untracked results/private subtree."""
    directory = Path(directory).resolve()
    root = repository_root(directory)
    if root is None:
        source = _source_tree_root(directory)
        if source is None:
            return 'external_private'
        if not directory.is_relative_to(source/'results/private'):
            raise ValueError('Private artifacts must be outside the source tree or in ignored results/private')
        ignore = source/'.gitignore'
        lines = [line.strip() for line in ignore.read_text(encoding='utf-8').splitlines()] if ignore.is_file() else []
        # Without Git, require a narrow, provable policy rather than approximating
        # all Gitignore patterns. Unrelated fixture exceptions remain permitted.
        private_rule = '/' + Path('results', 'private').as_posix() + '/'
        if (private_rule not in lines
                or any(line.startswith('!') and not line.startswith('!tests/fixtures/') for line in lines)):
            raise ValueError('Source distribution private directory must be explicitly Git-ignored')
        manifest = source/'snapshot_manifest.json'
        if manifest.is_file():
            published = json.loads(manifest.read_bytes())['files']
            if any(row['file'].lower().startswith('results/private/') for row in published):
                raise ValueError('Private destination contains exported files')
        return 'source_distribution_private'
    if not directory.is_relative_to(root/'results/private'):
        raise ValueError('Private artifacts must be outside Git or in ignored results/private')
    relative = directory.relative_to(root).as_posix()
    command = ['git','--no-optional-locks','-C',str(root)]
    ignored = subprocess.run([*command,'check-ignore','--no-index','--quiet',relative+'/__privacy_probe__.json'],
                             capture_output=True).returncode == 0
    if not ignored:
        raise ValueError('Repository private directory must be Git-ignored')
    tracked = subprocess.check_output([*command,'ls-files','-z','--',relative])
    if tracked:
        raise ValueError('Private destination contains tracked files')
    return 'ignored_repository_private'


def save_validation_result(result, output: Path, *, private_dir: Path | None = None):
    """Save aligned anonymous arrays separately; never overwrite existing artifacts."""
    result = copy.deepcopy(result)
    output = Path(output)
    config=result.get('requested_configuration')
    if config and is_local_absolute_path(config.get('data_dir')):
        result.update(public_configuration(config,repository=repository_root(Path(__file__).parent)))
    has_users = any('user_metrics' in row or 'target_metrics' in row for row in result['runs'])
    if private_dir is not None:
        sidecar_dir = Path(private_dir).resolve()
        storage = validate_private_dir(sidecar_dir)
    else:
        if has_users and (repository_root(output.parent) is not None
                          or _source_tree_root(output.parent.resolve()) is not None):
            raise ValueError('Results inside Git require an external private sidecar directory')
        sidecar_dir = output.parent / (output.stem + '_users')
        storage = 'adjacent_non_git'
    targets = [sidecar_dir / (row['id'] + '.json') for row in result['runs'] if 'user_metrics' in row]
    targets += [sidecar_dir / (row['id']+'_targets.json') for row in result['runs'] if 'target_metrics' in row]
    if len({str(target.resolve()).casefold() for target in targets})!=len(targets):
        raise ValueError('Private sidecar filename collision')
    if output.exists() or any(target.exists() for target in targets):
        raise FileExistsError('Result or user-metric artifact already exists')
    output.parent.mkdir(parents=True, exist_ok=True)
    for row in result['runs']:
        for field, artifact_key, suffix in (('user_metrics','per_user_artifact',''),('target_metrics','per_target_artifact','_targets')):
            if field not in row:
                continue
            anonymous = row.pop(field)
            target = sidecar_dir / (row['id'] + suffix + '.json')
            target.parent.mkdir(parents=True, exist_ok=True)
            payload = {'schema_version': 1, 'run_id': row['id'], 'user_count': row['metrics']['evaluated_users'],
                       'cohort': anonymous['cohort'], 'configuration': row['configuration'],
                       'input_files': result['input_files'], 'source_sha256': result['source_sha256'],
                       'code_revision': result['code_revision'], 'environment': result['environment'],
                       'policy': result['evaluation'], 'runtime_seconds': row['timings_seconds'],
                       'aggregate_metrics': row['metrics'],
                       'values': ({key: anonymous['values'][key] for key in ('evaluation_index', 'recall@20', 'ndcg@20')}
                                  if field=='user_metrics' else anonymous['values'])}
            if field == 'target_metrics':
                payload['target_identity'] = anonymous['target_identity']
            write_json(target, payload, exclusive=True, indent=None, separators=(',', ':'))
            row[artifact_key] = {'file': Path(os.path.relpath(target, output.parent.resolve())).as_posix(),
                                'storage': storage, 'sha256': sha256(target), 'cohort': anonymous['cohort']}
            if field == 'target_metrics':
                row[artifact_key]['target_identity'] = anonymous['target_identity']
    write_json(output, result, exclusive=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--private-dir', type=Path, help='Private sidecars: external or ignored results/private')
    args = parser.parse_args(argv)
    if args.output.exists():
        raise FileExistsError('Output already exists; choose a new path to preserve prior results')
    config = json.loads(args.config.read_text(encoding='utf-8'))
    result = run_validation(config, base_dir=args.config.resolve().parent, progress=True)
    save_validation_result(result, args.output, private_dir=args.private_dir)
    print(f'Saved {len(result["runs"])} validation runs to {args.output}')


if __name__ == '__main__':
    main()
