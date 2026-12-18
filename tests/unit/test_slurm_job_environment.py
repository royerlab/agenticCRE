"""The SLURM submitter exports the paths the coordinator resolved (issue #735).

The coordinator resolves ``decima_checkpoint`` and ``decima_src`` through
``agenticcre.data.paths``: environment variable, then ``configs/paths.yaml``.
``scripts/slurm/slurm_tool_runner.sh`` reads only environment variables. Before
the fix, a path that lived in ``paths.yaml`` never reached the GPU job.

Each test writes the expected path as a literal. No test reads an expected
value from the module under test. No test submits a real job: ``subprocess.run``
is replaced by a recorder.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any, Dict

import pytest

from agenticcre.data import paths
from agenticcre.sdk.slurm_executor import SLURMToolExecutor

RUNNER_VARIABLES = (
    "DECIMA_CHECKPOINT_DIR",
    "AGENTICCRE_DECIMA_CHECKPOINT",
    "DECIMA_SRC_DIR",
)


class _Completed:
    returncode = 0
    stdout = "Submitted batch job 12345678\n"
    stderr = ""


@pytest.fixture
def yaml_only(tmp_path: Path, monkeypatch) -> Path:
    """Configure both paths in a checkout ``configs/paths.yaml`` and nowhere else."""
    for name in RUNNER_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    root = tmp_path / "checkout"
    (root / "configs").mkdir(parents=True)
    (root / "configs" / "paths.yaml").write_text(
        "decima_checkpoint: /data/ckpt/version_0\n"
        "decima_src: /data/src/decima\n"
    )
    monkeypatch.setenv("AGENTICCRE_REPO_ROOT", str(root))
    monkeypatch.setenv("AGENTICCRE_PATHS_FILE", str(tmp_path / "no_shared_config.yaml"))
    monkeypatch.setattr(paths, "_resolve_from_cache", lambda key: None)
    paths.reset_cache()
    yield root
    paths.reset_cache()


def _submit_and_capture_env(tmp_path: Path, monkeypatch) -> Dict[str, str]:
    """Run ``_submit_job`` and return the environment that ``sbatch`` received."""
    captured: Dict[str, Any] = {}

    def fake_run(cmd: list, **kwargs: Any) -> _Completed:
        captured["env"] = kwargs.get("env")
        return _Completed()

    monkeypatch.setattr(subprocess, "run", fake_run)
    executor = SLURMToolExecutor(
        output_dir=tmp_path / "jobs", runner_script=Path("runner.sh")
    )
    executor._submit_job(
        tool_name="decima_predict",
        tool_input={"sequence": "ACGT"},
        slurm_config={"partition": "gpu", "gpus": 1},
    )
    assert captured["env"] is not None, "sbatch got no explicit environment"
    return captured["env"]


def test_paths_yaml_values_reach_the_job_environment(yaml_only, tmp_path, monkeypatch):
    env = _submit_and_capture_env(tmp_path, monkeypatch)

    assert env["DECIMA_CHECKPOINT_DIR"] == "/data/ckpt/version_0"
    assert env["DECIMA_SRC_DIR"] == "/data/src/decima"


def test_operator_checkpoint_variable_is_not_overwritten(yaml_only, tmp_path, monkeypatch):
    monkeypatch.setenv("DECIMA_CHECKPOINT_DIR", "/operator/ckpt")

    env = _submit_and_capture_env(tmp_path, monkeypatch)

    assert env["DECIMA_CHECKPOINT_DIR"] == "/operator/ckpt"
    # The unset source directory still comes from paths.yaml.
    assert env["DECIMA_SRC_DIR"] == "/data/src/decima"


def test_operator_source_variable_is_not_overwritten(yaml_only, tmp_path, monkeypatch):
    monkeypatch.setenv("DECIMA_SRC_DIR", "/operator/src")

    env = _submit_and_capture_env(tmp_path, monkeypatch)

    assert env["DECIMA_SRC_DIR"] == "/operator/src"
    assert env["DECIMA_CHECKPOINT_DIR"] == "/data/ckpt/version_0"


def test_runner_fallback_variable_blocks_the_export(yaml_only, tmp_path, monkeypatch):
    """The runner falls back to AGENTICCRE_DECIMA_CHECKPOINT when the first is unset.

    An operator who set only that name chose the path. The submitter must not add
    DECIMA_CHECKPOINT_DIR, because the runner reads that name first.
    """
    monkeypatch.setenv("AGENTICCRE_DECIMA_CHECKPOINT", "/operator/fallback_ckpt")

    env = _submit_and_capture_env(tmp_path, monkeypatch)

    assert env["AGENTICCRE_DECIMA_CHECKPOINT"] == "/operator/fallback_ckpt"
    assert "DECIMA_CHECKPOINT_DIR" not in env


def test_nothing_is_exported_when_nothing_resolves(tmp_path, monkeypatch):
    for name in RUNNER_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    empty_root = tmp_path / "empty_checkout"
    empty_root.mkdir()
    monkeypatch.setenv("AGENTICCRE_REPO_ROOT", str(empty_root))
    monkeypatch.setenv("AGENTICCRE_PATHS_FILE", str(tmp_path / "no_shared_config.yaml"))
    monkeypatch.setattr(paths, "_resolve_from_cache", lambda key: None)
    paths.reset_cache()
    try:
        env = _submit_and_capture_env(tmp_path, monkeypatch)
    finally:
        paths.reset_cache()

    assert "DECIMA_CHECKPOINT_DIR" not in env
    assert "DECIMA_SRC_DIR" not in env


def test_the_coordinator_environment_is_not_modified(yaml_only, tmp_path, monkeypatch):
    _submit_and_capture_env(tmp_path, monkeypatch)

    assert "DECIMA_CHECKPOINT_DIR" not in os.environ
    assert "DECIMA_SRC_DIR" not in os.environ
