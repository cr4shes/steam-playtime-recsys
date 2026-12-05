"""Plan or execute a small fixed-parameter Turbo-CF comparison with per-run limits."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import itertools
import json
from pathlib import Path
import tempfile
import os
import time
import copy

from .validation import _effective_runs, validate_private_dir, sha256, repository_root
from .benchmark import run_guarded
from .paths import public_configuration, resolve_data_dir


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


def _checkpoint(summary, output):
    # The initial exclusive creation establishes ownership; later replacements are
    # checkpoints for this invocation, never replacements of older experiments.
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=output.parent,
                                     prefix=output.name+'.', suffix='.tmp', delete=False) as stream:
        json.dump(summary, stream, indent=2, allow_nan=False); stream.write('\n')
        temporary = Path(stream.name)
    os.replace(temporary, output)


def execute_bounded(config, output, *, private_dir, base_dir='.', timeout_seconds=120,
                    memory_limit_mib=4096):
    """One isolated guarded process per run; checkpoint and stop on any failure."""
    _effective_runs(config)
    output = Path(output).resolve();private_dir = Path(private_dir).resolve()
    validate_private_dir(private_dir)
    run_dir = output.parent / (output.stem + '_runs')
    if output.exists() or run_dir.exists():
        raise FileExistsError('Sweep output or run directory already exists')
    if len(config['runs']) > 15:
        raise ValueError('Only a bounded initial comparison of at most 15 configurations is supported')
    output.parent.mkdir(parents=True, exist_ok=True)
    run_dir.mkdir(); private_dir.mkdir(parents=True, exist_ok=True)
    summary = {'schema_version': 1, 'status': 'running',
               **public_configuration(config,repository=repository_root(Path(__file__).parent) or repository_root(base_dir),
                                      runtime_data_dir=resolve_data_dir(config['data_dir'],base_dir)),
               'limits': {'per_run_timeout_seconds': timeout_seconds, 'per_run_memory_limit_mib': memory_limit_mib},
               'execution_policy': 'fresh guarded subprocess per run, includes data loading; stop on first failure',
               'completed_runs': 0, 'runs': []}
    with output.open('x', encoding='utf-8') as stream:
        json.dump(summary, stream, indent=2)
    started = time.perf_counter();cohort = None;requested = None;row_path = None
    try:
        with tempfile.TemporaryDirectory(prefix='gamerel-sweep-') as temporary:
            for requested in config['runs']:
                row_path = run_dir / (requested['id'] + '.json')
                single = copy.deepcopy(config)
                single['data_dir'] = str(resolve_data_dir(config['data_dir'],base_dir))
                single['runs'] = [requested]
                # Inputs are temporary; canonical requested configuration stays portable in the summary.
                config_path = Path(temporary) / (requested['id'] + '.json')
                config_path.write_text(json.dumps(single, indent=2), encoding='utf-8')
                exit_code = run_guarded(config_path, row_path, private_dir, timeout_seconds, memory_limit_mib)
                measured = json.loads(row_path.read_text(encoding='utf-8')) if row_path.exists() else None
                if exit_code or measured is None or not measured['benchmark']['resource_gate']['passed']:
                    raise RuntimeError('Guarded configuration failed')
                actual = measured['runs'][0]
                fingerprint = {key: measured[key] for key in ('input_files', 'mapping', 'evaluation', 'source_sha256', 'environment', 'data')}
                fingerprint.update({key:measured[key] for key in ('item_group_definition','tail_definition') if key in measured})
                run_cohort = actual['per_user_artifact']['cohort']
                if not summary['runs']:
                    summary.update(fingerprint)
                    summary['code_revision'] = measured['code_revision']
                    cohort = run_cohort
                elif any(summary[key] != value for key, value in fingerprint.items()) or cohort != run_cohort:
                    raise RuntimeError('Data/source/cohort/evaluation identity changed across configurations')
                artifact = (row_path.parent / actual['per_user_artifact']['file']).resolve()
                if not artifact.is_relative_to(private_dir) or sha256(artifact) != actual['per_user_artifact']['sha256']:
                    raise RuntimeError('Private artifact location or hash does not match')
                # The same relative reference must resolve from the public master registry.
                actual['per_user_artifact']['file'] = Path(os.path.relpath(artifact, output.parent)).as_posix()
                if 'per_target_artifact' in actual:
                    info = actual['per_target_artifact']
                    target_file = (row_path.parent/info['file']).resolve()
                    if not target_file.is_relative_to(private_dir) or sha256(target_file)!=info['sha256']:
                        raise RuntimeError('Private target artifact location or hash does not match')
                    if 'target_identity' in summary and summary['target_identity']!=info['target_identity']:
                        raise RuntimeError('Relevant target identity changed across configurations')
                    summary['target_identity'] = info['target_identity']
                    info['file'] = Path(os.path.relpath(target_file,output.parent)).as_posix()
                actual['bounded_run'] = measured['benchmark']
                actual['run_artifact'] = {'file': row_path.relative_to(output.parent).as_posix(), 'sha256': sha256(row_path)}
                summary['runs'].append(actual)
                summary['completed_runs'] += 1
                summary['elapsed_seconds'] = time.perf_counter() - started
                _checkpoint(summary, output)
                print(json.dumps({'completed': summary['completed_runs'], 'total': len(config['runs']),
                                  'id': actual['id'], 'recall@20': actual['metrics']['recall@20'],
                                  'ndcg@20': actual['metrics']['ndcg@20'],
                                  'coverage@20': actual['metrics']['coverage_at_max_k']}), flush=True)
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        summary.update(status='failed', failed_run={'id': requested['id'] if requested else None, 'error_type': type(error).__name__,
                        'result_artifact': row_path.relative_to(output.parent).as_posix() if row_path else None},
                       elapsed_seconds=time.perf_counter()-started)
        _checkpoint(summary, output)
        raise RuntimeError('Sweep stopped at the failed configuration; completed records preserved') from error
    summary.update(status='complete', elapsed_seconds=time.perf_counter()-started, cohort=cohort)
    _checkpoint(summary, output)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--config', type=Path)
    source.add_argument('--validation-config',type=Path,help='Explicit bounded second-order research configurations')
    parser.add_argument('--execute', action='store_true', help='Launch the bounded fixed-parameter comparison')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--private-dir', type=Path)
    parser.add_argument('--timeout-seconds', type=float, default=120)
    parser.add_argument('--memory-limit-mib', type=float, default=4096)
    args = parser.parse_args(argv)
    path = args.config or args.validation_config
    grid = json.loads(path.read_text(encoding='utf-8'))
    config = expand_grid(grid) if args.config else grid
    effective = _effective_runs(config)
    plan = {'mode': 'execute' if args.execute else 'plan_only_no_data_loading',
            'run_count': len(config['runs']), 'budget_by_variant': dict(Counter(r['weight'] for r in effective)),
            'expanded_config_sha256': hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()}
    print(json.dumps(plan, indent=2), flush=True)
    if not args.execute:
        if args.output is not None:
            raise ValueError('--output is only accepted with --execute; planning writes no result files')
        return 0
    if args.output is None or args.private_dir is None:
        raise ValueError('Execution requires output and private-dir')
    if args.config and (len(grid['alpha']) != 1 or len(grid['power']) != 1 or sorted(grid['filters']) != [1, 2, 3]):
        raise ValueError('Only a fixed alpha/power comparison across three filters may execute')
    if args.validation_config and any(r['model']!='turbocf' or r['alpha'] not in (.3,.5,.7)
            or r['power']!=1 or r['filter_order']!=2
            or (r['alpha']!=.5 and r['weight'] not in ('W0','W1','W2','W3')) for r in effective):
        raise ValueError('Explicit research runs require fixed power=1, second-order and core alpha in {0.3,0.5,0.7}; controls stay at 0.5')
    execute_bounded(config, args.output, private_dir=args.private_dir, base_dir=path.resolve().parent,
                    timeout_seconds=args.timeout_seconds, memory_limit_mib=args.memory_limit_mib)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
