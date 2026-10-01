"""Scheduler observation must preserve actual status and structured failures."""

import json
from unittest.mock import Mock

import pytest

from agenticcre.sdk.execution import SLURMStatusCallback
from agenticcre.sdk.slurm_executor import JobState, JobStatus, SLURMToolExecutor


@pytest.mark.parametrize("initial", [JobStatus.PENDING, JobStatus.RUNNING])
def test_default_wait_allows_queue_and_six_hour_jobs(monkeypatch, tmp_path, initial):
    executor = SLURMToolExecutor(output_dir=tmp_path)
    state = JobState("42", "grelu_optimize", job_dir=tmp_path)
    monkeypatch.setattr(executor, "_check_job_status", Mock(side_effect=[initial, initial, JobStatus.COMPLETED]))
    clock = [0.0]
    monkeypatch.setattr("agenticcre.sdk.slurm_executor.time.monotonic", lambda: clock[0])
    monkeypatch.setattr("agenticcre.sdk.slurm_executor.time.time", lambda: clock[0])
    monkeypatch.setattr("agenticcre.sdk.slurm_executor.time.sleep", lambda _: clock.__setitem__(0, clock[0] + 18000))
    assert executor._wait_for_completion(state, tmp_path).status is JobStatus.COMPLETED
    assert not state.wait_timed_out


@pytest.mark.parametrize("status", [JobStatus.PENDING, JobStatus.RUNNING])
def test_explicit_wait_deadline_does_not_mislabel_or_cancel_job(monkeypatch, tmp_path, status):
    callback = Mock()
    executor = SLURMToolExecutor(output_dir=tmp_path, max_wait_time=30,
                                 status_callback=SLURMStatusCallback(on_completed=callback))
    state = JobState("42", "grelu_optimize", status=status, job_dir=tmp_path)
    monkeypatch.setattr(executor, "_submit_job", lambda *args: state)
    monkeypatch.setattr(executor, "_check_job_status", lambda _: status)
    cancel = Mock()
    monkeypatch.setattr(executor, "cancel_job", cancel)
    monkeypatch.setattr("agenticcre.sdk.slurm_executor.time.monotonic", Mock(side_effect=[0, 31]))
    result = executor.execute("grelu_optimize", {})
    assert result["wait_timed_out"] is True
    assert result["job_status"] == status.value
    assert result["job_id"] == "42" and result["resumable"] is True
    assert result["job_dir"] == str(tmp_path)
    assert state.end_time is None
    callback.assert_not_called()
    cancel.assert_not_called()


def test_scheduler_timeout_remains_terminal(monkeypatch, tmp_path):
    callback = Mock()
    executor = SLURMToolExecutor(output_dir=tmp_path, max_wait_time=30,
                                 status_callback=SLURMStatusCallback(on_completed=callback))
    monkeypatch.setattr(executor, "_check_job_status", lambda _: JobStatus.TIMEOUT)
    state = executor._wait_for_completion(JobState("42", "test"), tmp_path)
    assert state.status is JobStatus.TIMEOUT
    assert not state.wait_timed_out and state.end_time is not None
    assert callback.call_args.args[:2] == ("42", False)


@pytest.mark.parametrize("raw,status", [
    ("CANCELLED by 12345", JobStatus.CANCELLED), ("CANCELLED+", JobStatus.CANCELLED),
    ("OUT_OF_MEMORY", JobStatus.FAILED), ("TIMEOUT|", JobStatus.TIMEOUT),
    ("COMPLETED\nFAILED", JobStatus.COMPLETED), ("", JobStatus.UNKNOWN),
    ("BOOT_FAIL", JobStatus.FAILED), ("DEADLINE", JobStatus.TIMEOUT), ("REVOKED", JobStatus.CANCELLED),
])
def test_sacct_decorated_states(monkeypatch, tmp_path, raw, status):
    monkeypatch.setattr("agenticcre.sdk.slurm_executor.subprocess.run",
                        Mock(return_value=Mock(returncode=0, stdout=raw)))
    assert SLURMToolExecutor(output_dir=tmp_path)._check_job_status("42") is status


@pytest.mark.parametrize("status", [JobStatus.FAILED, JobStatus.CANCELLED, JobStatus.TIMEOUT])
def test_failed_job_preserves_runner_error_and_traceback(monkeypatch, tmp_path, status):
    executor = SLURMToolExecutor(output_dir=tmp_path)
    state = JobState("42", "grelu_optimize", status=status, job_dir=tmp_path)
    monkeypatch.setattr(executor, "_submit_job", lambda *a: state)
    monkeypatch.setattr(executor, "_wait_for_completion", lambda *a: state)
    payload = {"error": "Checkpoint has incompatible task heads", "traceback": "diagnostic stack", "tool_name": "grelu_optimize"}
    (tmp_path / "output.json").write_text(json.dumps(payload))
    result = executor.execute("grelu_optimize", {})
    assert all(result[key] == value for key, value in payload.items())
    assert result["job_status"] == status.value and result["_slurm_job_id"] == "42"


@pytest.mark.parametrize("payload", [None, "{broken", "[]", '{"best_score": 2}'])
def test_failed_job_never_becomes_success_with_missing_or_bad_output(monkeypatch, tmp_path, payload):
    executor = SLURMToolExecutor(output_dir=tmp_path)
    state = JobState("42", "grelu_optimize", status=JobStatus.FAILED, job_dir=tmp_path)
    monkeypatch.setattr(executor, "_submit_job", lambda *a: state)
    monkeypatch.setattr(executor, "_wait_for_completion", lambda *a: state)
    if payload is not None:
        (tmp_path / "output.json").write_text(payload)
    (tmp_path / "slurm_42.err").write_text("CUDA out of memory")
    result = executor.execute("grelu_optimize", {})
    assert result["error"] and result["job_status"] == "failed"
    if payload is None:
        assert result["slurm_error"] == "CUDA out of memory"


@pytest.mark.parametrize("statuses,expired", [
    ([JobStatus.UNKNOWN] * 3, True),
    ([JobStatus.UNKNOWN, JobStatus.RUNNING, JobStatus.COMPLETED], False),
])
def test_lost_scheduler_visibility_is_bounded_and_transient_unknown_recovers(monkeypatch, tmp_path, statuses, expired):
    executor = SLURMToolExecutor(output_dir=tmp_path)
    state = JobState("42", "test", job_dir=tmp_path)
    monkeypatch.setattr(executor, "_check_job_status", Mock(side_effect=statuses))
    clock = [0.0]
    monkeypatch.setattr("agenticcre.sdk.slurm_executor.time.monotonic", lambda: clock[0])
    monkeypatch.setattr("agenticcre.sdk.slurm_executor.time.sleep", lambda _: clock.__setitem__(0, clock[0] + 300))
    result = executor._wait_for_completion(state, tmp_path)
    assert result.wait_timed_out is expired
    if expired:
        assert "Unable to observe" in result.error_message
        assert result.end_time is None
    else:
        assert result.status is JobStatus.COMPLETED


@pytest.mark.parametrize("returncode,stdout", [(0, ""), (1, "scheduler unavailable")])
def test_queue_absence_is_not_proof_of_success(monkeypatch, tmp_path, returncode, stdout):
    monkeypatch.setattr("agenticcre.sdk.slurm_executor.subprocess.run",
                        Mock(return_value=Mock(returncode=returncode, stdout=stdout)))
    assert SLURMToolExecutor(output_dir=tmp_path)._check_job_status_squeue("42") is JobStatus.UNKNOWN
