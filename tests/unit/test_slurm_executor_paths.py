"""Regression tests for SLURM job-directory path stability."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from agenticcre.sdk.slurm_executor import SLURMToolExecutor


class _Completed:
    returncode = 0
    stdout = "Submitted batch job 12345678\n"
    stderr = ""


def test_submit_job_keeps_sbatch_input_path_stable(tmp_path: Path, monkeypatch) -> None:
    """The submitted --input/--output paths must still exist after submission.

    This guards against the 2026-05 code-review failure where _submit_job()
    wrote input.json in a tmp dir, submitted sbatch with that absolute path,
    then renamed the directory to include the SLURM job id.  The queued job
    read the stale tmp path and failed before model inference.
    """
    captured_cmd: list[str] = []

    def fake_run(cmd: list[str], **_: Any) -> _Completed:
        nonlocal captured_cmd
        captured_cmd = list(cmd)
        return _Completed()

    monkeypatch.setattr(subprocess, "run", fake_run)

    executor = SLURMToolExecutor(output_dir=tmp_path, runner_script=Path("runner.sh"))
    state = executor._submit_job(
        tool_name="grelu_optimize",
        tool_input={"target_celltype": "CNhs10505+", "max_iterations": 1},
        slurm_config={"partition": "gpu", "gpus": 1, "memory": "4G"},
    )

    assert state.job_id == "12345678"
    assert state.job_dir is not None
    assert state.job_dir.exists()

    input_path = Path(captured_cmd[captured_cmd.index("--input") + 1])
    output_flag_indices = [i for i, part in enumerate(captured_cmd) if part == "--output"]
    # sbatch itself has a --output flag for slurm_%j.out; the runner script has
    # the final --output flag for output.json.
    output_path = Path(captured_cmd[output_flag_indices[-1] + 1])

    # Critical regression assertion: sbatch args point at the final, live dir.
    assert input_path.exists()
    assert input_path.parent == state.job_dir
    assert output_path.parent == state.job_dir
    assert "tmp_" not in input_path.parent.name

    metadata = json.loads((state.job_dir / "metadata.json").read_text())
    assert metadata["input_file"] == str(input_path)
    assert metadata["output_file"] == str(output_path)
    assert metadata["job_dir"] == str(state.job_dir)
    assert metadata["job_id"] == "12345678"

    # Human-readable job-id lookup may be a symlink; it must not be the path
    # submitted to sbatch.
    job_id_link = tmp_path / "agenticcre_grelu_optimize_12345678"
    assert input_path.parent != job_id_link


def _submit_capturing_cmd(tmp_path: Path, monkeypatch) -> list[str]:
    captured_cmd: list[str] = []

    def fake_run(cmd: list[str], **_: Any) -> _Completed:
        captured_cmd[:] = list(cmd)
        return _Completed()

    monkeypatch.setattr(subprocess, "run", fake_run)
    executor = SLURMToolExecutor(output_dir=tmp_path, runner_script=Path("runner.sh"))
    executor._submit_job(
        tool_name="grelu_optimize",
        tool_input={"max_iterations": 1},
        slurm_config={"partition": "gpu", "gpus": 1},
    )
    return captured_cmd


def test_sbatch_includes_constraint_and_exclude_from_env(tmp_path: Path, monkeypatch) -> None:
    """AGENTICCRE_SLURM_CONSTRAINT/EXCLUDE must propagate to sbatch.

    Mitigation for the 2026-06-02 finding that SLURM scheduled gReLU jobs onto
    Blackwell pro6000 (sm_120) GPUs incompatible with the env's PyTorch; the
    operator must be able to exclude/constrain GPU nodes without code edits.
    """
    monkeypatch.setenv("AGENTICCRE_SLURM_CONSTRAINT", "a100|h100|h200")
    monkeypatch.setenv("AGENTICCRE_SLURM_EXCLUDE", "gpu-i-1,gpu-i-2")

    cmd = _submit_capturing_cmd(tmp_path, monkeypatch)

    assert "--constraint" in cmd
    assert cmd[cmd.index("--constraint") + 1] == "a100|h100|h200"
    assert "--exclude" in cmd
    assert cmd[cmd.index("--exclude") + 1] == "gpu-i-1,gpu-i-2"


def test_sbatch_omits_constraint_and_exclude_when_unset(tmp_path: Path, monkeypatch) -> None:
    """No --constraint/--exclude in the sbatch command unless explicitly set."""
    monkeypatch.delenv("AGENTICCRE_SLURM_CONSTRAINT", raising=False)
    monkeypatch.delenv("AGENTICCRE_SLURM_EXCLUDE", raising=False)

    cmd = _submit_capturing_cmd(tmp_path, monkeypatch)

    assert "--constraint" not in cmd
    assert "--exclude" not in cmd
