"""The agent must raise the CLI's MCP tool ceiling before an optimizer call.

The Claude CLI aborts an MCP tool that sends no response or progress for
``CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT``, and clamps that ceiling to
``MCP_TOOL_TIMEOUT``. Its own idle default is 1800000 ms. Every optimizer call
in this product runs longer than that: ``ledidi_optimize`` at 500 bp was
aborted after 2381 s on macOS on 2026-12-18 against a predicted 85 min, and the
run produced no sequence (issue #765).

The expected value is written here as a literal, not read from the module, so
that a change to the module fails a test instead of moving the expectation.
"""
from __future__ import annotations

from pathlib import Path

import pytest

IDLE_KEY = "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"
HARD_KEY = "MCP_TOOL_TIMEOUT"

# Four hours in milliseconds. scripts/harness-comparison/prepare_repeats.py
# pins the same number, so the product and the benchmark agree.
EXPECTED_IDLE_MS = "14400000"

#: The hard key gets the largest CLI default known, not the idle value.
#: Writing 14400000 here cut the bundled 2.1.63 ceiling (parseInt(...)||1e8)
#: by a factor of 6.9. Both are literals, not read from agent.py.
EXPECTED_HARD_MS = "100000000"

# The CLI's own default, which this fix exists to replace. A test that read the
# ceiling from the module could not tell these two apart.
CLI_DEFAULT_MS = "1800000"


def _options(tmp_path: Path):
    from agenticcre.agent import AgenticCREAgent

    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    return agent._build_options("test the mcp idle ceiling")


def test_both_keys_reach_the_cli_when_the_person_sets_neither(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Nobody following the README exports either key, so the agent must."""
    monkeypatch.delenv(IDLE_KEY, raising=False)
    monkeypatch.delenv(HARD_KEY, raising=False)

    env = _options(tmp_path).env

    assert env[IDLE_KEY] == EXPECTED_IDLE_MS
    assert env[HARD_KEY] == EXPECTED_HARD_MS


def test_the_ceiling_is_not_the_cli_default(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """1800000 ms is the value that killed the run. It must not be the answer."""
    monkeypatch.delenv(IDLE_KEY, raising=False)
    monkeypatch.delenv(HARD_KEY, raising=False)

    env = _options(tmp_path).env

    assert env[IDLE_KEY] != CLI_DEFAULT_MS
    assert int(env[IDLE_KEY]) > int(CLI_DEFAULT_MS)


def test_an_exported_idle_key_is_kept(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv(IDLE_KEY, "600000")
    monkeypatch.delenv(HARD_KEY, raising=False)

    env = _options(tmp_path).env

    assert env[IDLE_KEY] == "600000"


def test_an_exported_hard_key_is_kept_and_the_idle_key_still_rises(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The hard key clamps the idle key, so each key is decided on its own.

    scripts/harness-comparison/probe_cli_timeout.py measured the clamp against
    the pinned CLI binary: idle 14400000 with hard 120000 gives 120000.
    """
    monkeypatch.delenv(IDLE_KEY, raising=False)
    monkeypatch.setenv(HARD_KEY, "7200000")

    env = _options(tmp_path).env

    assert env[HARD_KEY] == "7200000"
    assert env[IDLE_KEY] == EXPECTED_IDLE_MS


def test_an_empty_export_does_not_count_as_a_choice(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """``export CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT=`` is not a ceiling.

    An empty string reaches the CLI as no value at all, which would leave the
    1800000 ms default in force while looking like the person chose it.
    """
    monkeypatch.setenv(IDLE_KEY, "   ")
    monkeypatch.setenv(HARD_KEY, "")

    env = _options(tmp_path).env

    assert env[IDLE_KEY] == EXPECTED_IDLE_MS
    assert env[HARD_KEY] == EXPECTED_HARD_MS


def test_the_helper_decides_each_key_on_its_own(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A unit check on the helper, independent of agent construction."""
    from agenticcre.agent import _apply_mcp_idle_ceiling

    monkeypatch.delenv(IDLE_KEY, raising=False)
    monkeypatch.delenv(HARD_KEY, raising=False)
    env: dict = {}
    _apply_mcp_idle_ceiling(env)
    assert env == {IDLE_KEY: EXPECTED_IDLE_MS, HARD_KEY: EXPECTED_HARD_MS}


def test_the_hard_key_is_never_set_below_a_known_cli_default(monkeypatch):
    """The reduction this change exists not to make.

    The bundled CLI 2.1.63 reads MCP_TOOL_TIMEOUT as
    ``parseInt(process.env.MCP_TOOL_TIMEOUT||"",10)||pu1`` with ``pu1 = 1e8``,
    so its hard ceiling is 27.8 hours. Writing the idle value there would have
    cut it to 4 hours. Both numbers are literals here.
    """
    from agenticcre.agent import _apply_mcp_idle_ceiling

    # Another module exports these, and a chosen value is honoured, so this
    # test is order-dependent without the two deletes.
    monkeypatch.delenv(IDLE_KEY, raising=False)
    monkeypatch.delenv(HARD_KEY, raising=False)
    env = {}
    _apply_mcp_idle_ceiling(env)
    assert int(env["MCP_TOOL_TIMEOUT"]) >= 100000000
    assert int(env["MCP_TOOL_TIMEOUT"]) > int(env["CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"])


def test_the_idle_key_still_governs_the_effective_ceiling(monkeypatch):
    """min(idle, hard) is what the CLI applies, and it must be 4 hours."""
    from agenticcre.agent import _apply_mcp_idle_ceiling

    monkeypatch.delenv(IDLE_KEY, raising=False)
    monkeypatch.delenv(HARD_KEY, raising=False)
    env = {}
    _apply_mcp_idle_ceiling(env)
    effective = min(int(env["CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"]),
                    int(env["MCP_TOOL_TIMEOUT"]))
    assert effective == 14400000


@pytest.mark.parametrize("bad", ["4h", "14400000ms", "0", "-1", "abc", "1e8"])
def test_a_value_the_cli_cannot_read_is_replaced_and_announced(monkeypatch, bad):
    """``parseInt(bad,10)||default`` restores the default the export removed.

    ``0`` is in this list on purpose: the CLI message says 0 disables the
    timeout, and ``||`` makes 0 fall back to the default instead.
    """
    from agenticcre.agent import _apply_mcp_idle_ceiling

    monkeypatch.setenv("CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT", bad)
    env = {}
    with pytest.warns(RuntimeWarning, match="not a positive whole number"):
        _apply_mcp_idle_ceiling(env)
    assert env["CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"] == "14400000"


def test_a_numeric_choice_is_still_kept(monkeypatch):
    """The replacement above must not swallow a real choice."""
    monkeypatch.setenv("CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT", "28800000")
    env = {}
    from agenticcre.agent import _apply_mcp_idle_ceiling
    _apply_mcp_idle_ceiling(env)
    assert "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT" not in env
