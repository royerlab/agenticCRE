"""Regression tests for the standalone Census profiling watchdog."""
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.process_cleanup import assert_child_stopped


pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="watchdog requires Linux /proc")

ROOT = Path(__file__).resolve().parents[2]
WATCHDOG = ROOT / "scripts" / "census_watchdog.py"


def _command(tmp_path, timeout, child_code):
    pid_file = tmp_path / "descendant.pid"
    driver = (
        "import subprocess,sys,time,pathlib; "
        f"child=subprocess.Popen([sys.executable,'-c',{child_code!r}]); "
        f"pathlib.Path({str(pid_file)!r}).write_text(str(child.pid)); "
        "time.sleep(60)"
    )
    return [sys.executable, str(WATCHDOG), "--timeout", str(timeout),
            "--max-rss-gib", "6", "--log", str(tmp_path / "watchdog.log"),
            "--", sys.executable, "-c", driver], pid_file


def _wait_for_pid_file(pid_file, proc):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and proc.poll() is None:
        if pid_file.exists():
            return int(pid_file.read_text())
        time.sleep(0.02)
    raise AssertionError("watchdog child did not start its descendant")


def test_timeout_kills_descendant_ignoring_term(tmp_path):
    code = "import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)"
    cmd, pid_file = _command(tmp_path, 0.5, code)
    proc = subprocess.Popen(cmd)
    descendant = _wait_for_pid_file(pid_file, proc)
    assert proc.wait(timeout=10) == 124
    assert_child_stopped(descendant, timeout=3)
    assert "reason=timeout" in (tmp_path / "watchdog.log").read_text()


def test_external_sigterm_runs_cleanup_and_preserves_status(tmp_path):
    code = "import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)"
    cmd, pid_file = _command(tmp_path, 30, code)
    proc = subprocess.Popen(cmd)
    descendant = _wait_for_pid_file(pid_file, proc)
    proc.send_signal(signal.SIGTERM)
    assert proc.wait(timeout=10) == 143
    assert_child_stopped(descendant, timeout=3)
    assert "reason=signal_15" in (tmp_path / "watchdog.log").read_text()


def test_invalid_nonfinite_bound_fails_before_launch(tmp_path):
    result = subprocess.run(
        [sys.executable, str(WATCHDOG), "--timeout", "nan", "--log",
         str(tmp_path / "unused.log"), "--", sys.executable, "-c", "raise SystemExit(99)"],
        capture_output=True, text=True, timeout=5)
    assert result.returncode == 2
    assert "finite and positive" in result.stderr
    assert not (tmp_path / "unused.log").exists()


def test_normal_and_nonzero_exit_preserve_status(tmp_path):
    log = tmp_path / "exit.log"
    for code, expected in (("raise SystemExit(0)", 0), ("raise SystemExit(7)", 7)):
        result = subprocess.run(
            [sys.executable, str(WATCHDOG), "--timeout", "5", "--log", str(log),
             "--", sys.executable, "-c", code],
            capture_output=True, text=True, timeout=8)
        assert result.returncode == expected
        assert "reason=None" in result.stdout
