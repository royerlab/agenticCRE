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
EXPECTED_MS = "14400000"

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

    assert env[IDLE_KEY] == EXPECTED_MS
    assert env[HARD_KEY] == EXPECTED_MS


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
    assert env[IDLE_KEY] == EXPECTED_MS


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

    assert env[IDLE_KEY] == EXPECTED_MS
    assert env[HARD_KEY] == EXPECTED_MS


def test_the_helper_decides_each_key_on_its_own(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A unit check on the helper, independent of agent construction."""
    from agenticcre.agent import _apply_mcp_idle_ceiling

    monkeypatch.delenv(IDLE_KEY, raising=False)
    monkeypatch.delenv(HARD_KEY, raising=False)
    env: dict = {}
    _apply_mcp_idle_ceiling(env)
    assert env == {IDLE_KEY: EXPECTED_MS, HARD_KEY: EXPECTED_MS}
