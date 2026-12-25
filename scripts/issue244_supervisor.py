"""Monitor the actual Windows venv worker, not its small python.exe launcher.

Stdlib only. PID handoff is checked against OS ancestry before opening a handle;
the retained process handle also bounds cleanup to the process actually opened.
"""

import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import subprocess
import sys
import time


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


class ProcessMemory(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
        (name, ctypes.c_size_t) for name in ("peak_rss", "rss", "peak_paged", "paged",
                                            "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")]


def kernel_api():
    require(sys.platform == "win32", "windows_memory_accounting_required")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    signatures = {
        "OpenProcess": ([wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE),
        "CloseHandle": ([wintypes.HANDLE], wintypes.BOOL),
        "K32GetProcessMemoryInfo": ([wintypes.HANDLE, ctypes.POINTER(ProcessMemory), wintypes.DWORD], wintypes.BOOL),
        "GetExitCodeProcess": ([wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)], wintypes.BOOL),
        "TerminateProcess": ([wintypes.HANDLE, wintypes.UINT], wintypes.BOOL),
        "WaitForSingleObject": ([wintypes.HANDLE, wintypes.DWORD], wintypes.DWORD),
    }
    for name, (args, result) in signatures.items():
        function = getattr(kernel, name)
        function.argtypes, function.restype = args, result
    return kernel


class WorkerHandle:
    def __init__(self, pid):
        self.pid, self.kernel = pid, kernel_api()
        self.handle = self.kernel.OpenProcess(0x0400 | 0x0010 | 0x0001 | 0x00100000, False, pid)
        require(bool(self.handle), "worker_memory_handle_unavailable")

    def memory(self):
        counters = ProcessMemory()
        counters.cb = ctypes.sizeof(counters)
        require(self.kernel.K32GetProcessMemoryInfo(self.handle, ctypes.byref(counters), counters.cb),
                "worker_memory_measurement_unavailable")
        return {"pid": self.pid, "rss_bytes": counters.rss, "peak_rss_bytes": counters.peak_rss}

    def exit_code(self):
        code = wintypes.DWORD()
        require(self.kernel.GetExitCodeProcess(self.handle, ctypes.byref(code)), "worker_exit_status_unavailable")
        return None if code.value == 259 else code.value

    def terminate(self):
        if self.exit_code() is None:
            require(self.kernel.TerminateProcess(self.handle, 1), "worker_termination_unavailable")
            require(self.kernel.WaitForSingleObject(self.handle, 5000) == 0, "worker_stop_unconfirmed")

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None


def process_memory(pid):
    monitor = WorkerHandle(pid)
    try:
        return monitor.memory()
    finally:
        monitor.close()


def process_parents():
    class Entry(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
            ("pid", wintypes.DWORD), ("heap", ctypes.c_size_t), ("module", wintypes.DWORD),
            ("threads", wintypes.DWORD), ("parent", wintypes.DWORD),
            ("priority", wintypes.LONG), ("flags", wintypes.DWORD), ("exe", wintypes.WCHAR * 260)]
    kernel = kernel_api()
    kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    for name in ("Process32FirstW", "Process32NextW"):
        function = getattr(kernel, name)
        function.argtypes, function.restype = [wintypes.HANDLE, ctypes.POINTER(Entry)], wintypes.BOOL
    snapshot = kernel.CreateToolhelp32Snapshot(2, 0)
    require(snapshot not in (None, ctypes.c_void_p(-1).value), "process_ancestry_unavailable")
    try:
        entry = Entry()
        entry.dwSize = ctypes.sizeof(entry)
        require(kernel.Process32FirstW(snapshot, ctypes.byref(entry)), "process_ancestry_unavailable")
        result = {}
        while True:
            result[entry.pid] = entry.parent
            if not kernel.Process32NextW(snapshot, ctypes.byref(entry)):
                break
        return result
    finally:
        kernel.CloseHandle(snapshot)


def descendant(pid, launcher_pid, parents):
    seen = set()
    while pid > 0 and pid not in seen and len(seen) < 32:
        if pid == launcher_pid:
            return True
        seen.add(pid)
        pid = parents.get(pid, 0)
    return False


def read_worker_pid(path):
    try:
        value = json.loads(Path(path).read_bytes())
    except (OSError, ValueError):
        return None  # Handshake may not exist yet or be in the middle of its write.
    require(isinstance(value, dict) and type(value.get("pid")) is int and value["pid"] > 0,
            "invalid_worker_pid_handshake")
    return value["pid"]


def supervise_worker(process, output, budget, *, factory=WorkerHandle, parents=process_parents,
                     clock=time.monotonic, pause=time.sleep):
    started, monitor, worker_pid = clock(), None, None
    peak, measurements, failure, worker_exit = 0, 0, None, None
    ancestry_verified = False
    try:
        while process.poll() is None:
            if clock() - started > budget["maximum_wall_seconds"]:
                failure = "wall_budget_exceeded"
                break
            if monitor is None:
                reported = read_worker_pid(Path(output) / "worker-pid.json")
                if reported is not None:
                    require(reported == process.pid or descendant(reported, process.pid, parents()),
                            "worker_pid_not_owned_by_launcher")
                    monitor = factory(reported)
                    worker_pid, ancestry_verified = reported, True
            if monitor is not None and monitor.exit_code() is None:
                try:
                    memory = monitor.memory()
                except ValueError:
                    if monitor.exit_code() is None:
                        raise
                else:
                    require(memory["pid"] == worker_pid, "memory_target_pid_mismatch")
                    peak = max(peak, memory["peak_rss_bytes"])
                    measurements += 1
                    if peak > budget["maximum_worker_peak_rss_bytes"]:
                        failure = "worker_rss_cap_exceeded"
                        break
            pause(0.1)
        if monitor is None and failure is None:
            failure = "worker_pid_handshake_missing"
    except (ValueError, OSError) as error:
        failure = str(error) if type(error) is ValueError else "worker_monitor_unavailable"
    finally:
        try:
            if monitor is not None:
                if failure is not None or monitor.exit_code() is None:
                    if failure is None:
                        failure = "worker_still_running_after_launcher_exit"
                    monitor.terminate()
                worker_exit = monitor.exit_code()
            if failure is not None:
                # Also handle failure before the PID handshake: stop only live
                # descendants of our own launcher, never an unverified reported PID.
                parents_map = parents()
                for pid in parents_map:
                    if (pid != process.pid and pid != worker_pid
                            and descendant(pid, process.pid, parents_map)):
                        child = None
                        try:
                            child = factory(pid)
                            child.terminate()
                        except (ValueError, OSError):
                            failure = "worker_cleanup_unverified"
                        finally:
                            if child is not None:
                                child.close()
                if process.poll() is None:
                    process.terminate()
            process.wait(timeout=5)
        except (ValueError, OSError, subprocess.TimeoutExpired):
            failure = "worker_cleanup_unverified"
        finally:
            if monitor is not None:
                monitor.close()
    return {"launcher_pid": process.pid, "launcher_exit_code": process.returncode,
            "worker_pid": worker_pid, "worker_exit_code": worker_exit,
            "worker_parent_chain_verified": ancestry_verified,
            "memory_target": "validated_worker_process_handle", "supervisor_failure": failure,
            "observed_peak_worker_rss_bytes": peak, "rss_measurements": measurements,
            "wall_seconds": clock() - started}
