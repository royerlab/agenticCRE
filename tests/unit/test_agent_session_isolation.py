"""The agent's CLI subprocess loads no operator settings and no outside MCP server.

Issue #733. A design run must not inherit the operator's global CLAUDE.md, their
SessionStart hooks, their agent definitions or the MCP servers of their login.
Two runs on two machines are then two different experiments.
"""
import pytest
from claude_agent_sdk import ClaudeAgentOptions
from claude_agent_sdk._internal.transport.subprocess_cli import SubprocessCLITransport

from agenticcre.agent import AgenticCREAgent

# The isolation contract, stated here and not read from the code under test.
EXPECTED_SETTING_SOURCES = []
EXPECTED_STRICT_FLAG = "strict-mcp-config"


@pytest.mark.parametrize("task", ["design", "predict", "analyze"])
@pytest.mark.parametrize("profile", ["tool-only", "trusted-shell"])
def test_options_load_no_operator_settings(task, profile):
    agent = AgenticCREAgent(execution_profile=profile, verbose=False)
    options = agent._build_options(task)
    assert options.setting_sources == EXPECTED_SETTING_SOURCES
    assert EXPECTED_STRICT_FLAG in options.extra_args


def test_command_carries_both_flags_and_no_source_name():
    options = AgenticCREAgent(verbose=False)._build_options("design")
    options.cli_path = "/unused/claude"
    command = SubprocessCLITransport(prompt="design", options=options)._build_command()
    assert f"--{EXPECTED_STRICT_FLAG}" in command
    # Two SDK versions spell the empty list differently: "--setting-sources="
    # on 0.2.x and "--setting-sources" plus an empty value on 0.1.x. Neither
    # may name a source.
    flags = [arg for arg in command if arg.startswith("--setting-sources")]
    assert len(flags) == 1, command
    assert flags[0] in ("--setting-sources", "--setting-sources=")
    if flags[0] == "--setting-sources":
        assert command[command.index(flags[0]) + 1] == ""
    for name in ("user", "project", "local"):
        assert name not in " ".join(flags)


def test_a_default_options_object_builds_neither_flag():
    """Guard: the test above fails for the right reason, not by an SDK default.

    It reads the command, not the attribute. On SDK 0.1.x a default options object
    already emits a bare `--setting-sources` with an empty value, so an attribute
    check would pass there with the source change reverted.
    """
    default = ClaudeAgentOptions(cli_path="/unused/claude")
    command = SubprocessCLITransport(prompt="design", options=default)._build_command()
    assert f"--{EXPECTED_STRICT_FLAG}" not in command
    assert default.setting_sources != EXPECTED_SETTING_SOURCES
