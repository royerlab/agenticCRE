"""The idle-timeout lever must carry the name the Claude CLI reads.

The CLI aborts any MCP tool call that stays silent longer than its idle
ceiling, which defaults to 1800 s. A real in-silico-mutagenesis wait runs far
longer than that, so a design run dies mid-optimization unless the ceiling is
raised. The agent raises it by passing the variable through to the MCP
subprocess environment.

The variable is an external contract with the CLI, so a near-miss name fails
silently: the agent exports it, the CLI ignores it, and the run still dies at
30 minutes with nothing in the log saying why. The CLI states the name in its
own error text:

    ... otherwise set CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT (ms) globally
    (0 disables).

Confirmed against the bundle for CLI 2.1.306. To re-verify after a CLI
upgrade, run `scripts/harness-comparison/probe_cli_timeout.py`, which asserts
that the unprefixed name leaves the ceiling at its 1800000 ms default.
"""
from __future__ import annotations

import inspect

from agenticcre import agent as agent_module

CLI_IDLE_TIMEOUT_ENV = "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"


def _passthrough_source() -> str:
    """The source of the method that builds the MCP subprocess environment."""
    return inspect.getsource(agent_module)


def test_the_passthrough_carries_the_name_the_cli_reads():
    assert CLI_IDLE_TIMEOUT_ENV in _passthrough_source()


def test_the_unprefixed_name_is_not_passed_through():
    """`MCP_TOOL_IDLE_TIMEOUT` is not read by the CLI, so exporting it is a no-op.

    Match on the quoted list entry rather than the bare token, because the
    correct name contains the wrong one as a substring.
    """
    source = _passthrough_source()
    assert '"MCP_TOOL_IDLE_TIMEOUT"' not in source
    assert "'MCP_TOOL_IDLE_TIMEOUT'" not in source
