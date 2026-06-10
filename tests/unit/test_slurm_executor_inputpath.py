"""Regression test for the slurm_executor input-path race.

`_submit_job` used to rename the mkdtemp staging dir to a job-ID-based name
*after* sbatch had already baked the --input path (under the staging dir) into
the submitted command. The rename moved the directory out from under the path
the child job was told to read, so the GPU child died in ~2s with
"Error: Input file not found: .../input.json".

The fix keeps the staging dir as the job dir (no rename). This test asserts
that the --input path captured from the sbatch cmd STILL EXISTS on disk after
_submit_job returns. [MHB-demo bugfix 2026-06-09]
"""

import subprocess

from agenticcre.sdk.slurm_executor import SLURMToolExecutor


def test_submit_job_keeps_input_path_on_disk(tmp_path, monkeypatch):
    executor = SLURMToolExecutor(output_dir=tmp_path)

    captured = {}

    def fake_run(cmd, *args, **kwargs):
        captured["cmd"] = list(cmd)
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=0,
            stdout="Submitted batch job 999999",
            stderr="",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    executor._submit_job(
        "decima_optimize",
        {"target_celltype": "myotome"},
        {"partition": "gpu", "gpus": 1},
    )

    cmd = captured["cmd"]
    assert "--input" in cmd, f"--input not found in sbatch cmd: {cmd}"
    input_path = cmd[cmd.index("--input") + 1]

    # The input path baked into the sbatch command must still exist on disk:
    # the staging dir must NOT have been renamed away after submission.
    from pathlib import Path

    assert Path(input_path).exists(), (
        f"input file was renamed away from the path the child job reads: {input_path}"
    )
