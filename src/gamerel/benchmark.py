"""Profile one existing validation configuration with a Windows OS resource gate."""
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


def worker(config_path, output, pid_file=None, private_dir=None):
    if pid_file is not None:
        pid_file.write_text(str(os.getpid()), encoding='ascii')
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
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--pid-file', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if not math.isfinite(args.timeout_seconds) or args.timeout_seconds <= 0:
        raise ValueError('Timeout must be finite and positive')
    if args.memory_limit_mib is not None and (not math.isfinite(args.memory_limit_mib) or not 0 < args.memory_limit_mib <= 4096):
        raise ValueError('Memory limit must be finite, positive and at most 4096 MiB')
    if args.output.exists():
        raise FileExistsError('Benchmark output already exists; choose a new output path')
    if args.worker:
        return worker(args.config, args.output, args.pid_file, args.private_dir)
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
            raise ValueError('Requested fixed memory budget exceeds half the available RAM')
    started = time.perf_counter(); peak_private = 0; reason = None; worker_pid = None
    monitoring_error = None; sampled_peak_working_set = 0
    with tempfile.TemporaryDirectory(prefix='gamerel-benchmark-') as temporary:
        pid_file = Path(temporary) / 'worker.pid'
        command = [sys.executable, '-B', '-m', 'gamerel.benchmark', '--worker',
                   '--config', str(args.config), '--output', str(args.output), '--pid-file', str(pid_file)]
        if args.private_dir is not None:
            command += ['--private-dir', str(args.private_dir)]
        process = subprocess.Popen(command, creationflags=subprocess.CREATE_NO_WINDOW)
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
    if result is not None:
        if max(result['benchmark']['os_memory']['peak_working_set_bytes'],
               result['benchmark']['os_memory'].get('peak_pagefile_usage_bytes', 0), peak_private) > ceiling:
            gate.update(passed=False, failure_reason='memory_ceiling')
        result['benchmark']['resource_gate'] = gate
    else:
        from .validation import code_revision, sha256, repository_root
        from .paths import public_configuration
        failed_config=json.loads(args.config.read_text(encoding='utf-8'))
        result = {'benchmark': {'resource_gate': gate}, 'status': 'benchmark_failed',
                  **public_configuration(failed_config,repository=repository_root(Path(__file__).parent)
                                         if 'data_dir' in failed_config else None),
                  'code_revision': code_revision(args.config.parent),
                  'source_sha256': {p.name: sha256(p) for p in Path(__file__).parent.glob('*.py')}}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps({'resource_gate': gate}), flush=True)
    if not gate['passed']:
        raise SystemExit(1)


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
