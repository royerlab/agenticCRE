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
        assert rl._detect_gpu_models() is None

    def test_driver_failure_with_exit_zero_is_not_a_gpu_model(self, rl, monkeypatch):
        monkeypatch.setattr(rl.shutil, "which", lambda name: "/usr/bin/nvidia-smi")
        monkeypatch.setattr(rl.subprocess, "run", self._fake_run(self.DRIVER_FAILURE, 0))
        assert rl._detect_gpu_models() is None

    def test_models_require_both_a_name_and_numeric_memory(self, rl, monkeypatch):
        def run(cmd, **kwargs):
            assert cmd == ["nvidia-smi", "--query-gpu=name,memory.total",
                           "--format=csv,noheader,nounits"]
            return self._fake_run(
                "NVIDIA A100, 81920\n, 4096\nbad row\nGPU, N/A\nNVIDIA T4, 15360.5\n", 0
            )()

        monkeypatch.setattr(rl.shutil, "which", lambda name: "/usr/bin/nvidia-smi")
        monkeypatch.setattr(rl.subprocess, "run", run)
        assert rl._detect_gpu_models() == [
            {"name": "NVIDIA A100", "memory_total_mb": 81920.0},
            {"name": "NVIDIA T4", "memory_total_mb": 15360.5},
        ]


class TestCpuFingerprint:
    CPUINFO = """processor : 0
model name\t: Intel(R) Xeon(R) Gold 6338 CPU @ 2.00GHz
physical id : 0
core id : 0

processor : 1
model name : another processor
physical id : 0
core id : 0

processor : 2
physical id : 1
core id : 0

processor : 3
core id : 1
physical id : 1
"""

    def test_first_model_name(self, rl):
        assert rl._parse_proc_cpuinfo(self.CPUINFO) == "Intel(R) Xeon(R) Gold 6338 CPU @ 2.00GHz"

    def test_threads_share_a_core_but_socket_ids_disambiguate_cores(self, rl):
        assert rl._parse_proc_cpuinfo_physical_cores(self.CPUINFO) == 3

    @pytest.mark.parametrize("text", [
        "",
        "processor : 0\nmodel name : \n",
        "physical id : 0\n\ncore id : 1\n",
        "physical id : unknown\ncore id : 1\n",
    ])
    def test_no_usable_brand_or_core_pairs(self, rl, text):
        assert rl._parse_proc_cpuinfo(text) is None
        assert rl._parse_proc_cpuinfo_physical_cores(text) is None

    def test_macos_uses_sysctl_for_brand_and_physical_cores(self, rl, monkeypatch):
        def run(cmd, **kwargs):
            assert cmd[:2] == ["sysctl", "-n"]
            output = {"machdep.cpu.brand_string": "Apple M5 Max\n", "hw.physicalcpu": "18\n"}
            return rl.subprocess.CompletedProcess(cmd, 0, stdout=output[cmd[2]])

        monkeypatch.setattr(rl.sys, "platform", "darwin")
        monkeypatch.setattr(rl.subprocess, "run", run)
        assert rl._detect_cpu_brand() == "Apple M5 Max"
        assert rl._detect_physical_cpus() == 18

    def test_missing_sysctl_is_not_fatal(self, rl, monkeypatch):
        def unavailable(*args, **kwargs):
            raise FileNotFoundError

        monkeypatch.setattr(rl.sys, "platform", "darwin")
        monkeypatch.setattr(rl.subprocess, "run", unavailable)
        assert rl._detect_cpu_brand() is None
        assert rl._detect_physical_cpus() is None


class TestMachineAllocation:
    @pytest.fixture(autouse=True)
    def host(self, rl, monkeypatch):
        monkeypatch.setattr(rl.os, "cpu_count", lambda: 64)
        monkeypatch.setattr(rl.os, "sysconf", {"SC_PAGE_SIZE": 4096,
                                               "SC_PHYS_PAGES": 8388608}.__getitem__)
        monkeypatch.setattr(rl, "_detect_gpu_models", lambda: None)
        for key in ("SLURM_CPUS_PER_TASK", "SLURM_MEM_PER_NODE", "SLURM_JOB_PARTITION"):
            monkeypatch.delenv(key, raising=False)

    def test_slurm_allocation_is_distinct_from_host_totals(self, rl, monkeypatch):
        monkeypatch.setenv("SLURM_CPUS_PER_TASK", "6")
        monkeypatch.setenv("SLURM_MEM_PER_NODE", "12288")
        monkeypatch.setenv("SLURM_JOB_PARTITION", "gpu")
        monkeypatch.setenv("SLURM_JOB_ID", "123")
        info = rl._machine()
        assert info["cpu_count"] == 64
        assert info["total_memory_bytes"] == 34359738368
        assert info["allocated_cpus"] == 6
        assert info["allocated_memory_bytes"] == 12884901888
        assert info["slurm_partition"] == "gpu"
        assert info["slurm_job_id"] == "123"

    @pytest.mark.parametrize("invalid", [None, "0", "-2", "not an integer"])
    def test_absent_or_invalid_allocation_uses_host_totals(self, rl, monkeypatch, invalid):
        if invalid is not None:
            monkeypatch.setenv("SLURM_CPUS_PER_TASK", invalid)
            monkeypatch.setenv("SLURM_MEM_PER_NODE", invalid)
        info = rl._machine()
        assert info["allocated_cpus"] == 64
        assert info["allocated_memory_bytes"] == 34359738368
        assert info["slurm_partition"] is None


class TestSleepAwareSummary:
    """Issue #834: UTC continues advancing during a laptop sleep."""

    def _summary(self, rl, tmp_path, monkeypatch, wall, monotonic, stamps, interval=5.0):
        # Freeze both clocks independently, including the instant used for ended_at.
        with monkeypatch.context() as clock:
            clock.setattr(rl, "_machine", lambda: {})
            clock.setattr(rl.time, "time", lambda: 1767225600.0)
            clock.setattr(rl.time, "monotonic", lambda: 100.0)
            recorder = rl.Recorder(tmp_path, interval, ["sleep", "1"])
            for stamp in stamps:
                recorder.record({"t": stamp, "n_processes": 1, "rss_bytes": 0})
            clock.setattr(rl.time, "time", lambda: 1767225600.0 + wall)
            clock.setattr(rl.time, "monotonic", lambda: 100.0 + monotonic)
            recorder.write_summary(exit_code=0, ended_by="command returned",
                                   last_cpu_seconds=0.0)
        return json.loads((tmp_path / "resource_summary.json").read_text())

    def test_mac_sleep_is_in_wall_time_and_the_largest_utc_gap(self, rl, tmp_path, monkeypatch):
        written = self._summary(rl, tmp_path, monkeypatch, 36011.67, 33571.17, [
            "2026-01-01T00:00:01.200000+00:00",
            "2026-01-01T00:41:05Z",
            "2026-01-01T00:41:10+00:00",
        ])
        assert written["started_at"] == "2026-01-01T00:00:00+00:00"
        assert written["ended_at"] == "2026-01-01T10:00:11.670000+00:00"
        assert written["wall_seconds"] == written["elapsed_wall_seconds"] == 36011.67
        assert written["monotonic_seconds"] == 33571.17
        assert written["slept_seconds"] == 2440.5
        assert written["sleep_detected"] is True
        assert written["max_sample_gap_seconds"] == 2463.8
        assert "warning" in written["note"].lower()
        assert "2440.5" in written["note"]
        assert "2463.8" in written["note"]

    def test_a_sampling_gap_alone_is_not_sleep(self, rl, tmp_path, monkeypatch):
        written = self._summary(rl, tmp_path, monkeypatch, 40.0, 40.0, [
            "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:32.126+00:00",
        ])
        assert written["sleep_detected"] is False
        assert written["slept_seconds"] == 0.0
        assert written["max_sample_gap_seconds"] == 32.13
        assert "warning" in written["note"].lower()
        assert "32.13" in written["note"]

    @pytest.mark.parametrize("interval,wall,monotonic,stamp,gap", [
        (1.0, 15.0, 10.0, "2026-01-01T00:00:15Z", 15.0),
        (5.0, 25.0, 15.0, "2026-01-01T00:00:25Z", 25.0),
    ])
    def test_thresholds_are_strict(self, rl, tmp_path, monkeypatch,
                                   interval, wall, monotonic, stamp, gap):
        written = self._summary(rl, tmp_path, monkeypatch, wall, monotonic,
                                ["2026-01-01T00:00:00Z", stamp], interval)
        assert written["sleep_detected"] is False
        assert written["max_sample_gap_seconds"] == gap
        assert "warning" not in written["note"].lower()

    def test_no_gap_across_bad_samples_or_negative_durations(self, rl, tmp_path, monkeypatch):
        written = self._summary(rl, tmp_path, monkeypatch, -1.0, -2.0, [
            "2026-01-01T00:00:00Z", "bad timestamp", None, "2026-01-01T00:30:00Z",
        ])
        assert written["wall_seconds"] == 0.0
        assert written["monotonic_seconds"] == 0.0
        assert written["slept_seconds"] == 0.0
        assert written["max_sample_gap_seconds"] is None

    def test_sleep_warning_does_not_need_two_samples(self, rl, tmp_path, monkeypatch):
        written = self._summary(rl, tmp_path, monkeypatch, 50.0, 10.0, [])
        assert written["sleep_detected"] is True
        assert written["max_sample_gap_seconds"] is None
        assert "warning" in written["note"].lower()
        assert "40.0" in written["note"]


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


class TestMacOsMemoryParsers:
    """The macOS readers cannot run on the Linux cluster, so they are tested
    against captured output. Issue #813 lost a 7.7x slowdown because no
    machine-wide memory record existed, so these readers carry weight.
    """

    VM_STAT = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                               48123.
Pages active:                           1204567.
Pages inactive:                          987654.
Pages speculative:                        30211.
Pages throttled:                              0.
Pages wired down:                        456789.
Pages purgeable:                          12345.
"Translation faults":                 987654321.
Pages copy-on-write:                   12345678.
Pages zero filled:                    234567890.
Pages reactivated:                      3456789.
Pages purged:                            456789.
File-backed pages:                       567890.
Anonymous pages:                        1678901.
Pages stored in compressor:             2345678.
Pages occupied by compressor:            789012.
Decompressions:                         1234567.
Compressions:                           2345678.
Pageins:                                 345678.
Pageouts:                                  4567.
Swapins:                                  89012.
Swapouts:                                123456.
"""

    SWAPUSAGE = "total = 9216.00M  used = 3456.75M  free = 5759.25M  (encrypted)\n"

    def test_page_size_comes_from_the_header_not_a_guess(self, rl):
        """Apple silicon pages are 16384 bytes. A 4096 default is 4x wrong."""
        parsed = rl._parse_vm_stat(self.VM_STAT)
        assert parsed["page_size_bytes"] == 16384

    def test_counters_parse_to_the_printed_integers(self, rl):
        parsed = rl._parse_vm_stat(self.VM_STAT)
        assert parsed["pages_free"] == 48123
        assert parsed["pages_wired"] == 456789
        assert parsed["pages_compressed"] == 789012
        assert parsed["pageins_total"] == 345678
        assert parsed["pageouts_total"] == 4567
        assert parsed["swapins_total"] == 89012
        assert parsed["swapouts_total"] == 123456

    def test_byte_conversion_uses_the_header_page_size(self, rl):
        parsed = rl._parse_vm_stat(self.VM_STAT)
        assert parsed["free_bytes"] == 48123 * 16384
        assert parsed["wired_bytes"] == 456789 * 16384
        assert parsed["compressed_bytes"] == 789012 * 16384

    def test_a_header_without_a_page_size_falls_back_to_4096(self, rl):
        parsed = rl._parse_vm_stat("Mach Virtual Memory Statistics:\nPages free: 10.\n")
        assert parsed["page_size_bytes"] == 4096
        assert parsed["free_bytes"] == 40960

    def test_swapusage_parses_all_three_fields(self, rl):
        assert rl._parse_swapusage(self.SWAPUSAGE) == {
            "swap_total_mb": 9216.00,
            "swap_used_mb": 3456.75,
            "swap_free_mb": 5759.25,
        }

    def test_empty_input_yields_no_keys_rather_than_zeros(self, rl):
        """Zero swap used and no reading are different facts."""
        assert rl._parse_swapusage("") == {}


class TestLinuxMemoryParsers:
    MEMINFO = """MemTotal:       1056658720 kB
MemFree:         900000000 kB
MemAvailable:    945388124 kB
SwapTotal:        33554428 kB
SwapFree:         32948940 kB
"""

    VMSTAT = """pgpgin 162080
pgpgout 49525029
pswpin 6160
pswpout 157199
pgmajfault 4191991
nr_free_pages 123456
"""

    def test_meminfo_kilobytes_become_bytes(self, rl):
        parsed = rl._parse_proc_meminfo(self.MEMINFO)
        assert parsed["mem_total_bytes"] == 1056658720 * 1024
        assert parsed["mem_available_bytes"] == 945388124 * 1024

    def test_swap_used_is_total_minus_free(self, rl):
        parsed = rl._parse_proc_meminfo(self.MEMINFO)
        assert parsed["swap_used_bytes"] == (33554428 - 32948940) * 1024

    def test_vmstat_reads_the_paging_counters(self, rl):
        assert rl._parse_proc_vmstat(self.VMSTAT) == {
            "pageins_total": 162080,
            "pageouts_total": 49525029,
            "swapins_total": 6160,
            "swapouts_total": 157199,
            "major_faults_total": 4191991,
        }


class TestPagingDelta:
    """Counters run from boot, so the run's figure is a difference."""

    def test_delta_is_end_minus_start(self, rl, tmp_path):
        recorder = rl.Recorder(tmp_path, 1.0, ["sleep", "1"])
        recorder.record({"n_processes": 1, "rss_bytes": 0, "cpu_seconds": 0.0,
                         "system": {"swapins_total": 100, "major_faults_total": 1000}})
        recorder.record({"n_processes": 1, "rss_bytes": 0, "cpu_seconds": 0.0,
                         "system": {"swapins_total": 142, "major_faults_total": 1007}})
        assert recorder._paging_delta() == {"swapins": 42, "major_faults": 7}

    def test_a_counter_the_platform_does_not_report_is_left_out(self, rl, tmp_path):
        recorder = rl.Recorder(tmp_path, 1.0, ["sleep", "1"])
        recorder.record({"n_processes": 1, "rss_bytes": 0, "cpu_seconds": 0.0,
                         "system": {"swapins_total": 5}})
        recorder.record({"n_processes": 1, "rss_bytes": 0, "cpu_seconds": 0.0,
                         "system": {"swapins_total": 9}})
        assert recorder._paging_delta() == {"swapins": 4}

    def test_no_system_reading_at_all_reports_none_not_an_empty_dict(self, rl, tmp_path):
        recorder = rl.Recorder(tmp_path, 1.0, ["sleep", "1"])
        recorder.record({"n_processes": 1, "rss_bytes": 0, "cpu_seconds": 0.0})
        assert recorder._paging_delta() is None


class TestAllProcessSampler:
    """Issue #813 asks for every process, not only the worker's tree."""

    PS_OUTPUT = """  101   524288 python3.10
  102  1048576 ledidi-worker
  103     2048 bash
bad line
"""

    def test_sums_rss_over_every_process(self, rl, monkeypatch):
        class Done:
            stdout = TestAllProcessSampler.PS_OUTPUT
            returncode = 0
        monkeypatch.setattr(rl.subprocess, "run", lambda *a, **k: Done())
        got = rl._sample_all_processes(top_n=2)
        assert got["n_processes_machine"] == 3
        assert got["rss_bytes_machine"] == (524288 + 1048576 + 2048) * 1024

    def test_top_rss_is_the_heaviest_first_and_honours_top_n(self, rl, monkeypatch):
        class Done:
            stdout = TestAllProcessSampler.PS_OUTPUT
            returncode = 0
        monkeypatch.setattr(rl.subprocess, "run", lambda *a, **k: Done())
        got = rl._sample_all_processes(top_n=2)
        assert [row["comm"] for row in got["top_rss"]] == ["ledidi-worker", "python3.10"]
        assert got["top_rss"][0]["pid"] == 102
