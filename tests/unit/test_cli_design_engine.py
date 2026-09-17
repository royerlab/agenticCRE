"""Unit tests for the `agenticcre design --engine sdk|legacy` routing.

These assert which orchestration engine each branch of the `design` command
uses, without running a real agent (everything is mocked):

  - engine="sdk" (default) -> SDK-native AgenticCREAgent (role agents + MCP
    servers + eval-gradable session logs). UI branch via StreamingUI; --no-ui
    branch via AgenticCREAgent.run(...).
  - engine="legacy" -> custom-loop AgenticCREClient (UI via CLIOrchestrator).
  - --dry-run and --demo ignore --engine.

Background: prior to this, `agenticcre design` ran the legacy AgenticCREClient
in every mode and produced ZERO eval-gradable artifacts. See
docs/ and the cli-engine-split note.
"""

from unittest.mock import patch, AsyncMock

import pytest
from typer.testing import CliRunner

from agenticcre.cli import main as cli_main

pytestmark = pytest.mark.unit

runner = CliRunner()


class _StubResult:
    """Minimal DesignResult stand-in for _save_results + .summary()."""

    designed_sequence = "ATCG"
    sequence_provenance = "tool"
    target_celltype = "muscle"
    timepoint = "16hpf"
    scores = {"specificity": 0.7}
    status = "completed"
    success = True
    metadata = {}

    def summary(self):
        return "stub summary"


# --------------------------------------------------------------------------
# _run_plain  (the --no-ui branch)
# --------------------------------------------------------------------------
def test_run_plain_sdk_engine_runs_agent_not_client(tmp_path):
    with patch("agenticcre.agent.AgenticCREAgent.run", new_callable=AsyncMock) as mock_run, \
         patch("agenticcre.sdk.client.AgenticCREClient") as mock_client:
        mock_run.return_value = _StubResult()

        cli_main._run_plain(
            "goal", "zebrafish", "claude-opus-4-7", 5, tmp_path, False,
            "auto", 30.0, "sdk",
        )

        mock_run.assert_awaited_once()
        kwargs = mock_run.await_args.kwargs
        assert kwargs["goal"] == "goal"
        assert kwargs["model"] == "claude-opus-4-7"
        assert kwargs["log_dir"] == str(tmp_path)
        # batch mode has no human -> interactive gates must be off
        assert kwargs["confirm_design_plan"] is False
        assert kwargs["clarify_at_start"] is False
        # legacy engine must NOT be constructed
        mock_client.assert_not_called()
        # flat artifacts persisted for the design contract
        assert (tmp_path / "design_result.json").exists()


def test_run_plain_legacy_engine_runs_client_not_agent(tmp_path):
    with patch("agenticcre.sdk.client.AgenticCREClient") as mock_client, \
         patch("agenticcre.agent.AgenticCREAgent.run", new_callable=AsyncMock) as mock_run:
        mock_client.return_value.design.return_value = _StubResult()

        cli_main._run_plain(
            "goal", "zebrafish", "claude-opus-4-7", 5, tmp_path, False,
            "auto", 30.0, "legacy",
        )

        mock_client.assert_called_once()
        mock_client.return_value.design.assert_called_once()
        mock_run.assert_not_awaited()


def test_sdk_engine_bridges_execution_mode_to_env(tmp_path, monkeypatch):
    monkeypatch.delenv("AGENTICCRE_EXECUTION_MODE", raising=False)
    captured = {}

    async def fake_run(**kwargs):
        import os
        captured["env"] = os.environ.get("AGENTICCRE_EXECUTION_MODE")
        return _StubResult()

    with patch("agenticcre.agent.AgenticCREAgent.run", side_effect=fake_run):
        cli_main._run_plain(
            "goal", "zebrafish", "claude-opus-4-7", 5, tmp_path, False,
            "slurm", 30.0, "sdk",
        )

    assert captured["env"] == "slurm"


# --------------------------------------------------------------------------
# _run_with_ui  (the default UI branch)
# --------------------------------------------------------------------------
def test_run_with_ui_sdk_uses_streaming_ui(tmp_path):
    with patch("agenticcre.cli.stream.StreamingUI") as mock_ui_cls, \
         patch("agenticcre.cli.main.CLIOrchestrator") as mock_orch:
        ui = mock_ui_cls.return_value
        ui.run_agent = AsyncMock(return_value=_StubResult())

        cli_main._run_with_ui(
            "goal", "zebrafish", "claude-opus-4-7", 5, tmp_path, False,
            "auto", 30.0, "sdk",
        )

        ui.run_agent.assert_awaited_once()
        kwargs = ui.run_agent.await_args.kwargs
        assert kwargs["prompt"] == "goal"
        assert kwargs["model"] == "claude-opus-4-7"
        assert kwargs["log_dir"] == str(tmp_path)
        assert kwargs["repl"] is False  # one-shot, not REPL
        mock_orch.assert_not_called()
        assert (tmp_path / "design_result.json").exists()


def test_run_with_ui_legacy_uses_orchestrator(tmp_path):
    with patch("agenticcre.cli.main.CLIOrchestrator") as mock_orch, \
         patch("agenticcre.cli.main.AgenticCREDisplay"), \
         patch("agenticcre.cli.stream.StreamingUI") as mock_ui_cls:
        mock_orch.return_value.run.return_value = _StubResult()

        cli_main._run_with_ui(
            "goal", "zebrafish", "claude-opus-4-7", 5, tmp_path, False,
            "auto", 30.0, "legacy",
        )

        mock_orch.assert_called_once()
        mock_orch.return_value.run.assert_called_once()
        mock_ui_cls.assert_not_called()


# --------------------------------------------------------------------------
# dispatch:  default engine + --dry-run / --demo ignore --engine
# --------------------------------------------------------------------------
def test_default_engine_is_sdk():
    """`design <goal> --no-ui` with no --engine routes to the SDK agent."""
    with patch("agenticcre.agent.AgenticCREAgent.run", new_callable=AsyncMock) as mock_run, \
         patch("agenticcre.sdk.client.AgenticCREClient") as mock_client:
        mock_run.return_value = _StubResult()

        result = runner.invoke(cli_main.app, ["design", "goal", "--no-ui"])

        assert result.exit_code == 0, result.output
        mock_run.assert_awaited_once()
        # sdk default model is opus-4-7 (no raw temperature sent)
        assert mock_run.await_args.kwargs["model"] == "claude-opus-4-7"
        mock_client.assert_not_called()


def test_legacy_engine_default_model_is_temperature_safe():
    """--engine legacy defaults to claude-opus-4-6 (the legacy client sends a
    temperature that opus-4-7 rejects)."""
    with patch("agenticcre.sdk.client.AgenticCREClient") as mock_client, \
         patch("agenticcre.agent.AgenticCREAgent.run", new_callable=AsyncMock) as mock_run:
        mock_client.return_value.design.return_value = _StubResult()

        result = runner.invoke(
            cli_main.app, ["design", "goal", "--no-ui", "--engine", "legacy"]
        )

        assert result.exit_code == 0, result.output
        assert mock_client.call_args.kwargs["model"] == "claude-opus-4-6"
        mock_run.assert_not_awaited()


def test_dry_run_ignores_engine_and_uses_dry_run_path():
    """--dry-run must stay on its mock-tool path regardless of --engine sdk."""
    with patch("agenticcre.cli.main._run_dry_run") as mock_dry, \
         patch("agenticcre.cli.main._run_plain") as mock_plain, \
         patch("agenticcre.cli.main._run_with_ui") as mock_ui:
        result = runner.invoke(
            cli_main.app, ["design", "goal", "--dry-run", "--engine", "sdk"]
        )

        assert result.exit_code == 0, result.output
        mock_dry.assert_called_once()
        mock_plain.assert_not_called()
        mock_ui.assert_not_called()


def test_demo_mode_unaffected_by_engine():
    """--demo is engine-independent replay; no engine should be constructed."""
    with patch("agenticcre.cli.main._run_demo_mode") as mock_demo, \
         patch("agenticcre.cli.main._run_plain") as mock_plain, \
         patch("agenticcre.cli.main._run_with_ui") as mock_ui:
        result = runner.invoke(
            cli_main.app, ["design", "goal", "--demo", "--engine", "sdk"]
        )

        assert result.exit_code == 0, result.output
        mock_demo.assert_called_once()
        mock_plain.assert_not_called()
        mock_ui.assert_not_called()
