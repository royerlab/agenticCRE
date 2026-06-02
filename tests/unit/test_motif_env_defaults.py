"""Tests for motif/reference environment propagation and lab-local defaults."""

from __future__ import annotations

from pathlib import Path

import pytest


def test_cisbp_lab_default_resolves_when_present(monkeypatch: pytest.MonkeyPatch) -> None:
    import agenticcre.sdk.tools.comp_bio_tools as cb

    monkeypatch.delenv("AGENTICCRE_CISBP_PWM_DIR", raising=False)
    default = Path("/hpc/projects/data.science/yangjoon.kim/celloracle_data/motif_data")
    if not default.is_dir():
        pytest.skip("lab-local CisBP motif directory not present")

    resolved = cb._resolve_pwm_dir("cisbp")
    assert resolved == default


def test_agent_options_forward_motif_and_reference_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from agenticcre.agent import AgenticCREAgent

    monkeypatch.setenv("AGENTICCRE_MOUSE_FASTA", "/tmp/mouse.fa")
    monkeypatch.setenv("AGENTICCRE_HOCOMOCO_V12_PWM_DIR", "/tmp/hocomoco")
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)

    opts = agent._build_options("test env propagation")

    assert opts.env["AGENTICCRE_MOUSE_FASTA"] == "/tmp/mouse.fa"
    assert opts.env["AGENTICCRE_HOCOMOCO_V12_PWM_DIR"] == "/tmp/hocomoco"
    default_cisbp = Path("/hpc/projects/data.science/yangjoon.kim/celloracle_data/motif_data")
    if default_cisbp.is_dir():
        assert opts.env["AGENTICCRE_CISBP_PWM_DIR"] == str(default_cisbp)


def test_agent_options_forward_slurm_gpu_steering_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """SLURM GPU-steering + Borzoi-batch env must reach the MCP subprocess.

    The SLURM submission and Borzoi evolve run inside the MCP server
    subprocess, so AGENTICCRE_SLURM_CONSTRAINT/EXCLUDE (mitigation for the
    Blackwell pro6000 incompatibility) and AGENTICCRE_BORZOI_EVOLVE_BATCH must
    be forwarded, or operator overrides set in the launching shell are lost.
    """
    from agenticcre.agent import AgenticCREAgent

    monkeypatch.setenv("AGENTICCRE_SLURM_EXCLUDE", "gpu-i-1,gpu-i-2")
    monkeypatch.setenv("AGENTICCRE_SLURM_CONSTRAINT", "a100|h100|h200")
    monkeypatch.setenv("AGENTICCRE_BORZOI_EVOLVE_BATCH", "2")
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)

    opts = agent._build_options("test slurm env propagation")

    assert opts.env["AGENTICCRE_SLURM_EXCLUDE"] == "gpu-i-1,gpu-i-2"
    assert opts.env["AGENTICCRE_SLURM_CONSTRAINT"] == "a100|h100|h200"
    assert opts.env["AGENTICCRE_BORZOI_EVOLVE_BATCH"] == "2"
