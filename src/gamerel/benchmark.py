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


def worker(config_path, output, pid_file=None):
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
    validation.save_validation_result(result, output)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--timeout-seconds', type=float, default=120)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--pid-file', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.output.exists():
        raise FileExistsError('Benchmark output already exists; choose a new output path')
    if args.worker:
        return worker(args.config, args.output, args.pid_file)
    machine = available_memory()
    ceiling = min(4 * 1024**3, machine['available_physical_bytes'] // 2)
    started = time.perf_counter(); peak_private = 0; reason = None; worker_pid = None
    monitoring_error = None
    with tempfile.TemporaryDirectory(prefix='gamerel-benchmark-') as temporary:
        pid_file = Path(temporary) / 'worker.pid'
        command = [sys.executable, '-B', '-m', 'gamerel.benchmark', '--worker',
                   '--config', str(args.config), '--output', str(args.output), '--pid-file', str(pid_file)]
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
                        peak_private = max(peak_private, memory['private_bytes'])
                        if memory['peak_working_set_bytes'] > ceiling:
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
                process.kill()
            process.wait()
    elapsed = time.perf_counter() - started
    gate = {'passed': reason is None and process.returncode == 0,
            'failure_reason': reason, 'worker_exit_code': process.returncode,
            'timeout_seconds': args.timeout_seconds, 'memory_ceiling_bytes': ceiling,
            'parent_wall_seconds': elapsed, 'sampled_peak_private_bytes': peak_private,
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
        gate['passed'] = gate['passed'] and result['benchmark']['os_memory']['peak_working_set_bytes'] <= ceiling
        result['benchmark']['resource_gate'] = gate
    else:
        from .validation import code_revision, sha256
        result = {'benchmark': {'resource_gate': gate}, 'status': 'benchmark_failed',
                  'requested_configuration': json.loads(args.config.read_text(encoding='utf-8')),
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


if __name__ == '__main__':
    main()
