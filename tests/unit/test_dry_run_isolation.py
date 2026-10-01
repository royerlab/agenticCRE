"""Dry runs must reach mocks even on a login node with a scheduler."""

import json
from unittest.mock import Mock

import pytest

from agenticcre.cli.main import _run_dry_run
from agenticcre.sdk import client as client_module
from agenticcre.sdk import tools as sdk_tools
from agenticcre.sdk.environment import NodeType
from agenticcre.sdk.slurm_executor import SLURMToolExecutor


@pytest.mark.parametrize("node", [NodeType.LOGIN, NodeType.COMPUTE, NodeType.UNKNOWN])
@pytest.mark.parametrize("mode_env", ["auto", "slurm"])
def test_dry_run_uses_mock_handler_without_submitting(monkeypatch, tmp_path, node, mode_env):
    monkeypatch.setenv("AGENTICCRE_EXECUTION_MODE", mode_env)
    monkeypatch.setattr("agenticcre.sdk.execution.detect_node_type", lambda: node)
    monkeypatch.setattr("agenticcre.sdk.execution.is_slurm_available", lambda: True)
    monkeypatch.setattr(client_module, "get_backend_from_model", lambda **kw: Mock())
    submit = Mock(side_effect=AssertionError("Dry run attempted real computation"))
    monkeypatch.setattr(SLURMToolExecutor, "execute", submit)
    original = client_module.handle_tool_call
    original_tools = sdk_tools.handle_tool_call

    def design(self, goal, **kwargs):
        # Use the real client execution method and real router, not a mock client.
        result = self._execute_tool("decima_optimize", {"target_celltype": "myotome"})
        assert "error" not in result
        return Mock()

    monkeypatch.setattr(client_module.AgenticCREClient, "design", design)
    _run_dry_run("test", "zebrafish", "mock", 2, tmp_path, False, use_ui=False)
    submit.assert_not_called()
    calls = json.loads((tmp_path / "dry_run_trace.json").read_text())["mock_tool_calls"]
    assert [call["tool_name"] for call in calls] == ["decima_optimize"]
    assert client_module.handle_tool_call is original
    assert sdk_tools.handle_tool_call is original_tools


def test_dry_run_restores_handlers_after_backend_failure(monkeypatch):
    import typer

    original = client_module.handle_tool_call
    original_tools = sdk_tools.handle_tool_call
    monkeypatch.setattr(client_module, "get_backend_from_model", Mock(side_effect=RuntimeError("offline")))
    with pytest.raises(typer.Exit) as exc:
        _run_dry_run("test", "zebrafish", "mock", 2, None, False, use_ui=False)
    assert exc.value.exit_code == 1
    assert client_module.handle_tool_call is original
    assert sdk_tools.handle_tool_call is original_tools
