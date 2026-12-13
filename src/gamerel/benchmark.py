"""One supervisor for Turbo-CF validation, iALS training or iALS validation."""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import math
import hashlib


class MemoryCounters(ctypes.Structure):
    _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD)] + [
        (name, ctypes.c_size_t) for name in ('PeakWorkingSetSize', 'WorkingSetSize',
        'QuotaPeakPagedPoolUsage', 'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage',
        'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage', 'PrivateUsage')]


class MemoryStatus(ctypes.Structure):
    _fields_ = [('dwLength', wintypes.DWORD), ('dwMemoryLoad', wintypes.DWORD)] + [
        (name, ctypes.c_ulonglong) for name in ('ullTotalPhys', 'ullAvailPhys',
        'ullTotalPageFile', 'ullAvailPageFile', 'ullTotalVirtual', 'ullAvailVirtual', 'ullAvailExtendedVirtual')]


def memory_snapshot(pid=None):
    if os.name != 'nt':
        raise RuntimeError('This profiler currently requires Windows')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    psapi = ctypes.WinDLL('psapi', use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(MemoryCounters), wintypes.DWORD]
    handle = kernel.OpenProcess(0x0400 | 0x0010, False, os.getpid() if pid is None else pid)
    if not handle:
        raise OSError(ctypes.get_last_error(), 'Cannot query benchmark process')
    try:
        counters = MemoryCounters(); counters.cb = ctypes.sizeof(counters)
        if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            raise OSError(ctypes.get_last_error(), 'GetProcessMemoryInfo failed')
        return {'peak_working_set_bytes': int(counters.PeakWorkingSetSize),
                'working_set_bytes': int(counters.WorkingSetSize),
                'private_bytes': int(counters.PrivateUsage),
                'peak_pagefile_usage_bytes': int(counters.PeakPagefileUsage)}
    finally:
        kernel.CloseHandle(handle)


def available_memory():
    status = MemoryStatus(); status.dwLength = ctypes.sizeof(status)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    if not kernel.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError(ctypes.get_last_error(), 'GlobalMemoryStatusEx failed')
    return {'total_physical_bytes': int(status.ullTotalPhys), 'available_physical_bytes': int(status.ullAvailPhys)}


def _training_run(config):
    from .validation import _check_keys, _effective_runs
    _check_keys(config, {'data_dir', 'runs'}, 'training-only top-level')
    runs = _effective_runs(config)
    required = {'factors', 'regularization', 'beta', 'iterations', 'seed', 'confidence_calibration'}
    if ('data_dir' not in config or len(runs) != 1 or runs[0]['model'] != 'ials'
            or not required <= set(config['runs'][0])):
        raise ValueError('Training profile requires exactly one explicitly configured iALS run')
    return runs[0]


def _validation_run(config):
    from .validation import _check_keys, _effective_runs, _evaluation_settings
    _check_keys(config, {'data_dir', 'runs', 'evaluation'}, 'iALS validation top-level')
    runs = _effective_runs(config)
    required = {'factors', 'regularization', 'beta', 'iterations', 'seed', 'confidence_calibration'}
    if ('data_dir' not in config or len(runs) != 1 or runs[0]['model'] != 'ials'
            or not required <= set(config['runs'][0])):
        raise ValueError('Guarded validation requires exactly one explicitly configured iALS run')
    _evaluation_settings(config)
    return runs[0]


def _await_guard(pid_file, config_path, *, purpose, supervisor_pid,
                 timeout_seconds=120, memory_limit_mib=1792):
    """Require the live supervisor's post-monitoring startup acknowledgment.

    This prevents accidental direct-worker launches; it is not a security boundary
    against someone modifying Python or deliberately forging control files.
    """
    if pid_file is None:
        raise ValueError('Worker requires a purpose-bound resource guard channel')
    from .validation import sha256
    activation = pid_file.with_suffix('.guard.json')
    def valid_pid(value):
        return isinstance(value, int) and not isinstance(value, bool) and 0 < value <= 2**32-1
    def valid_limit(value, cap):
        return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 < value <= cap
    if (purpose not in ('training_only', 'ials_validation') or not valid_pid(supervisor_pid)
            or supervisor_pid == os.getpid() or not valid_limit(timeout_seconds, 120)
            or not valid_limit(memory_limit_mib, 1792)):
        raise ValueError('Invalid declared resource guard purpose, supervisor or limits')
    expected_ceiling = int(memory_limit_mib*1024**2)
    started = time.perf_counter()
    while time.perf_counter()-started < 10:
        if activation.is_file():
            try:
                ticket = json.loads(activation.read_text(encoding='utf-8'))
            except json.JSONDecodeError:
                time.sleep(.01)
                continue
            except FileNotFoundError:  # approval disappeared before the read
                time.sleep(.01)
                continue
            except (UnicodeDecodeError, OSError) as error:
                raise ValueError('Unreadable training resource guard approval') from error
            preflight = ticket.get('resource_preflight') if isinstance(ticket, dict) else None
            if (not isinstance(ticket, dict)
                    or not valid_pid(ticket.get('worker_pid'))
                    or ticket.get('worker_pid') != os.getpid()
                    or ticket.get('config_sha256') != sha256(config_path)
                    or ticket.get('purpose') != purpose
                    or not valid_limit(ticket.get('timeout_seconds'), 120)
                    or not valid_limit(ticket.get('memory_ceiling_bytes'), 1792*1024**2)
                    or not valid_pid(ticket.get('supervisor_pid'))
                    or ticket.get('supervisor_pid') != supervisor_pid
                    or ticket['timeout_seconds'] != timeout_seconds
                    or ticket['memory_ceiling_bytes'] != expected_ceiling
                    or not isinstance(preflight, dict) or preflight.get('passed') is not True
                    or not isinstance(preflight.get('available_physical_bytes'), int)
                    or isinstance(preflight.get('available_physical_bytes'), bool)
                    or preflight.get('memory_ceiling_bytes') != expected_ceiling
                    or expected_ceiling > preflight.get('available_physical_bytes', 0)//2):
                raise ValueError('Invalid purpose-bound resource guard acknowledgment')
            try:
                memory_snapshot(ticket['supervisor_pid'])
            except OSError as error:
                raise ValueError('Training resource guard supervisor is not live') from error
            return ticket
        time.sleep(.01)
    raise ValueError('Training resource guard handshake timed out without a valid approval')


def _await_training_guard(pid_file, config_path, timeout_seconds=120,
                          memory_limit_mib=1792, supervisor_pid=None):
    return _await_guard(pid_file, config_path, purpose='training_only',
        supervisor_pid=supervisor_pid, timeout_seconds=timeout_seconds, memory_limit_mib=memory_limit_mib)


def _training_worker(config_path, output, pid_file=None, timeout_seconds=120,
                      memory_limit_mib=1792, supervisor_pid=None):
    """Use the existing parser, weights and solver; never load held-out data."""
    _await_training_guard(pid_file, config_path, timeout_seconds, memory_limit_mib, supervisor_pid)
    from dataclasses import asdict
    from datetime import datetime, timezone
    import importlib.metadata
    import platform
    from .data import load_training, matrix_from_train, SPLIT_FILES
    from .ials import ImplicitALS
    from .weighting import weights, weight_summary
    from .paths import public_configuration, resolve_data_dir
    from .validation import sha256, repository_root, code_revision
    started = time.perf_counter()
    config = json.loads(config_path.read_text(encoding='utf-8'))
    run = _training_run(config)
    data_dir = resolve_data_dir(config['data_dir'], config_path.resolve().parent)
    data = load_training(data_dir)
    loaded = time.perf_counter()
    inputs = [{'file': name, 'bytes': (data_dir/name).stat().st_size,
               'sha256': sha256(data_dir/name)} for name in SPLIT_FILES['train']]
    hash_seconds = time.perf_counter()-loaded
    prepare = time.perf_counter()
    binary = matrix_from_train(data.train, data.users, data.items)
    w = weights(data.train, run['weight'], c=run['c_minutes'], lam=run['lambda'],
                eps=run['epsilon'], floor=run['w1_floor'], seed=run['permutation_seed'])
    weighted = matrix_from_train(data.train, data.users, data.items, w)
    prepare_seconds = time.perf_counter()-prepare
    fitted = time.perf_counter()
    model = ImplicitALS(**{key: run[key] for key in ('factors', 'regularization',
        'iterations', 'beta', 'seed', 'tolerance', 'confidence_calibration')}).fit(weighted, ownership=binary)
    fit_seconds = time.perf_counter()-fitted
    phase = {'load_training_and_integrity': loaded-started, 'input_hashing': hash_seconds,
             'prepare_weights_and_matrices': prepare_seconds, 'fit': fit_seconds, **model.fit_timings_}
    result = {'schema_version': 1, 'created_utc': datetime.now(timezone.utc).isoformat(),
        'purpose': 'Training-only iALS feasibility; no held-out records or recommendation scoring',
        'training_only': True, 'evaluation_performed': False,
        **public_configuration(config, repository=repository_root(config_path.parent), runtime_data_dir=data_dir),
        'input_files': inputs, 'code_revision': code_revision(config_path.parent),
        'source_sha256': {p.name: sha256(p) for p in Path(__file__).parent.glob('*.py')},
        'environment': {'python': platform.python_version(), 'platform': platform.platform(),
            'processor': platform.processor(), 'cpu_count': os.cpu_count(),
            'packages': {name: importlib.metadata.version(name) for name in ('numpy','scipy','pandas')},
            'thread_environment': {name: os.environ.get(name) for name in
                                  ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS')}},
        'data': {'train_users': len(data.users), 'train_items': len(data.items),
            'train_interactions': len(data.train), 'missing_durations': int(data.train.playtime_minutes.isna().sum()),
            'integrity': data.integrity, 'parse': asdict(data.parse_report)},
        'mapping': {'order': 'first_occurrence_in_training',
            'users_sha256': hashlib.sha256('\n'.join(map(str,data.users)).encode()).hexdigest(),
            'items_sha256': hashlib.sha256('\n'.join(map(str,data.items)).encode()).hexdigest()},
        'runs': [{'id': run['id'], 'configuration': {**run, 'dtype_factors': 'float64',
                 'preference': 'independent_binary_training_ownership',
                 'initialization': 'PCG64_normal_mean_0_std_0.01_users_then_items',
                 'regularization_policy': 'plain_L2_not_degree_scaled'},
            'weight_distribution': weight_summary(w), 'timings_seconds': phase,
            'ials_diagnostics': {'confidence': model.confidence_summary_,
                'objective_history': model.objective_history_, 'iterations_completed': model.n_iter_,
                'converged_by_tolerance': model.converged_,
                'objective_definition': 'sum_all_pairs_c_times_squared_B_minus_score_plus_plain_L2',
                'objective_increase_relative_guard': 1e-8}}],
        'benchmark': {'worker_wall_seconds': time.perf_counter()-started, 'phase_seconds': phase,
            'prediction_batches': 0, 'os_memory': memory_snapshot(),
            'memory_definition': 'absolute Windows process peak working set and private commit, bytes'}}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, allow_nan=False)+'\n', encoding='utf-8')


def _validation_worker(config_path, output, pid_file, private_dir, *, supervisor_pid,
                       timeout_seconds, memory_limit_mib):
    approval = _await_guard(pid_file, config_path, purpose='ials_validation',
        supervisor_pid=supervisor_pid, timeout_seconds=timeout_seconds, memory_limit_mib=memory_limit_mib)
    from . import validation
    started = time.perf_counter()
    with validation._guarded_ials_validation(config_path, approval, supervisor_check=memory_snapshot) as (config, capability):
        _validation_run(config)
        evaluation = validation._evaluation_settings(config)
        if evaluation['save_per_user'] and private_dir is None:
            raise ValueError('Guarded per-user output requires an explicit private directory')
        if private_dir is not None:
            validation.validate_private_dir(private_dir)
        result = validation.run_validation(config, base_dir=config_path.resolve().parent,
            _execution_capability=capability, progress=True)
    row = result['runs'][0]
    phase = {'load_check_and_binary_matrix': result['timings_seconds']['load_check_and_binary_matrix'],
        **{name: row['timings_seconds'][name] for name in ('prepare_weights_and_matrix', 'fit',
            'scoring', 'evaluation_excluding_scoring')}}
    result.update(status='pending_resource_gate', training_only=False, evaluation_performed=True,
                  execution_purpose='ials_validation', selection_eligible=False, validation_result_valid=False)
    result['benchmark'] = {'worker_wall_seconds': time.perf_counter()-started,
        'phase_seconds': phase, 'prediction_batches': row['ials_diagnostics']['prediction_batches'],
        'os_memory': memory_snapshot(),
        'output_timing_definition': 'initial aggregate and private artifact save; final metadata update excluded'}
    saving = time.perf_counter()
    validation.save_validation_result(result, output, private_dir=private_dir)
    writing_seconds = time.perf_counter()-saving
    saved = json.loads(output.read_text(encoding='utf-8'))
    saved['benchmark']['phase_seconds']['output_writing'] = writing_seconds
    saved['benchmark']['worker_wall_seconds'] = time.perf_counter()-started
    saved['benchmark']['os_memory'] = memory_snapshot()
    output.write_text(json.dumps(saved, indent=2, allow_nan=False)+'\n', encoding='utf-8')


def worker(config_path, output, pid_file=None, private_dir=None, *, training_only=False,
           ials_validation=False, timeout_seconds=120, memory_limit_mib=1792, supervisor_pid=None):
    if training_only and ials_validation:
        raise ValueError('Guard execution purposes are mutually exclusive')
    if pid_file is not None:
        pid_file.write_text(str(os.getpid()), encoding='ascii')
    if training_only:
        return _training_worker(config_path, output, pid_file, timeout_seconds, memory_limit_mib, supervisor_pid)
    if ials_validation:
        return _validation_worker(config_path, output, pid_file, private_dir,
            supervisor_pid=supervisor_pid, timeout_seconds=timeout_seconds, memory_limit_mib=memory_limit_mib)
    # Timing observers retain the canonical implementation and its numerical output.
    from . import validation
    original = validation.TurboCF
    observed = {}

    class ObservedTurboCF(original):
        def fit(self, train):
            result = super().fit(train)
            observed['model'] = self
            return result

    config = json.loads(config_path.read_text(encoding='utf-8'))
    if len(config.get('runs', [])) != 1 or config['runs'][0].get('model') != 'turbocf':
        raise ValueError('Benchmark requires exactly one Turbo-CF configuration')
    validation.TurboCF = ObservedTurboCF
    started = time.perf_counter()
    try:
        result = validation.run_validation(config, base_dir=config_path.resolve().parent, progress=True)
    finally:
        validation.TurboCF = original
    model = observed['model']; row = result['runs'][0]
    result['benchmark'] = {
        'worker_wall_seconds': time.perf_counter() - started,
        'phase_seconds': {**model.fit_timings_, 'scoring': model.scoring_seconds_,
                          'evaluation_excluding_scoring': max(0, row['timings_seconds']['evaluate'] - model.scoring_seconds_)},
        'prediction_batches': model.prediction_batches_, 'os_memory': memory_snapshot(),
        'thread_environment': {name: os.environ.get(name) for name in
                               ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS')},
        'memory_definition': 'Windows GetProcessMemoryInfo absolute process peak working set, bytes',
        'external_reference': {'seconds_approximately': 28, 'memory_MB_approximately': 851,
                                'verified_locally': False},
    }
    validation.save_validation_result(result, output, private_dir=private_dir)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--timeout-seconds', type=float, default=120)
    parser.add_argument('--memory-limit-mib', type=float)
    parser.add_argument('--private-dir', type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--training-only', action='store_true', help='Guard one iALS fit without any held-out loading/scoring')
    modes.add_argument('--ials-validation', action='store_true', help='Guard one iALS validation feasibility run')
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--pid-file', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--supervisor-pid', type=int, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if not math.isfinite(args.timeout_seconds) or args.timeout_seconds <= 0:
        raise ValueError('Timeout must be finite and positive')
    if args.memory_limit_mib is not None and (not math.isfinite(args.memory_limit_mib) or not 0 < args.memory_limit_mib <= 4096):
        raise ValueError('Memory limit must be finite, positive and at most 4096 MiB')
    if args.output.exists():
        raise FileExistsError('Benchmark output already exists; choose a new output path')
    guarded = args.training_only or args.ials_validation
    purpose = 'training_only' if args.training_only else 'ials_validation' if args.ials_validation else None
    if guarded:
        if args.memory_limit_mib is None:
            args.memory_limit_mib = 1792
        if args.timeout_seconds > 120 or args.memory_limit_mib > 1792 or (args.training_only and args.private_dir is not None):
            raise ValueError('iALS guard requires <=120 s, <=1792 MiB; training-only forbids evaluation outputs')
        validator = _training_run if args.training_only else _validation_run
        validator(json.loads(args.config.read_text(encoding='utf-8')))
    if args.worker:
        return worker(args.config, args.output, args.pid_file, args.private_dir, training_only=args.training_only,
            ials_validation=args.ials_validation, timeout_seconds=args.timeout_seconds,
            memory_limit_mib=args.memory_limit_mib, supervisor_pid=args.supervisor_pid)
    from .validation import validate_private_dir
    config = json.loads(args.config.read_text(encoding='utf-8'))
    if config.get('evaluation', {}).get('save_per_user') and args.private_dir is None:
        raise ValueError('Per-user benchmark output requires an external private directory')
    if args.private_dir is not None:
        validate_private_dir(args.private_dir)
    machine = available_memory()
    ceiling = min(4 * 1024**3, machine['available_physical_bytes'] // 2)
    if args.memory_limit_mib is not None:
        ceiling = int(args.memory_limit_mib * 1024**2)
        if ceiling > machine['available_physical_bytes'] // 2:
            if guarded:
                gate = {'passed': False, 'failure_reason': 'available_ram_preflight',
                    'timeout_seconds': args.timeout_seconds, 'memory_ceiling_bytes': ceiling,
                    'machine_memory_before': machine, 'worker_started': False}
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(json.dumps(_failed_result(args.config, gate, training_only=args.training_only,
                                                  ials_validation=args.ials_validation),
                                                  indent=2, allow_nan=False)+'\n', encoding='utf-8')
                print(json.dumps({'resource_gate': gate}), flush=True)
                raise SystemExit(1)
            raise ValueError('Requested fixed memory budget exceeds half the available RAM')
    started = time.perf_counter(); peak_private = 0; reason = None; worker_pid = None
    monitoring_error = None; sampled_peak_working_set = 0
    with tempfile.TemporaryDirectory(prefix='gamerel-benchmark-') as temporary:
        pid_file = Path(temporary) / 'worker.pid'
        command = [sys.executable, '-B', '-m', 'gamerel.benchmark', '--worker',
                   '--config', str(args.config), '--output', str(args.output), '--pid-file', str(pid_file)]
        if args.private_dir is not None:
            command += ['--private-dir', str(args.private_dir)]
        child_options = {}
        if guarded:
            command += ['--training-only' if args.training_only else '--ials-validation',
                        '--supervisor-pid', str(os.getpid()), '--timeout-seconds', str(args.timeout_seconds),
                        '--memory-limit-mib', str(args.memory_limit_mib)]
            child_options['env'] = {**os.environ, **{name: '1' for name in
                ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS')}}
        process = subprocess.Popen(command, creationflags=subprocess.CREATE_NO_WINDOW, **child_options)
        try:
            while process.poll() is None:
                if pid_file.exists():
                    text = pid_file.read_text(encoding='ascii')
                    if text.strip():
                        worker_pid = int(text)
                if time.perf_counter() - started > args.timeout_seconds:
                    reason = 'timeout'
                if worker_pid is not None:
                    try:
                        memory = memory_snapshot(worker_pid)
                        peak_private = max(peak_private, memory['private_bytes'],
                                           memory.get('peak_pagefile_usage_bytes', 0))
                        sampled_peak_working_set = max(sampled_peak_working_set, memory['peak_working_set_bytes'])
                        if max(sampled_peak_working_set, peak_private) > ceiling:
                            reason = 'memory_ceiling'
                        if guarded and reason is None:
                            activation = pid_file.with_suffix('.guard.json')
                            if not activation.exists():
                                from .validation import sha256
                                activation.write_text(json.dumps({'worker_pid': worker_pid,
                                    'supervisor_pid': os.getpid(), 'config_sha256': sha256(args.config),
                                    'timeout_seconds': args.timeout_seconds,
                                    'memory_ceiling_bytes': ceiling, 'purpose': purpose,
                                    'resource_preflight': {'passed': True,
                                        'available_physical_bytes': machine['available_physical_bytes'],
                                        'memory_ceiling_bytes': ceiling}}), encoding='utf-8')
                    except OSError as error:
                        # The worker may exit just before its launcher reports completion.
                        if not args.output.exists():
                            monitoring_error = type(error).__name__
                            reason = 'memory_query_failed_or_worker_exited'
                if reason:
                    break
                time.sleep(0.05)
        finally:
            if process.poll() is None:
                if worker_pid is not None:
                    terminate_worker(worker_pid)
                else:
                    # The Windows venv launcher can start an interpreter before
                    # its PID handshake. Kill its tree on startup failure too.
                    terminate_process_tree(process.pid)
                if process.poll() is None:
                    process.kill()
            process.wait()
    elapsed = time.perf_counter() - started
    if elapsed > args.timeout_seconds and reason is None:
        reason = 'timeout'
    if worker_pid is None and reason is None:
        reason = 'worker_pid_not_observed'
    if process.returncode != 0 and reason is None:
        reason = 'worker_failed'
    gate = {'passed': reason is None and process.returncode == 0,
            'failure_reason': reason, 'worker_exit_code': process.returncode,
            'timeout_seconds': args.timeout_seconds, 'memory_ceiling_bytes': ceiling,
            'parent_wall_seconds': elapsed, 'sampled_peak_private_bytes': peak_private,
            'sampled_peak_working_set_bytes': sampled_peak_working_set,
            'memory_limit_applies_to': 'working_set_and_private_committed_bytes',
            'machine_memory_before': machine, 'sample_interval_seconds': 0.05,
            'monitored_actual_worker': worker_pid is not None,
            'monitoring_error': monitoring_error}
    result = None
    if args.output.exists():
        try:
            result = json.loads(args.output.read_text(encoding='utf-8'))
        except (json.JSONDecodeError, UnicodeDecodeError):
            partial = args.output.with_suffix(args.output.suffix + '.partial')
            args.output.rename(partial)
            gate.update(passed=False, failure_reason='incomplete_worker_output',
                        partial_diagnostic=partial.name)
    if result is None and gate['passed']:
        gate.update(passed=False, failure_reason='missing_worker_output')
    if result is not None:
        if max(result['benchmark']['os_memory']['peak_working_set_bytes'],
               result['benchmark']['os_memory'].get('peak_pagefile_usage_bytes', 0),
               result['benchmark']['os_memory'].get('private_bytes', 0), peak_private) > ceiling:
            gate.update(passed=False, failure_reason='memory_ceiling')
        result['benchmark']['resource_gate'] = gate
    else:
        result = _failed_result(args.config, gate, training_only=args.training_only,
                                ials_validation=args.ials_validation)
    if args.ials_validation:
        result.update(status='completed' if gate['passed'] else 'benchmark_failed',
                      execution_purpose='ials_validation', training_only=False,
                      selection_eligible=False, validation_result_valid=bool(gate['passed']))
        if not gate['passed'] and 'runs' in result:
            result['rejected_worker_results'] = result.pop('runs')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps({'resource_gate': gate}), flush=True)
    if not gate['passed']:
        raise SystemExit(1)


def _failed_result(config_path, gate, *, training_only=False, ials_validation=False):
    from .validation import code_revision, sha256, repository_root
    from .paths import public_configuration
    config = json.loads(config_path.read_text(encoding='utf-8'))
    result = {'benchmark': {'resource_gate': gate}, 'status': 'benchmark_failed',
        **public_configuration(config, repository=repository_root(Path(__file__).parent) if 'data_dir' in config else None),
        'code_revision': code_revision(config_path.parent),
        'source_sha256': {p.name: sha256(p) for p in Path(__file__).parent.glob('*.py')}}
    if training_only:
        result.update(training_only=True, evaluation_performed=False)
    if ials_validation:
        result.update(training_only=False, evaluation_performed=False if gate.get('worker_started') is False else None,
                      execution_purpose='ials_validation', selection_eligible=False, validation_result_valid=False)
    return result


def terminate_worker(pid):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x0001, False, pid)
    if handle:
        try:
            kernel.TerminateProcess(handle, 1)
        finally:
            kernel.CloseHandle(handle)


def terminate_process_tree(pid):
    subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   timeout=5, check=False, creationflags=subprocess.CREATE_NO_WINDOW)


def run_guarded(config_path, output, private_dir, timeout_seconds=120, memory_limit_mib=4096):
    """Reuse the same bounded subprocess lifecycle for a single sweep configuration."""
    args = ['--config', str(config_path), '--output', str(output), '--private-dir', str(private_dir),
            '--timeout-seconds', str(timeout_seconds), '--memory-limit-mib', str(memory_limit_mib)]
    try:
        main(args)
    except SystemExit as error:
        return int(error.code or 0)
    return 0


if __name__ == '__main__':
    main()
