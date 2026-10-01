"""The default harness uses file IPC even when verbose logging is disabled."""
import asyncio
import json
from pathlib import Path

from agenticcre.agent import AgenticCREAgent
from agenticcre.mcp.synthesis_server import record_step_mcp


def test_default_workspace_is_concrete_isolated_and_usable(monkeypatch, tmp_path):
    import agenticcre.agent as module
    monkeypatch.setattr(module.tempfile, "tempdir", str(tmp_path))
    monkeypatch.setenv("AGENTICCRE_SESSION_DIR", "/another/session")
    monkeypatch.setenv("SESSION_DIR", "/another/session")
    first, second = AgenticCREAgent(verbose=False), AgenticCREAgent(verbose=False)
    a, b = first._build_options("first"), second._build_options("second")
    assert first._session_dir() != second._session_dir()
    for agent, options in [(first, a), (second, b)]:
        directory = agent._session_dir()
        assert directory.is_dir() and directory.is_absolute()
        assert "${SESSION_DIR}" not in options.system_prompt
        assert all("${SESSION_DIR}" not in role.prompt for role in options.agents.values())
        assert options.env["SESSION_DIR"] == str(directory)
        assert all(config["env"]["AGENTICCRE_SESSION_DIR"] == str(directory)
                   for config in options.mcp_servers.values())
    import os
    assert os.environ["AGENTICCRE_SESSION_DIR"] == "/another/session"
    assert os.environ["SESSION_DIR"] == "/another/session"
    # Simulate the synthesis subprocess's own environment snapshot.
    monkeypatch.setenv("AGENTICCRE_SESSION_DIR", a.mcp_servers["synthesis"]["env"]["AGENTICCRE_SESSION_DIR"])
    response = asyncio.run(record_step_mcp.handler({
        "role": "biologist", "reasoning": "Inspect atlas", "intended_tool": "atlas_search",
    }))
    written = Path(json.loads(response["content"][0]["text"])["written_to"])
    assert written.parent == first._session_dir() and written.exists()
    assert not (second._session_dir() / written.name).exists()


def test_default_workspace_assembles_role_reports_without_logging(monkeypatch, tmp_path):
    monkeypatch.setattr("agenticcre.agent.tempfile.tempdir", str(tmp_path))
    agent = AgenticCREAgent(verbose=False)
    agent._build_options("Design for myotome")
    directory = agent._session_dir()
    reports = {
        "biologist_report.json": {"organism": "zebrafish", "celltype": "myotome",
                                  "timepoint": "16hpf", "atac_available": False, "candidates": []},
        "ml_prediction_report.json": {"model_used": "decima", "objective_function": "log_gap"},
        "interpretation_report.json": {"per_sequence": [], "blocking_issues": []},
    }
    for filename, payload in reports.items():
        (directory / filename).write_text(json.dumps(payload))
    result = agent.get_design_result("Design for myotome")
    assert result.master_report is not None
    assert result.master_report.audit_json["missing_reports"] == []
    assert Path(result.metadata["session_dir"]) == directory
    assert (directory / "master_report.json").exists()
    assert agent._build_options("same session").env["SESSION_DIR"] == str(directory)


def test_explicit_log_dir_remains_report_workspace(tmp_path):
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    options = agent._build_options("goal")
    assert agent._session_dir() == agent._hooks.session_dir
    assert options.env["SESSION_DIR"] == str(agent._session_dir())
    agent._hooks._restore_session_dir_env()
