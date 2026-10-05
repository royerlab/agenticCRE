"""The `agenticcre design` command must actually reach the compute policy.

Unit-testing `apply_compute_policy` proves the policy is correct. It does not
prove the CLI calls it. That gap is exactly how a previous campaign ran ISM on
all 37 tasks while every log printed "default optimizer: ledidi" -- the lever
was wired into a function nothing called.

These tests drive the real Typer command with only the agent itself stubbed,
and assert on the environment the agent would have inherited.
"""

import os

import pytest
from typer.testing import CliRunner

from agenticcre.cli.main import app
from agenticcre.sdk.prompts import DEFAULT_OPTIMIZER_ENV


@pytest.fixture(autouse=True)
def _clean_env():
    """Restore the lever afterwards, not just before.

    The CLI writes os.environ directly -- it has to, because MCP subprocesses
    inherit the environment. `monkeypatch.delenv(..., raising=False)` records
    nothing to undo when the key is already absent, so the value written during
    the test would survive teardown and pin an optimizer for every later test
    module.
    """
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

    async def _fake_run(**kwargs):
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

    monkeypatch.setattr(AgenticCREAgent, "run", staticmethod(_fake_run))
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


def test_a_typo_fails_the_run_rather_than_picking_one(captured_env):
    result = _run(["design", "a notochord enhancer", "--no-ui", "--optimizer", "addalead"])
    assert result.exit_code != 0
    assert "optimizer" not in captured_env, "the agent must not have been launched"
