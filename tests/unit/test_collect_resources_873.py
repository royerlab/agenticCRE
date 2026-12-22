"""Guards for scripts/hpc_loop/collect.py (issue #873).

A killed wrapper leaves samples but no summary. That used to read as no
resource use in round.json. Scheduler files collected inside the running job
also held zeros that looked like measurements.

Every expected value here is a literal. None is read from the module under
test, so an edit to the module cannot move the expectation with it.
"""

import importlib.util
import json
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts" / "hpc_loop" / "collect.py"

DERIVED_NOTE = (
    "These figures are derived from the samples because the wrapper never "
    "wrote its summary. peak_rss_bytes and sampled_cpu_seconds come from ps "
    "over the design command's process tree, so a spike shorter than the "
    "sampling gap is missed and a process that exited before the last sample "
    "is not in the CPU figure. The GPU figures are whole-device and another "
    "job on the same GPU raises them. The scheduler's MaxRSS covers the whole "
    "job including the install and gate stages and is therefore a different "
    "quantity. The keys only the wrapper can write (command, exit_code, "
    "ended_by, rusage_children_*, machine, sample_interval_seconds) are absent "
    "here. paging_over_the_run covers all activity on the machine between "
    "the first and last system samples."
)


@pytest.fixture(scope="module")
def collect():
    spec = importlib.util.spec_from_file_location("collect", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def samples():
    return [
        {
            "t": "2026-12-21T18:29:00.250000+00:00", "elapsed_seconds": 0.25,
            "rss_bytes": 1073741824, "n_processes": 1, "cpu_seconds": 1.0,
            "machine_processes": {"rss_bytes_machine": 10737418240},
            "system": {
                "swap_used_bytes": 1048576, "swap_used_mb": 99.0,
                "pageins_total": 100, "pageouts_total": 500,
                "swapins_total": 20, "swapouts_total": 30, "major_faults_total": 60,
            },
            "gpu": [{"memory_used_mb": 20.0, "utilization_pct": 30.0}],
        },
        {
            "t": "2026-12-21T18:29:02.250000+00:00", "elapsed_seconds": 2.25,
            "rss_bytes": 3221225472, "n_processes": 5, "cpu_seconds": 11.0,
            "machine_processes": {"rss_bytes_machine": 12884901888},
            "system": {
                "swap_used_mb": 2.5,
                "pageins_total": 110, "pageouts_total": 515,
                "swapins_total": 25, "swapouts_total": 40, "major_faults_total": 62,
            },
            "gpu": [
                {"memory_used_mb": 100.0, "utilization_pct": 50.0},
                {"memory_used_mb": 50.0, "utilization_pct": 90.0},
            ],
        },
        {
            "t": "2026-12-21T18:29:06.250000+00:00", "elapsed_seconds": 6.25,
            "rss_bytes": 2147483648, "n_processes": 2, "cpu_seconds": 3.0,
            "machine_processes": {"rss_bytes_machine": 11811160064},
            "system": {
                "swap_used_bytes": 2097152,
                "pageins_total": 130, "pageouts_total": 560,
                "swapins_total": 28, "swapouts_total": 46, "major_faults_total": 69,
            },
            "gpu": [{"memory_used_mb": 80.0, "utilization_pct": 60.0}],
        },
    ]


@pytest.fixture
def run_collect(collect, tmp_path):
    def run():
        assert collect.main([
            "--round-dir", str(tmp_path), "--sha", "6a9b8dc8",
            "--job-id", "39833687", "--install-rc", "0", "--gate-rc", "0",
            "--design-rc", "137", "--claude-version", "2.1.335",
        ]) == 0
        return json.loads((tmp_path / "round.json").read_text())
    return run


class TestSummaryFromSamples:
    """The samples carry peaks and the last CPU reading, not an exit status."""

    def test_every_derived_key_has_its_own_literal_expectation(self, collect, samples):
        # RSS peaks at 3 GiB, CPU ends at 3 despite an earlier 11, and the
        # gaps are 2 and 4 seconds: median 3. Paging deltas are last - first.
        assert collect.summarize_samples(samples) == {
            "derived_from": "resource_samples.jsonl",
            "n_samples": 3,
            "started_at": "2026-12-21T18:29:00.250000+00:00",
            "ended_at": "2026-12-21T18:29:06.250000+00:00",
            "wall_seconds": 6.25,
            "median_sample_gap_seconds": 3.0,
            "peak_rss_bytes": 3221225472,
            "peak_rss_gib": 3.0,
            "peak_processes": 5,
            "sampled_cpu_seconds": 3.0,
            "peak_rss_bytes_machine": 12884901888,
            "peak_swap_used_bytes": 2621440,
            "paging_over_the_run": {
                "pageins": 30, "pageouts": 60, "swapins": 8,
                "swapouts": 16, "major_faults": 9,
            },
            "gpu_present": True,
            "peak_gpu_memory_mb": 100.0,
            "peak_gpu_utilization_pct": 90.0,
            "note": DERIVED_NOTE,
        }

    def test_cpu_is_the_last_reading_even_when_a_process_exited(self, collect, samples):
        assert collect.summarize_samples(samples)["sampled_cpu_seconds"] == 3.0

    def test_no_gpu_key_means_no_gpu_measurement(self, collect, samples):
        for row in samples:
            del row["gpu"]
        summary = collect.summarize_samples(samples)
        assert summary["gpu_present"] is False
        assert summary["peak_gpu_memory_mb"] is None
        assert summary["peak_gpu_utilization_pct"] is None

    def test_no_system_blocks_means_no_paging_or_swap_measurement(self, collect, samples):
        for row in samples:
            del row["system"]
        summary = collect.summarize_samples(samples)
        assert summary["paging_over_the_run"] is None
        assert summary["peak_swap_used_bytes"] is None

    def test_empty_samples_have_no_summary(self, collect):
        assert collect.summarize_samples([]) is None

    def test_missing_values_do_not_turn_into_zero(self, collect):
        assert collect.summarize_samples([{}]) == {
            "derived_from": "resource_samples.jsonl",
            "n_samples": 1,
            "started_at": None,
            "ended_at": None,
            "wall_seconds": None,
            "median_sample_gap_seconds": None,
            "peak_rss_bytes": None,
            "peak_rss_gib": None,
            "peak_processes": None,
            "sampled_cpu_seconds": None,
            "peak_rss_bytes_machine": None,
            "peak_swap_used_bytes": None,
            "paging_over_the_run": None,
            "gpu_present": False,
            "peak_gpu_memory_mb": None,
            "peak_gpu_utilization_pct": None,
            "note": DERIVED_NOTE,
        }

    def test_measured_zero_is_kept_and_missing_gpu_fields_stay_null(self, collect):
        summary = collect.summarize_samples([{
            "rss_bytes": 0, "n_processes": 0, "cpu_seconds": 0.0,
            "system": {"swap_used_bytes": 0},
            "machine_processes": {"rss_bytes_machine": 0}, "gpu": [{"index": 0}],
        }])
        assert summary["peak_rss_bytes"] == 0
        assert summary["peak_processes"] == 0
        assert summary["sampled_cpu_seconds"] == 0.0
        assert summary["peak_swap_used_bytes"] == 0
        assert summary["peak_rss_bytes_machine"] == 0
        assert summary["paging_over_the_run"] is None
        assert summary["gpu_present"] is True
        assert summary["peak_gpu_memory_mb"] is None
        assert summary["peak_gpu_utilization_pct"] is None

    def test_missing_paging_counters_are_left_out(self, collect):
        summary = collect.summarize_samples([
            {"system": {"swapins_total": 5}},
            {"system": {"swapins_total": 9}},
        ])
        assert summary["paging_over_the_run"] == {"swapins": 4}

    def test_decimal_gaps_do_not_gain_subtraction_noise(self, collect):
        summary = collect.summarize_samples([
            {"elapsed_seconds": 21291.57},
            {"elapsed_seconds": 21293.69},
            {"elapsed_seconds": 21295.81},
        ])
        assert summary["median_sample_gap_seconds"] == 2.12

    def test_one_sample_has_no_gap(self, collect, samples):
        assert collect.summarize_samples(samples[:1])["median_sample_gap_seconds"] is None

    def test_bad_middle_line_and_truncated_tail_are_skipped(self, collect, tmp_path):
        path = tmp_path / "resource_samples.jsonl"
        path.write_text(
            '{"elapsed_seconds": 0.25, "rss_bytes": 1024, "cpu_seconds": 7.0}\n'
            'not json\n'
            '{"elapsed_seconds": 4.25, "rss_bytes": 2048, "cpu_seconds": 2.0}\n'
            '{"elapsed_seconds": '
        )
        rows = collect.read_jsonl(path)
        assert rows == [
            {"elapsed_seconds": 0.25, "rss_bytes": 1024, "cpu_seconds": 7.0},
            {"elapsed_seconds": 4.25, "rss_bytes": 2048, "cpu_seconds": 2.0},
        ]
        summary = collect.summarize_samples(rows)
        assert summary["n_samples"] == 2
        assert summary["peak_rss_bytes"] == 2048
        assert summary["sampled_cpu_seconds"] == 2.0
        assert summary["median_sample_gap_seconds"] == 4.0


class TestResourceChannels:
    """A wrapper's summary wins intact; samples answer only when it cannot."""

    @pytest.mark.parametrize("contents", [
        '{"command": ["design"], "exit_code": 2, "n_samples": 1, '
        '"peak_rss_bytes": 99, "note": "wrapper note", "unknown": {"keep": true}}',
        '{}',
    ])
    def test_summary_is_preserved_byte_for_byte(
        self, tmp_path, run_collect, samples, contents
    ):
        resource = tmp_path / "resource"
        resource.mkdir()
        path = resource / "resource_summary.json"
        path.write_text(contents)
        (resource / "resource_samples.jsonl").write_text(
            "\n".join(json.dumps(row) for row in samples)
        )
        report = run_collect()
        assert path.read_bytes() == contents.encode()
        assert json.dumps(report["resources"]) == contents
        assert report["resource_source"] == "resource_summary.json"
        assert "derived_from" not in report["resources"]
        assert "median_sample_gap_seconds" not in report["resources"]
        assert report["resource_note"] == (
            "Figures come from resource_summary.json, written when the run ended."
        )

    @pytest.mark.parametrize("unreadable_summary", [False, True])
    def test_samples_answer_when_summary_is_absent_or_unreadable(
        self, tmp_path, run_collect, unreadable_summary
    ):
        resource = tmp_path / "resource"
        resource.mkdir()
        if unreadable_summary:
            (resource / "resource_summary.json").write_text('{"n_samples":')
        (resource / "resource_samples.jsonl").write_text(
            '{"t": "2026-12-21T18:29:00+00:00", "elapsed_seconds": 0.5, '
            '"rss_bytes": 1073741824, "n_processes": 2, "cpu_seconds": 4.0}\n'
        )
        report = run_collect()
        assert report["resource_source"] == "resource_samples.jsonl"
        assert report["resources"] == {
            "derived_from": "resource_samples.jsonl",
            "n_samples": 1,
            "started_at": "2026-12-21T18:29:00+00:00",
            "ended_at": "2026-12-21T18:29:00+00:00",
            "wall_seconds": 0.5,
            "median_sample_gap_seconds": None,
            "peak_rss_bytes": 1073741824,
            "peak_rss_gib": 1.0,
            "peak_processes": 2,
            "sampled_cpu_seconds": 4.0,
            "peak_rss_bytes_machine": None,
            "peak_swap_used_bytes": None,
            "paging_over_the_run": None,
            "gpu_present": False,
            "peak_gpu_memory_mb": None,
            "peak_gpu_utilization_pct": None,
            "note": DERIVED_NOTE,
        }
        assert report["resource_note"].startswith("DERIVED")
        assert report["resource_note"] == (
            "DERIVED from 1 samples because the run was killed before "
            "the wrapper could write its summary (see #873)."
        )

    def test_neither_channel_means_null_not_zero(self, run_collect, capsys):
        report = run_collect()
        assert report["resources"] is None
        assert report["resource_source"] is None
        assert report["resource_note"] == (
            "Nothing measured the run; the null is not a use of zero."
        )
        assert (
            "resource_source names where the resource figures came from. A null "
            "under resources means no channel carried figures, never a use of zero."
        ) in report["caveats"]
        assert capsys.readouterr().out.splitlines()[-1] == (
            "observation log: no tool_calls.jsonl, so completeness could not be checked  "
            "resource source: None  scheduler state: None"
        )


class TestSchedulerFigures:
    """A running job's seff zeros are not measurements."""

    @pytest.mark.parametrize("seff,state,final", [
        ("State: RUNNING\nCPU Utilized: 00:00:00\nMemory Utilized: 0.00 MB\n",
         "RUNNING", False),
        ("State: PENDING\n", "PENDING", False),
        ("State: TIMEOUT (exit code 0)\n", "TIMEOUT", True),
        ("Job ID: 39833687\n", None, False),
        (None, None, False),
    ])
    def test_state_and_note_through_main(self, tmp_path, run_collect, seff, state, final):
        logs = tmp_path / "logs"
        logs.mkdir()
        if seff is not None:
            (logs / "seff.txt").write_text(seff)
        (logs / "sacct.txt").write_text("JobID State MaxRSS TotalCPU\n39833687 RUNNING\n")
        (logs / "sstat.txt").write_text("JobID MaxRSS AveCPU\n39833687.batch 928404K 69\n")
        scheduler = run_collect()["scheduler"]
        assert scheduler["seff_state"] == state
        assert scheduler["figures_are_final"] is final
        assert scheduler["sacct_present"] is True
        assert scheduler["sstat_present"] is True
        if final:
            assert scheduler["note"] == (
                "The file was collected after the job reached a terminal state."
            )
        else:
            assert scheduler["note"] == (
                "The file was collected from inside the job while it was still running; "
                "its zeros for CPU and memory are not a measurement. logs/sstat.txt is "
                "the channel that does measure a live job. "
                "Run `seff 39833687` after the job ends to get the final figures. See #873."
            )

    @pytest.mark.parametrize("empty_files", [False, True])
    def test_missing_or_empty_accounting_files_are_not_present(
        self, tmp_path, run_collect, empty_files
    ):
        if empty_files:
            logs = tmp_path / "logs"
            logs.mkdir()
            (logs / "sacct.txt").write_text("")
            (logs / "sstat.txt").write_text("")
        scheduler = run_collect()["scheduler"]
        assert scheduler["sacct_present"] is False
        assert scheduler["sstat_present"] is False


class TestObservationLogCompleteness871:
    """Resource recovery must not drop the existing completeness finding."""

    @pytest.mark.parametrize("events,complete,note", [
        (None, None, "no tool_calls.jsonl, so completeness could not be checked"),
        ('{"event": "tool_start"}\n{"event": "tool_end"}\n', True,
         "1 observations for 1 completed calls"),
        ('{"event": "tool_start"}\n{"event": "tool_end"}\n'
         '{"event": "tool_start"}\n{"event": "tool_end"}\n', False,
         "INCOMPLETE: 1 observations for 2 completed calls. Counts below describe "
         "only the observations. See #866."),
    ])
    def test_main_keeps_the_note_and_metadata(
        self, tmp_path, run_collect, events, complete, note
    ):
        session = tmp_path / "run" / "session_01"
        session.mkdir(parents=True)
        (session / "observation_log.jsonl").write_text(
            '{"step": 1, "tool": "score", "success": true, "duration_s": 1.0}\n'
        )
        if events is not None:
            (session / "tool_calls.jsonl").write_text(events)
        (tmp_path / "run" / "design_result.json").write_text(
            '{"metadata": {"observation_log": {"complete": false, "rows": 1}}}'
        )
        calls = run_collect()["tool_calls"]
        assert calls["observation_rows"] == 1
        assert calls["log_complete"] is complete
        assert calls["log_completeness_note"] == note
        assert calls["observation_log_metadata"] == {"complete": False, "rows": 1}
