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
from .benchmark import run_guarded,run_research_guarded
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


def select_research(grant,registry_path,private_dir):
    """No winner exists until all 16 pinned public/private records re-verify."""
    from . import research
    if not isinstance(grant,research._Approval):raise ValueError('Pinned research approval required')
    path=Path(registry_path);registry=research._read(path)
    grant.verify_destinations(path,private_dir)
    try:
        members=registry['members'];approved=grant.manifest['candidates']
        if (registry['status']!='complete' or len(members)!=16
                or {m['id'] for m in members}!={r['id'] for r in approved}
                or registry['manifest_sha256']!=grant.manifest_sha256
                or registry['scope_sha256']!=grant.scope_sha256):
            raise ValueError('A complete exact approved research registry is required for selection')
        grant.recheck();verified=[]
        directory=path.parent/(path.stem+'_runs')
        for entry in members:
            artifact=(path.parent/entry['file']).resolve()
            if artifact!=(directory/(entry['id']+'.json')).resolve() or sha256(artifact)!=entry['sha256']:
                raise ValueError('Research registry artifact path/hash mismatch')
            record=research._read(artifact);config=grant.member_config(entry['id'])
            research.verify_completed(grant,record,config,artifact,Path(private_dir)/entry['id'])
            verified.append(record['runs'][0])
        selected={}
        for weight in ('W0','W1','W2','W3'):
            rows=[r for r in verified if r['configuration']['weight']==weight]
            if len(rows)!=4:raise ValueError('Research registry has an unequal search budget')
            best=min(rows,key=lambda r:(-r['metrics']['ndcg@20'],r['configuration']['factors'],
                        -r['configuration']['regularization'],r['configuration']['beta']))
            selected[weight]={'id':best['id'],'configuration':best['configuration'],
                              'ownership_ndcg@20':best['metrics']['ndcg@20']}
        return selected
    except (KeyError,TypeError,IndexError,OSError) as error:
        raise ValueError('Invalid or incomplete research registry') from error


def execute_research(grant,output,*,private_dir):
    """Reuse the serial checkpoint lifecycle, with a separate approved iALS route."""
    from . import research
    if not isinstance(grant,research._Approval):raise ValueError('Pinned research approval required')
    grant.recheck();output=Path(output).resolve();private_dir=Path(private_dir).resolve()
    grant.verify_destinations(output,private_dir)
    validate_private_dir(private_dir)
    directory=output.parent/(output.stem+'_runs')
    if output.exists() or directory.exists() or private_dir.exists():
        raise FileExistsError('Research registry/public/private destination already exists')
    output.parent.mkdir(parents=True,exist_ok=True);directory.mkdir();private_dir.mkdir(parents=True)
    summary={'schema_version':1,'status':'running','selection_ready':False,
             'execution_purpose':research.PURPOSE,'manifest_sha256':grant.manifest_sha256,
             'scope_sha256':grant.scope_sha256,'policy':dict(research.POLICY),
             'execution_policy':'one isolated worker; stop on first failed admission; no automatic retry',
             'members':[]}
    with output.open('x',encoding='utf-8') as stream:json.dump(summary,stream,indent=2)
    member=None;row_path=None
    try:
        with tempfile.TemporaryDirectory(prefix='gamerel-research-') as temporary:
            for candidate in grant.manifest['candidates']:
                member=candidate['id'];row_path=directory/(member+'.json')
                config=grant.member_config(member);grant.verify_member(config,temporary)
                config_path=Path(temporary)/(member+'.json')
                config_path.write_bytes(research.execution_bytes(config))
                member_private=private_dir/member
                code=run_research_guarded(config_path,row_path,member_private,grant)
                if code or not row_path.is_file():raise ValueError('Research member failed or missed readiness')
                record=research._read(row_path)
                research.verify_completed(grant,record,config,row_path,member_private)
                summary['members'].append({'id':member,'file':row_path.relative_to(output.parent).as_posix(),
                                           'sha256':sha256(row_path)})
                _checkpoint(summary,output)
        summary['status']='complete'
        _checkpoint(summary,output)
        # Independently reread every artifact before creating any winner table.
        selection=select_research(grant,output,private_dir)
        summary.update(selection_ready=True,selection=selection)
        _checkpoint(summary,output)
        return summary
    except (Exception,KeyboardInterrupt,SystemExit) as error:
        summary.update(status='failed',selection_ready=False,
            failed_member={'id':member,'error_type':type(error).__name__,
                           'result_file':row_path.relative_to(output.parent).as_posix() if row_path else None})
        summary.pop('selection',None);_checkpoint(summary,output)
        raise RuntimeError('Research campaign stopped; completed records preserved, selection forbidden') from error


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--config', type=Path)
    source.add_argument('--validation-config',type=Path,help='Explicit bounded second-order research configurations')
    source.add_argument('--research-manifest',type=Path,help='Independently approved exact iALS campaign manifest')
    parser.add_argument('--manifest-sha256')
    parser.add_argument('--execution-scope',type=Path)
    parser.add_argument('--scope-sha256')
    parser.add_argument('--execute', action='store_true', help='Launch the bounded fixed-parameter comparison')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--private-dir', type=Path)
    parser.add_argument('--timeout-seconds', type=float)
    parser.add_argument('--memory-limit-mib', type=float)
    args = parser.parse_args(argv)
    pinned=(args.manifest_sha256,args.execution_scope,args.scope_sha256)
    if args.research_manifest:
        from .research import load_approval
        if not args.execute or not all(pinned) or args.output is None or args.private_dir is None:
            raise ValueError('Research requires --execute, pinned manifest/scope and fresh public/private outputs')
        if args.timeout_seconds not in (None,150) or args.memory_limit_mib not in (None,1792):
            raise ValueError('Research limits are exactly 150 seconds /1792 MiB')
        grant=load_approval(args.research_manifest,*pinned)
        execute_research(grant,args.output,private_dir=args.private_dir)
        return 0
    if any(pinned):raise ValueError('Research approval arguments require a research manifest')
    if args.timeout_seconds is None:args.timeout_seconds=120
    if args.memory_limit_mib is None:args.memory_limit_mib=4096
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
