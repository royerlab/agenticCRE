"""The `agenticcre design` command must actually reach the compute policy.

Unit-testing `apply_compute_policy` proves the policy is correct. It does not
prove the CLI calls it. That gap is exactly how a previous campaign ran ISM on
every task while every log printed "default optimizer: ledidi" -- the lever
was wired into a function nothing called.

These tests drive the real Typer command with the agent and package probes stubbed,
and assert on the environment the agent would have inherited.
"""

import os

import pytest
from click import unstyle
from typer.testing import CliRunner

from agenticcre.cli.main import app
from agenticcre.sdk import compute
from agenticcre.sdk.prompts import DEFAULT_OPTIMIZER_ENV


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    """Restore the lever afterwards, not just before.

    The CLI writes os.environ directly -- it has to, because MCP subprocesses
    inherit the environment. `monkeypatch.delenv(..., raising=False)` records
    nothing to undo when the key is already absent, so the value written during
    the test would survive teardown and pin an optimizer for every later test
    module.
    """
    monkeypatch.setenv("AGENTICCRE_EXECUTION_MODE", "auto")
    before = os.environ.get(DEFAULT_OPTIMIZER_ENV)
    os.environ.pop(DEFAULT_OPTIMIZER_ENV, None)
    try:
        yield
    finally:
        os.environ.pop(DEFAULT_OPTIMIZER_ENV, None)
        if before is not None:
            os.environ[DEFAULT_OPTIMIZER_ENV] = before


@pytest.fixture
def captured_env(monkeypatch):
    """Stub the agent, recording the optimizer lever as it was at launch."""
    seen = {}
    monkeypatch.setattr(compute, "_ledidi_importable", lambda: True)
    monkeypatch.setattr(compute, "_module_discoverable", lambda name: True)

    async def _fake_run(**kwargs):
        print("<agent started>")
        seen["optimizer"] = os.environ.get(DEFAULT_OPTIMIZER_ENV)

        class _Result:
            status = "completed"
            error_message = None
            sequences = []
            reasoning_trace = None

            def summary(self):
                return "<stub DesignResult>"

        return _Result()

    from agenticcre.agent import AgenticCREAgent
    from agenticcre.cli.stream import StreamingUI

    monkeypatch.setattr(AgenticCREAgent, "run", staticmethod(_fake_run))
    monkeypatch.setattr(StreamingUI, "run_agent", staticmethod(_fake_run))
    return seen


def _run(args):
    return CliRunner().invoke(app, args)


def test_explicit_ledidi_reaches_the_agent(captured_env):
    result = _run(["design", "a notochord enhancer", "--no-ui", "--optimizer", "ledidi"])
    assert result.exit_code == 0, result.output
    assert captured_env["optimizer"] == "ledidi"


def test_explicit_ism_reaches_the_agent(captured_env):
    result = _run(["design", "a notochord enhancer", "--no-ui", "--optimizer", "ism"])
    assert result.exit_code == 0, result.output
    assert captured_env["optimizer"] == "ism"


def test_auto_pins_something_valid(captured_env):
    """On the HPC login node this resolves to ism; on a laptop, ledidi. Either
    is fine — what matters is that the lever is never left unset."""
    result = _run(["design", "a notochord enhancer", "--no-ui"])
    assert result.exit_code == 0, result.output
    assert captured_env["optimizer"] in ("ism", "ledidi")


def test_the_chosen_optimizer_is_reported_to_the_user(captured_env):
    """A silent lever is how the last one went unnoticed for a whole pilot."""
    result = _run(["design", "a notochord enhancer", "--no-ui", "--optimizer", "ledidi"])
    assert "ledidi" in result.output.lower()


@pytest.mark.parametrize("ui_args", [[], ["--no-ui"]], ids=["ui", "no-ui"])
@pytest.mark.parametrize("ledidi, missing", [(False, "ledidi, grelu"), (True, "grelu")])
def test_missing_runtime_stops_local_run_before_agent_launch(
    captured_env, monkeypatch, ui_args, ledidi, missing, tmp_path
):
    """A known failure must not trigger a model request or create output."""
    monkeypatch.setattr(compute, "_ledidi_importable", lambda: ledidi)
    monkeypatch.setattr(compute, "_module_discoverable", lambda name: name != "grelu")
    monkeypatch.setenv("COLUMNS", "40")
    monkeypatch.setattr(
        compute, "optimizer_install_command",
        lambda optimizer: "uv pip install --python /opt/venv/bin/python 'agenticcre[ledidi]'",
    )
    destination = tmp_path / "results"
    result = _run(["design", "test", *ui_args, "--optimizer", "ledidi",
                   "--execution", "direct", "--output", str(destination)])
    assert result.exit_code == 1, result.output
    output = unstyle(result.output)
    assert f"(missing: {missing})" in output
    assert "Stopped before sending a model request" in output
    install_command = "uv pip install --python /opt/venv/bin/python 'agenticcre[ledidi]'"
    assert install_command in output.splitlines()
    assert (
        "Install the missing packages into this environment, then run the command again:"
        in " ".join(output.split())
    )
    assert (
        output.index("Stopped before sending a model request.")
        < output.index("Install the missing packages")
        < output.index(install_command)
        < output.index("For offline playback")
    )
    assert "agenticcre design --demo" in " ".join(output.split())
    assert not captured_env
    assert not destination.exists()


def test_auto_on_laptop_stops_before_login_or_request(captured_env, monkeypatch):
    from dataclasses import replace
    from agenticcre.cli import compute_policy

    profile = replace(compute.probe_compute(), device="cpu", slurm_available=False,
                      platform_system="Darwin", platform_machine="arm64")
    monkeypatch.setattr(compute_policy, "probe_compute", lambda: profile)
    monkeypatch.setattr(compute, "_ledidi_importable", lambda: False)
    monkeypatch.setattr("agenticcre.sdk.environment.should_use_slurm", lambda mode: False)
    result = _run(["design", "test"])
    assert result.exit_code == 1, result.output
    assert "Stopped before sending" in result.output
    assert "Model:" not in result.output
    assert not captured_env


def test_local_probe_does_not_claim_remote_failure(captured_env, monkeypatch):
    monkeypatch.setattr(compute, "_ledidi_importable", lambda: False)
    monkeypatch.setattr(
        compute, "optimizer_install_command",
        lambda optimizer: "uv pip install --python /opt/venv/bin/python 'agenticcre[ledidi]'",
    )
    result = _run(["design", "test", "--optimizer", "ledidi", "--execution", "slurm"])
    assert result.exit_code == 0, result.output
    output = unstyle(result.output)
    assert output.index("remote environment is unverified") < output.index("<agent started>")
    assert (
        "uv pip install --python /opt/venv/bin/python 'agenticcre[ledidi]'"
        not in " ".join(output.split())
    )
    assert "Install the missing packages" not in output


def test_install_command_is_printed_verbatim(captured_env, monkeypatch):
    """A path can hold text that Rich reads as an emoji code, such as :rocket:."""
    command = "uv pip install --python /opt/:rocket:/bin/python 'agenticcre[ledidi]'"
    monkeypatch.setattr(compute, "_ledidi_importable", lambda: False)
    monkeypatch.setattr(compute, "optimizer_install_command", lambda optimizer: command)
    result = _run(["design", "test", "--optimizer", "ledidi", "--execution", "direct"])
    assert result.exit_code == 1, result.output
    assert command in unstyle(result.output).splitlines()
    assert not captured_env


def test_optimizer_help_describes_environment_install_advice(monkeypatch):
    monkeypatch.setenv("COLUMNS", "240")
    result = _run(["design", "--help"])
    assert result.exit_code == 0, result.output
    output = " ".join(unstyle(result.output).replace("│", " ").split())
    assert "pip install -e" not in output
    assert "The base install and .[dev] omit both packages." in output
    assert (
        "With the default engine, a local run that lacks them stops before any "
        "model request and prints the install command for this environment."
        in output
    )


def test_importable_ledidi_does_not_warn(captured_env):
    """An explicit pin alone must never trigger an install warning."""
    result = _run(["design", "a notochord enhancer", "--no-ui", "--optimizer", "ledidi"])
    assert result.exit_code == 0, result.output
    output = unstyle(result.output)
    assert "Warning —" not in output and "missing:" not in output


def test_cassette_summary_bypasses_the_compute_probe(monkeypatch):
    """Imported reporter cassettes already have their optimizer pinned."""
    from agenticcre.cli.main import _optimizer_summary

    monkeypatch.setattr(
        "agenticcre.cli.compute_policy.apply_compute_policy",
        lambda flag: pytest.fail("cassette summary called the compute policy"),
    )
    line, warning, install_command = _optimizer_summary("ledidi", reporter_cassette=object())
    assert "imported reporter cassette" in line
    assert warning is None
    assert install_command is None


def test_a_typo_fails_the_run_rather_than_picking_one(captured_env):
    result = _run(["design", "a notochord enhancer", "--no-ui", "--optimizer", "addalead"])
    assert result.exit_code != 0
    assert "optimizer" not in captured_env, "the agent must not have been launched"
