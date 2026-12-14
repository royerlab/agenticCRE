"""Real SDK options constrain tool exposure, including delegated role agents."""
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from claude_agent_sdk import ClaudeAgentOptions
from claude_agent_sdk._internal.transport.subprocess_cli import SubprocessCLITransport
from typer.testing import CliRunner

from agenticcre.agent import AgenticCREAgent
from agenticcre.cli.main import app
from agenticcre.sdk.execution_profile import BLOCKED_BUILTINS, BLOCKED_REPORT_TOOLS, SESSION_REPORT_TOOLS
from agenticcre.sdk.result import DesignResult


@pytest.mark.parametrize("hooks", [False, True])
@pytest.mark.parametrize("organism", ["zebrafish", "human", "mouse"])
def test_default_options_and_roles_have_exact_tool_inventory(hooks, organism, tmp_path, monkeypatch):
    monkeypatch.setattr("agenticcre.agent.tempfile.tempdir", str(tmp_path))
    agent = AgenticCREAgent(organism=organism, enable_sdk_hooks=hooks, verbose=False)
    options = agent._build_options("design")
    assert isinstance(options, ClaudeAgentOptions)
    assert options.permission_mode == "default"
    assert set(options.tools) == {"Task", "AskUserQuestion", "ToolSearch"}
    assert set(options.disallowed_tools) >= set(BLOCKED_BUILTINS)
    assert set(options.allowed_tools).isdisjoint(BLOCKED_BUILTINS)
    assert "mcp__mammalian__*" in options.allowed_tools
    assert "mcp__synthesis__*" not in options.allowed_tools
    assert set(BLOCKED_REPORT_TOOLS).issubset(options.disallowed_tools)
    assert set(BLOCKED_REPORT_TOOLS).isdisjoint(options.allowed_tools)
    assert set(SESSION_REPORT_TOOLS).issubset(options.allowed_tools)
    assert "mcp__synthesis__record_step" in options.allowed_tools
    assert options.agents
    for role in options.agents.values():
        assert role.tools and all(name.startswith("mcp__") for name in role.tools)
        assert set(SESSION_REPORT_TOOLS).issubset(role.tools)
        assert set(BLOCKED_REPORT_TOOLS).isdisjoint(role.tools)
        assert "This profile replaces any earlier Read/Write/Bash report instructions" in role.prompt
    assert agent._result.metadata["execution_profile"] == "tool-only"
    # Verify the installed SDK preserves the exact inventory in its real command
    # serialization. No subprocess, model/API call, or executable is launched.
    options.cli_path = "/unused/claude"
    command = SubprocessCLITransport(prompt="design", options=options)._build_command()
    assert set(command[command.index("--tools") + 1].split(",")) == set(options.tools)
    assert command[command.index("--permission-mode") + 1] == "default"
    assert "Bash" in command[command.index("--disallowedTools") + 1]


def test_no_harness_does_not_restore_builtin_defaults():
    options = AgenticCREAgent(use_harness=False, verbose=False)._build_options("predict")
    assert options.tools == ["ToolSearch"]
    assert not options.agents
    assert "Task" not in options.allowed_tools
    assert "Bash" in options.disallowed_tools
    assert "mcp__synthesis__*" in options.disallowed_tools


def test_trusted_shell_is_explicit_and_preserves_research_behavior():
    agent = AgenticCREAgent(execution_profile="trusted-shell", verbose=False)
    options = agent._build_options("design")
    assert options.permission_mode == "bypassPermissions"
    assert options.tools is None
    assert options.disallowed_tools == []
    assert "mcp__synthesis__*" in options.allowed_tools
    assert all("Bash" in role.tools for role in options.agents.values())
    assert agent._result.metadata["execution_profile"] == "trusted-shell"


@pytest.mark.parametrize("value", ["", "trusted_shell", "TOOL-ONLY", None])
def test_unknown_profile_rejected(value):
    with pytest.raises(ValueError, match="execution_profile"):
        AgenticCREAgent(execution_profile=value)


@pytest.mark.parametrize("profile", ["tool-only", "trusted-shell"])
def test_one_shot_entrypoint_propagates_profile(profile):
    observed = []

    async def fake_run_once(self, goal):
        observed.append(self._build_options(goal))
        return self._result

    with patch.object(AgenticCREAgent, "run_once", fake_run_once):
        asyncio.run(AgenticCREAgent.run("goal", verbose=False, execution_profile=profile))
    assert observed[0].permission_mode == ("default" if profile == "tool-only" else "bypassPermissions")


@pytest.mark.parametrize("no_ui", [False, True])
@pytest.mark.parametrize("profile", [None, "trusted-shell"])
def test_design_cli_profile_reaches_sdk_entrypoints(no_ui, profile):
    kwargs = {}

    async def fake_run(**passed):
        kwargs.update(passed)
        return DesignResult(status="completed")

    args = ["design", "goal"] + (["--no-ui"] if no_ui else [])
    if profile:
        args += ["--execution-profile", profile]
    target = "agenticcre.agent.AgenticCREAgent.run" if no_ui else "agenticcre.cli.stream.StreamingUI.run_agent"
    with patch(target, side_effect=fake_run), patch("agenticcre.cli.compute_policy.apply_compute_policy") as policy:
        policy.return_value.summary_line.return_value = "Optimizer: ism"
        policy.return_value.preflight_warning.return_value = None
        result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output + repr(result.exception)
    assert kwargs["execution_profile"] == (profile or "tool-only")


@pytest.mark.parametrize("profile", [None, "trusted-shell"])
def test_stream_cli_profile_reaches_sdk(profile):
    args = ["stream", "goal", "--once", "--batch"]
    if profile:
        args += ["--execution-profile", profile]
    with patch("agenticcre.cli.stream.StreamingUI.run_agent", new_callable=AsyncMock) as run:
        run.return_value = DesignResult(status="completed")
        result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    assert run.await_args.kwargs["execution_profile"] == (profile or "tool-only")


@pytest.mark.parametrize("command", ["design", "stream"])
def test_cli_rejects_unknown_profile_before_running(command):
    with patch("agenticcre.agent.AgenticCREAgent.run", new_callable=AsyncMock) as run:
        result = CliRunner().invoke(app, [command, "goal", "--execution-profile", "typo"])
    assert result.exit_code != 0
    assert "Choose one of" in result.output
    run.assert_not_awaited()
