"""PID handoff/owned cleanup tests. Tiny Windows worker uses no ML libraries."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

from scripts import issue244_supervisor as supervision


class Clock:
    now = 0.0
    def clock(self):
        return self.now
    def pause(self, seconds):
        self.now += seconds


class Launcher:
    pid = 11456
    returncode = None
    terminated = False
    def __init__(self, clock):
        self.clock = clock
    def poll(self):
        if self.terminated or self.clock.now >= 0.3:
            self.returncode = 1 if self.terminated else 0
        return self.returncode
    def terminate(self):
        self.terminated = True
        self.returncode = 1
    def wait(self, timeout):
        assert timeout == 5
        return self.poll()


class Monitor:
    def __init__(self, pid, clock, peak):
        self.pid, self.clock, self.peak = pid, clock, peak
        self.terminated, self.closed = False, False
    def memory(self):
        return {"pid": self.pid, "rss_bytes": self.peak, "peak_rss_bytes": self.peak}
    def exit_code(self):
        if self.terminated:
            return 1
        return 0 if self.clock.now >= 0.3 else None
    def terminate(self):
        self.terminated = True
    def close(self):
        self.closed = True


def simulate(tmp_path, *, reported=22312, parent_map=None, peak=1028022272, cap=3 * 1024**3,
             wall=600, write_handshake=True):
    clock = Clock()
    launcher, opened = Launcher(clock), []
    if write_handshake:
        (tmp_path / "worker-pid.json").write_text(json.dumps({"pid": reported}))
    def factory(pid):
        monitor = Monitor(pid, clock, peak)
        opened.append(monitor)
        return monitor
    parents = {22312: launcher.pid} if parent_map is None else parent_map
    result = supervision.supervise_worker(launcher, tmp_path,
        {"maximum_wall_seconds": wall, "maximum_worker_peak_rss_bytes": cap},
        factory=factory, parents=lambda: parents, clock=clock.clock, pause=clock.pause)
    return result, launcher, opened


def test_measures_reported_descendant_not_four_mib_launcher(tmp_path):
    result, _, opened = simulate(tmp_path)
    assert result["launcher_pid"] == 11456 and result["worker_pid"] == 22312
    assert result["observed_peak_worker_rss_bytes"] == 1028022272
    assert result["worker_parent_chain_verified"] and result["supervisor_failure"] is None
    assert result["worker_exit_code"] == result["launcher_exit_code"] == 0
    assert all(m.pid == 22312 and m.closed for m in opened)


def test_direct_worker_without_venv_launcher_is_supported(tmp_path):
    result, _, opened = simulate(tmp_path, reported=11456, parent_map={})
    assert result["worker_pid"] == result["launcher_pid"] == 11456
    assert result["supervisor_failure"] is None and opened[0].closed


def test_nested_owned_launcher_chain_is_supported(tmp_path):
    result, _, _ = simulate(tmp_path, parent_map={22312: 18000, 18000: 11456})
    assert result["worker_parent_chain_verified"] and result["supervisor_failure"] is None


def test_unrelated_pid_is_never_opened_or_terminated(tmp_path):
    result, launcher, opened = simulate(tmp_path, reported=99999)
    assert result["supervisor_failure"] == "worker_pid_not_owned_by_launcher"
    assert result["worker_pid"] is None and launcher.terminated
    assert [m.pid for m in opened] == [22312]  # Cleanup of the owned child only.
    assert opened[0].terminated and opened[0].closed


@pytest.mark.parametrize("cap,wall,reason", [(1, 600, "worker_rss_cap_exceeded"),
                                         (3 * 1024**3, 0.15, "wall_budget_exceeded")])
def test_budget_failure_stops_actual_worker_and_launcher(tmp_path, cap, wall, reason):
    result, launcher, opened = simulate(tmp_path, cap=cap, wall=wall)
    assert result["supervisor_failure"] == reason and launcher.terminated
    assert opened[0].pid == 22312 and opened[0].terminated and opened[0].closed


def test_missing_handshake_is_not_success(tmp_path):
    result, _, opened = simulate(tmp_path, write_handshake=False, parent_map={})
    assert result["supervisor_failure"] == "worker_pid_handshake_missing"
    assert result["worker_pid"] is None and not opened


def test_ancestry_cycles_cannot_validate_unrelated_pid():
    assert not supervision.descendant(1, 11456, {1: 2, 2: 1})


@pytest.mark.skipif(sys.platform != "win32", reason="Windows venv PID/Win32 memory integration")
def test_real_tiny_worker_pid_and_memory_handoff_without_models(tmp_path):
    root = Path(__file__).resolve().parents[3]
    code = '''
import json, os, sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[2])
from scripts.issue244_supervisor import process_memory
allocation = bytearray(16 * 1024 * 1024)
root = Path(sys.argv[1])
(root / "worker-pid.json").write_text(json.dumps({"pid": os.getpid()}))
(root / "self-memory.json").write_text(json.dumps(process_memory(os.getpid())))
time.sleep(1)
'''
    process = subprocess.Popen([sys.executable, "-B", "-c", code, str(tmp_path), str(root)], cwd=root)
    result = supervision.supervise_worker(process, tmp_path,
        {"maximum_wall_seconds": 15, "maximum_worker_peak_rss_bytes": 256 * 1024**2})
    own = json.loads((tmp_path / "self-memory.json").read_bytes())
    assert result["supervisor_failure"] is None
    assert result["worker_pid"] == own["pid"]
    assert result["worker_parent_chain_verified"] and result["rss_measurements"] > 0
    assert result["observed_peak_worker_rss_bytes"] >= own["peak_rss_bytes"] * 0.95
    assert result["worker_exit_code"] == result["launcher_exit_code"] == 0
