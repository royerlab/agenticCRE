"""The optimizer lever must not survive the test that set it.

``apply_compute_policy`` pins the optimizer by writing
``$AGENTICCRE_DEFAULT_OPTIMIZER`` into ``os.environ`` so child processes inherit
it. The write is process-global, so without isolation it reaches every later
test in the same run and the role prompts render the other optimizer's branch.

The leaked value depends on the hardware, which is why this was invisible on the
development cluster and red on CI: ``recommend_optimizer`` answers "ledidi" for a
machine with no GPU and no SLURM, and "ism" for one that can reach a GPU.
"""
from __future__ import annotations

import os

import pytest

from agenticcre.cli.compute_policy import apply_compute_policy
from agenticcre.sdk.compute import ComputeProfile
from agenticcre.sdk.prompts import DEFAULT_OPTIMIZER_ENV
from tests.conftest import isolate_default_optimizer_lever


def _github_runner() -> ComputeProfile:
    """A machine with no GPU and no scheduler, which is what CI runs on."""
    return ComputeProfile(
        device="cpu",
        gpu_name=None,
        gpu_count=0,
        gpu_vram_gb=None,
        cpu_count=4,
        ram_gb=16.0,
        slurm_available=False,
        node_type="unknown",
        platform_system="Linux",
        platform_machine="x86_64",
        torch_version="2.4.0",
    )


def test_a_cpu_only_machine_pins_ledidi_into_the_environment():
    """The mechanism exists: pinning writes a value a later test would read."""
    decision = apply_compute_policy("auto", profile=_github_runner())
    assert decision.optimizer == "ledidi"
    assert os.environ[DEFAULT_OPTIMIZER_ENV] == "ledidi"


@pytest.mark.parametrize("before", [None, "ism", "ledidi"])
def test_the_isolation_fixture_restores_what_was_there_before(before, monkeypatch):
    """Absent stays absent, and a set value comes back with its own value.

    Drive the fixture's own generator so the assertion can run after its
    teardown, which a test body cannot otherwise observe.
    """
    monkeypatch.delenv(DEFAULT_OPTIMIZER_ENV, raising=False)
    if before is not None:
        monkeypatch.setenv(DEFAULT_OPTIMIZER_ENV, before)

    fixture = isolate_default_optimizer_lever.__wrapped__()
    next(fixture)

    # Stand in for a test that pins the lever, as the CLI path does.
    os.environ[DEFAULT_OPTIMIZER_ENV] = "ledidi"

    with pytest.raises(StopIteration):
        next(fixture)

    assert os.environ.get(DEFAULT_OPTIMIZER_ENV) == before
