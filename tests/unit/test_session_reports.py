"""Scoped role reports retain master assembly without arbitrary file tools."""
import asyncio
import json
import os
from pathlib import Path

import pytest

from agenticcre.agent import AgenticCREAgent
from agenticcre.mcp import session_reports as reports
from agenticcre.mcp.synthesis_server import create_synthesis_server


def call(tool, args):
    result = asyncio.run(tool.handler(args))
    return result, json.loads(result["content"][0]["text"])


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    directory = tmp_path / "session"
    directory.mkdir()
    monkeypatch.setenv("AGENTICCRE_SESSION_DIR", str(directory))
    return directory


def test_scoped_reports_assemble_master_with_default_sdk_options(tmp_path, monkeypatch):
    monkeypatch.setattr("agenticcre.agent.tempfile.tempdir", str(tmp_path))
    agent = AgenticCREAgent(verbose=False, enable_sdk_hooks=False)
    options = agent._build_options("Design for myotome")
    workspace = Path(options.mcp_servers["synthesis"]["env"]["AGENTICCRE_SESSION_DIR"])
    monkeypatch.setenv("AGENTICCRE_SESSION_DIR", str(workspace))
    payloads = {
        "biologist_report.json": {"organism": "zebrafish", "celltype": "myotome",
                                  "timepoint": "16hpf", "atac_available": False, "candidates": []},
        "ml_prediction_report.json": {"model_used": "decima", "objective_function": "log_gap"},
        "interpretation_report.json": {"per_sequence": [], "blocking_issues": []},
    }
    for name, report in payloads.items():
        result, payload = call(reports.write_session_report_mcp, {"report_name": name, "report": report})
        assert not result["isError"]
        assert Path(payload["path"]).parent == workspace
        result, payload = call(reports.read_session_report_mcp, {"report_name": name})
        assert not result["isError"] and payload["report"] == report
    # A revised report replaces the complete object, not partial/invalid JSON.
    updated = {**payloads["biologist_report.json"], "notes": ["revised"]}
    call(reports.write_session_report_mcp, {"report_name": "biologist_report.json", "report": updated})
    master = agent.get_design_result("Design for myotome").master_report
    assert master is not None and master.audit_json["missing_reports"] == []
    assert (workspace / "master_report.json").is_file()
    assert (workspace / "master_report.md").is_file()
    assert not list(workspace.glob(".report-*.tmp"))


@pytest.mark.parametrize("name", ["../escape.json", "/tmp/escape.json", "sub/biologist_report.json",
                                   "metadata.json", "biologist_report.json/../escape", "", "a\x00b"])
def test_read_and_write_reject_noncanonical_names(workspace, name):
    for tool, args in [(reports.read_session_report_mcp, {"report_name": name}),
                       (reports.write_session_report_mcp, {"report_name": name, "report": {}})]:
        result, payload = call(tool, args)
        assert result["isError"] and "paths are not accepted" in payload["error"]
    assert list(workspace.iterdir()) == []


@pytest.mark.parametrize("extra", ["session_dir", "path", "output_path"])
def test_caller_cannot_override_workspace(workspace, extra):
    result, _ = call(reports.write_session_report_mcp, {
        "report_name": "biologist_report.json", "report": {}, extra: "/tmp",
    })
    assert result["isError"] and list(workspace.iterdir()) == []
    result, _ = call(reports.read_session_report_mcp, {
        "report_name": "biologist_report.json", extra: "/tmp",
    })
    assert result["isError"]


@pytest.mark.parametrize("dangling", [False, True])
def test_leaf_symlinks_cannot_read_or_overwrite_outside(workspace, tmp_path, dangling):
    outside = tmp_path / "outside.json"
    if not dangling:
        outside.write_text('{"private":"unchanged"}')
    (workspace / "biologist_report.json").symlink_to(outside)
    for tool, args in [(reports.read_session_report_mcp, {"report_name": "biologist_report.json"}),
                       (reports.write_session_report_mcp, {"report_name": "biologist_report.json", "report": {}})]:
        result, payload = call(tool, args)
        assert result["isError"] and "symlinks" in payload["error"]
    assert not outside.exists() if dangling else outside.read_text() == '{"private":"unchanged"}'


@pytest.mark.parametrize("kind", ["missing", "relative", "symlink"])
def test_invalid_workspace_has_no_cwd_fallback(tmp_path, monkeypatch, kind):
    monkeypatch.chdir(tmp_path)
    if kind == "missing":
        monkeypatch.delenv("AGENTICCRE_SESSION_DIR", raising=False)
    elif kind == "relative":
        monkeypatch.setenv("AGENTICCRE_SESSION_DIR", ".")
    else:
        alias = tmp_path / "alias"
        alias.symlink_to(tmp_path, target_is_directory=True)
        monkeypatch.setenv("AGENTICCRE_SESSION_DIR", str(alias))
    result, _ = call(reports.write_session_report_mcp, {"report_name": "biologist_report.json", "report": {}})
    assert result["isError"] and not (tmp_path / "biologist_report.json").exists()


@pytest.mark.parametrize("payload", [[], None, {"score": float("nan")}, {"score": float("inf")}, {"a": object()}])
def test_invalid_json_does_not_replace_previous_report(workspace, payload):
    path = workspace / "biologist_report.json"
    path.write_text('{"previous": true}')
    result, _ = call(reports.write_session_report_mcp, {"report_name": path.name, "report": payload})
    assert result["isError"] and json.loads(path.read_text()) == {"previous": True}


@pytest.mark.parametrize("kind", ["missing", "malformed", "array", "directory", "fifo"])
def test_read_rejects_invalid_or_nonregular_report(workspace, kind):
    path = workspace / "biologist_report.json"
    if kind == "malformed":
        path.write_text('{"truncated":')
    elif kind == "array":
        path.write_text("[]")
    elif kind == "directory":
        path.mkdir()
    elif kind == "fifo":
        os.mkfifo(path)
    result, _ = call(reports.read_session_report_mcp, {"report_name": path.name})
    assert result["isError"]


def test_size_limits_prevent_read_or_write(workspace, monkeypatch):
    monkeypatch.setattr(reports, "MAX_REPORT_BYTES", 20)
    path = workspace / "biologist_report.json"
    path.write_text(json.dumps({"a": "x" * 21}))
    original = path.read_bytes()
    result, _ = call(reports.read_session_report_mcp, {"report_name": path.name})
    assert result["isError"]
    result, _ = call(reports.write_session_report_mcp, {"report_name": path.name, "report": {"a": "x" * 21}})
    assert result["isError"] and path.read_bytes() == original


def test_synthesis_registers_both_scoped_tools():
    from unittest.mock import patch
    with patch("agenticcre.mcp.synthesis_server.create_sdk_mcp_server") as create:
        create_synthesis_server()
    names = {tool.name for tool in create.call_args.kwargs["tools"]}
    assert names >= {"read_session_report", "write_session_report", "record_step"}


def test_revision_tools_preserve_prior_issues_in_master_history(workspace, monkeypatch):
    agent = AgenticCREAgent(verbose=False)
    monkeypatch.setattr(agent, "_session_dir", lambda: workspace)
    prior = {"per_sequence": [], "has_blocking_issues": True,
             "blocking_issues": [{"type": "off_target", "severity": "HIGH",
                                  "reason": "strong liver activity"}]}
    revised = {"per_sequence": [], "has_blocking_issues": False, "blocking_issues": []}
    initial_ml = {"model_used": "decima", "objective_function": "log_gap"}
    for name, data in [("ml_prediction_report.json", initial_ml),
                       ("interpretation_report.json", prior),
                       ("ml_prediction_report.json", {**initial_ml, "notes": ["reoptimized"]}),
                       ("interpretation_report.json", revised)]:
        result, _ = call(reports.write_session_report_mcp, {"report_name": name, "report": data})
        assert not result["isError"]
    assert json.loads((workspace / "interpretation_report.round_1.json").read_text()) == prior
    assert json.loads((workspace / "ml_prediction_report.round_1.json").read_text()) == initial_ml
    master = agent.get_design_result("Design").master_report
    assert master is not None and len(master.revise_history) == 1
    assert "off_target" in json.dumps(master.revise_history[0])
    assert not master.interpretation.has_blocking_issues


@pytest.mark.parametrize("name", ["ml_prediction_report.json", "interpretation_report.json"])
def test_snapshot_rounds_are_bounded_immutable_and_retries_idempotent(workspace, name):
    for revision in (0, 1, 2):
        result, _ = call(reports.write_session_report_mcp, {"report_name": name, "report": {"revision": revision}})
        assert not result["isError"]
        result, payload = call(reports.write_session_report_mcp, {"report_name": name, "report": {"revision": revision}})
        assert not result["isError"] and payload["status"] == "unchanged"
    result, _ = call(reports.write_session_report_mcp, {"report_name": name, "report": {"revision": 3}})
    assert result["isError"]
    assert json.loads((workspace / name).read_text()) == {"revision": 2}
    assert json.loads((workspace / name.replace(".json", ".round_1.json")).read_text()) == {"revision": 0}
    assert json.loads((workspace / name.replace(".json", ".round_2.json")).read_text()) == {"revision": 1}
    assert len(list(workspace.glob("*.json"))) == 3


def test_snapshot_symlink_cannot_overwrite_outside(workspace, tmp_path):
    outside = tmp_path / "private.json"
    outside.write_text('{"private": true}')
    canonical = workspace / "interpretation_report.json"
    canonical.write_text('{"initial": true}')
    (workspace / "interpretation_report.round_1.json").symlink_to(outside)
    result, _ = call(reports.write_session_report_mcp, {"report_name": canonical.name, "report": {"new": True}})
    assert result["isError"]
    assert json.loads(canonical.read_text()) == {"initial": True}
    assert json.loads(outside.read_text()) == {"private": True}
