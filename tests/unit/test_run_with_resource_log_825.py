"""Guards for scripts/run_with_resource_log.py (issue #825).

Two of these guard defects the first version of the script had. The GPU reader
trusted the exit code, and nvidia-smi on a machine with no attached device
prints its driver error on stdout and exits 0. The summary was written once, so
a kill that the wrapper survived left a summary counting fewer samples than the
file held.

Every expected value here is a literal. None is read from the module under
test, so an edit to the module cannot move the expectation with it.
"""

import importlib.util
import json
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts" / "run_with_resource_log.py"


@pytest.fixture(scope="module")
def rl():
    spec = importlib.util.spec_from_file_location("run_with_resource_log", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestCpuSecondsParser:
    """ps prints cumulative CPU time as [[dd-]hh:]mm:ss."""

    @pytest.mark.parametrize("field,expected", [
        ("00:00:00", 0.0),
        ("00:01:30", 90.0),
        ("01:00:00", 3600.0),
        ("2-03:04:05", 183845.0),   # 2*86400 + 3*3600 + 4*60 + 5
        ("10:30", 630.0),           # ps can print mm:ss alone
    ])
    def test_parses_each_ps_time_shape(self, rl, field, expected):
        assert rl._cpu_seconds(field) == expected

    def test_unparsable_field_is_zero_not_an_exception(self, rl):
        assert rl._cpu_seconds("not-a-time") == 0.0


class TestGpuReaderDoesNotTrustTheExitCode:
    """A zero exit from nvidia-smi is not evidence that a GPU answered."""

    DRIVER_FAILURE = (
        "NVIDIA-SMI has failed because it couldn't communicate with the "
        "NVIDIA driver. Make sure that the latest NVIDIA driver is installed "
        "and running.\n"
    )

    def _fake_run(self, stdout, returncode):
        class Completed:
            pass
        done = Completed()
        done.stdout = stdout
        done.returncode = returncode
        return lambda *a, **k: done

    def test_driver_failure_on_stdout_with_exit_zero_reads_as_no_gpu(self, rl, monkeypatch):
        monkeypatch.setattr(rl.shutil, "which", lambda name: "/usr/bin/nvidia-smi")
        monkeypatch.setattr(rl.subprocess, "run", self._fake_run(self.DRIVER_FAILURE, 0))
        assert rl._sample_gpu() is None

    def test_a_parsable_row_reads_as_a_gpu(self, rl, monkeypatch):
        monkeypatch.setattr(rl.shutil, "which", lambda name: "/usr/bin/nvidia-smi")
        monkeypatch.setattr(rl.subprocess, "run", self._fake_run("0, 37, 2549, 81920\n", 0))
        assert rl._sample_gpu() == [{
            "index": 0,
            "utilization_pct": 37.0,
            "memory_used_mb": 2549.0,
            "memory_total_mb": 81920.0,
        }]

    def test_no_nvidia_smi_on_the_machine_reads_as_no_gpu(self, rl, monkeypatch):
        monkeypatch.setattr(rl.shutil, "which", lambda name: None)
        assert rl._sample_gpu() is None


class TestSummarySurvivesAndThenImproves:
    """The handler's summary is the kill-proof copy. A later one supersedes it."""

    def _recorder(self, rl, tmp_path):
        return rl.Recorder(tmp_path, 1.0, ["sleep", "1"])

    def test_the_later_summary_keeps_the_signal_as_the_cause(self, rl, tmp_path):
        recorder = self._recorder(rl, tmp_path)
        recorder.ended_by_signal = "signal SIGTERM reached the wrapper"
        recorder.write_summary(exit_code=None, ended_by="signal SIGTERM reached the wrapper",
                               last_cpu_seconds=1.0)
        recorder.write_summary(exit_code=-15, ended_by="command returned",
                               last_cpu_seconds=2.0)
        written = json.loads((tmp_path / "resource_summary.json").read_text())
        assert written["ended_by"] == "signal SIGTERM reached the wrapper"
        assert written["exit_code"] == -15

    def test_the_later_summary_counts_samples_taken_after_the_signal(self, rl, tmp_path):
        recorder = self._recorder(rl, tmp_path)
        for _ in range(5):
            recorder.record({"n_processes": 1, "rss_bytes": 1024, "cpu_seconds": 1.0})
        recorder.ended_by_signal = "signal SIGTERM reached the wrapper"
        recorder.write_summary(exit_code=None, ended_by="x", last_cpu_seconds=1.0)
        recorder.record({"n_processes": 1, "rss_bytes": 1024, "cpu_seconds": 1.0})
        recorder.write_summary(exit_code=-15, ended_by="y", last_cpu_seconds=1.0)
        written = json.loads((tmp_path / "resource_summary.json").read_text())
        lines = (tmp_path / "resource_samples.jsonl").read_text().strip().splitlines()
        assert written["n_samples"] == 6
        assert len(lines) == 6

    def test_every_sample_is_on_disk_before_the_next_one_is_taken(self, rl, tmp_path):
        """A kill must lose at most one interval, so each line is flushed."""
        recorder = self._recorder(rl, tmp_path)
        recorder.record({"n_processes": 1, "rss_bytes": 2048, "cpu_seconds": 0.5})
        assert (tmp_path / "resource_samples.jsonl").read_text().count("\n") == 1

    def test_peak_rss_is_the_maximum_not_the_last(self, rl, tmp_path):
        recorder = self._recorder(rl, tmp_path)
        for rss in (1024, 999_999, 2048):
            recorder.record({"n_processes": 1, "rss_bytes": rss, "cpu_seconds": 0.0})
        recorder.write_summary(exit_code=0, ended_by="command returned", last_cpu_seconds=0.0)
        written = json.loads((tmp_path / "resource_summary.json").read_text())
        assert written["peak_rss_bytes"] == 999_999

    def test_a_run_that_saw_no_gpu_reports_none_not_zero(self, rl, tmp_path):
        """Zero GPU memory and no GPU are different facts."""
        recorder = self._recorder(rl, tmp_path)
        recorder.record({"n_processes": 1, "rss_bytes": 1024, "cpu_seconds": 0.0, "gpu": None})
        recorder.write_summary(exit_code=0, ended_by="command returned", last_cpu_seconds=0.0)
        written = json.loads((tmp_path / "resource_summary.json").read_text())
        assert written["gpu_present"] is False
        assert written["peak_gpu_memory_mb"] is None
