"""Tests for M3: synthesis MCP server (report_subagent + verification_subagent)."""
import asyncio
import json
from pathlib import Path

import pytest

from agenticcre.mcp.synthesis_server import (
    _build_design_report,
    _verify_design,
    _list_artifacts,
    _load_observation_log,
    create_synthesis_server,
    record_step_mcp,
    report_subagent_mcp,
    verification_subagent_mcp,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _write_metadata(session_dir: Path, **overrides):
    metadata = {
        "session_id": "test123",
        "goal": "Design a midbrain-hindbrain-boundary enhancer at 16hpf",
        "model": "claude-sonnet-4-5",
        "start_time": "2026-05-04T12:00:00",
        "end_time": "2026-05-04T12:30:00",
    }
    metadata.update(overrides)
    (session_dir / "metadata.json").write_text(json.dumps(metadata, indent=2))


def _write_observation_log(session_dir: Path, records):
    path = session_dir / "observation_log.jsonl"
    with open(path, "w") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")


def _good_observation_log():
    return [
        {
            "step": 1, "timestamp": "2026-05-04T12:00:01",
            "tool": "decima_filter_tasks", "args_summary": '{"celltype": "MHB"}',
            "result_summary": '{"target_count": 3}',
            "reasoning": "Verifying MHB exists in Decima before optimizing.",
            "risk_tier": "LOW", "success": True, "duration_s": 0.4,
            "artifacts": [],
        },
        {
            "step": 2, "timestamp": "2026-05-04T12:01:00",
            "tool": "decima_optimize",
            "args_summary": '{"target_celltype": "MHB", "objective_mode": "log_gap"}',
            "result_summary": '{"best_score": 1.31}',
            "reasoning": "Per docs/research/MHB-benchmark.md, log_gap gives "
                         "the cleanest specificity profile for lightsheet imaging.",
            "risk_tier": "HIGH", "success": True, "duration_s": 1820.5,
            "artifacts": [],
        },
        {
            "step": 3, "timestamp": "2026-05-04T12:30:00",
            "tool": "compute_qc_score",
            "args_summary": '{"sequence": "...", "target_mean": 1.5}',
            "result_summary": '{"overall_status": "PASS"}',
            "reasoning": "Composing the QC verdict from gathered measurements.",
            "risk_tier": "LOW", "success": True, "duration_s": 0.1,
            "artifacts": [],
        },
    ]


def _good_qc_report():
    return {
        "overall_status": "PASS",
        "composite_score": 0.85,
        "metrics": {
            "target_mean": 1.5, "background_mean": 0.3,
            "log_gap": 1.61,
            "n_off_targets": 24,
            "off_targets_above_50pct_target": 2,
            "off_targets_above_target": 0,
            "naturalness": 0.7,
            "gc_content": 0.52,
            "longest_homopolymer": 4,
            "expected_motifs": ["Sox2", "Pax6"],
            "motifs_found": ["Sox2", "Pax6"],
        },
        "blocking_issues": [],
        "warnings": [],
        "recommendations": [],
        "target_celltype": "midbrain_hindbrain_boundary",
        "timepoint": "16hpf",
        "component_scores": {
            "expression": 0.75, "specificity": 1.0, "ot_safety": 0.92,
            "naturalness": 0.7, "motif": 1.0, "complexity": 1.0,
        },
    }


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------


def test_load_observation_log_empty(tmp_path):
    assert _load_observation_log(tmp_path) == []


def test_load_observation_log_skips_invalid_lines(tmp_path):
    (tmp_path / "observation_log.jsonl").write_text(
        json.dumps({"step": 1, "tool": "x"}) + "\n"
        "not json\n"
        + json.dumps({"step": 2, "tool": "y"}) + "\n"
    )
    obs = _load_observation_log(tmp_path)
    assert len(obs) == 2


def test_list_artifacts_categorizes(tmp_path):
    (tmp_path / "trajectory_seed1.csv").write_text("round,score\n1,0.5")
    (tmp_path / "best_design.fasta").write_text(">seq\nATCG")
    (tmp_path / "fig1.png").write_bytes(b"\x89PNG")
    (tmp_path / "results.json").write_text("{}")
    (tmp_path / "metadata.json").write_text("{}")  # excluded

    a = _list_artifacts(tmp_path)
    assert any("trajectory_seed1" in p for p in a["trajectories"])
    assert any("best_design" in p for p in a["fastas"])
    assert any("fig1.png" in p for p in a["figures"])
    assert any("results.json" in p for p in a["jsons"])
    assert not any("metadata.json" in p for p in a["jsons"])


# ---------------------------------------------------------------------------
# Design report
# ---------------------------------------------------------------------------


def test_design_report_includes_required_sections(tmp_path):
    _write_metadata(tmp_path)
    _write_observation_log(tmp_path, _good_observation_log())
    (tmp_path / "qc_report.json").write_text(json.dumps(_good_qc_report()))
    (tmp_path / "trajectory_seed42.csv").write_text("round,score\n0,0.1\n1,1.31")

    report = _build_design_report(tmp_path)
    for section in (
        "# Design Report",
        "## Executive Summary",
        "## Methods",
        "## Results",
        "## Quality Control",
        "## Reasoning Trace",
        "## Artifacts",
        "## Reproducibility",
    ):
        assert section in report, f"missing section: {section}"


def test_design_report_includes_qc_verdict(tmp_path):
    _write_metadata(tmp_path)
    _write_observation_log(tmp_path, _good_observation_log())
    (tmp_path / "qc_report.json").write_text(json.dumps(_good_qc_report()))
    report = _build_design_report(tmp_path)
    assert "PASS" in report
    assert "0.850" in report or "0.85" in report  # composite_score
    assert "midbrain_hindbrain_boundary" in report


def test_design_report_quotes_reasoning_verbatim(tmp_path):
    """The reasoning trace must include the LLM's text quoted, not summarized."""
    _write_metadata(tmp_path)
    _write_observation_log(tmp_path, _good_observation_log())
    report = _build_design_report(tmp_path)
    assert "Per docs/research/MHB-benchmark.md, log_gap gives" in report
    assert "Verifying MHB exists in Decima before optimizing." in report


def test_design_report_handles_missing_qc(tmp_path):
    _write_metadata(tmp_path)
    _write_observation_log(tmp_path, _good_observation_log())
    # No qc_report.json
    report = _build_design_report(tmp_path)
    assert "No QC report on disk" in report
    # Reasoning trace section still present
    assert "## Reasoning Trace" in report


def test_design_report_handles_empty_session(tmp_path):
    _write_metadata(tmp_path)
    # No observation log, no QC
    report = _build_design_report(tmp_path)
    assert "no observation log" in report.lower()


def test_report_subagent_writes_file(tmp_path):
    _write_metadata(tmp_path)
    _write_observation_log(tmp_path, _good_observation_log())
    (tmp_path / "qc_report.json").write_text(json.dumps(_good_qc_report()))

    args = {"session_dir": str(tmp_path)}
    # @tool wraps the async fn in an SdkMcpTool whose .handler is callable.
    result = asyncio.run(report_subagent_mcp.handler(args))
    payload = json.loads(result["content"][0]["text"])
    assert payload["report_path"].endswith("design_report.md")
    assert (tmp_path / "design_report.md").exists()
    assert payload["observation_count"] == 3
    assert payload["qc_present"] is True


def test_report_subagent_resolves_relative_output_inside_session(tmp_path):
    session_dir = tmp_path / "session"
    session_dir.mkdir()
    _write_metadata(session_dir)

    result = asyncio.run(report_subagent_mcp.handler({
        "session_dir": str(session_dir),
        "output_path": "reports/design.md",
    }))
    payload = json.loads(result["content"][0]["text"])

    assert "error" not in payload
    assert Path(payload["report_path"]) == (session_dir / "reports/design.md").resolve()
    assert (session_dir / "reports/design.md").exists()


def test_report_subagent_rejects_output_path_escape(tmp_path):
    session_dir = tmp_path / "session"
    session_dir.mkdir()
    escaped = tmp_path / "escaped.md"

    result = asyncio.run(report_subagent_mcp.handler({
        "session_dir": str(session_dir),
        "output_path": "../escaped.md",
    }))
    payload = json.loads(result["content"][0]["text"])

    assert "error" in payload
    assert not escaped.exists()


def test_report_subagent_rejects_symlink_escape(tmp_path):
    session_dir = tmp_path / "session"
    outside_dir = tmp_path / "outside"
    session_dir.mkdir()
    outside_dir.mkdir()
    (session_dir / "linked").symlink_to(outside_dir, target_is_directory=True)

    result = asyncio.run(report_subagent_mcp.handler({
        "session_dir": str(session_dir),
        "output_path": "linked/design.md",
    }))
    payload = json.loads(result["content"][0]["text"])

    assert "error" in payload
    assert not (outside_dir / "design.md").exists()


# ---------------------------------------------------------------------------
# Verification subagent
# ---------------------------------------------------------------------------


def test_verify_accept_for_clean_session(tmp_path):
    _write_metadata(tmp_path)
    _write_observation_log(tmp_path, _good_observation_log())
    (tmp_path / "qc_report.json").write_text(json.dumps(_good_qc_report()))
    (tmp_path / "trajectory.csv").write_text("round,score\n0,0.1\n1,1.31")
    # A clean session carries its designed sequence; without one the gate
    # now warns instead of accepting.
    (tmp_path / "final_sequences.fasta").write_text(">design_1\nACGT\n")

    result = _verify_design(tmp_path)
    assert result["verdict"] == "ACCEPT"
    assert not result["blocking_issues"]


def _all_failed_observation_log():
    """Issue #474: every call errored with CUDA OOM, reasoning still captured."""
    plan = [
        ("decima_filter_tasks", "LOW"),
        ("decima_optimize", "HIGH"),
        ("decima_optimize", "HIGH"),
        ("optimize_sequence", "HIGH"),
        ("compute_qc_score", "LOW"),
    ]
    return [
        {
            "step": step, "timestamp": f"2026-05-04T12:0{step}:00",
            "tool": tool, "args_summary": '{"target_celltype": "MHB"}',
            "result_summary": '{"error": "CUDA out of memory"}',
            "reasoning": "Optimizing MHB specificity with log_gap.",
            "risk_tier": tier, "success": False, "duration_s": 3.0,
            "artifacts": [],
        }
        for step, (tool, tier) in enumerate(plan, start=1)
    ]


def test_verify_rejects_session_where_every_tool_call_failed(tmp_path):
    """A run with five failed calls, a stale QC report and no FASTA is not ACCEPT."""
    _write_metadata(tmp_path)
    _write_observation_log(tmp_path, _all_failed_observation_log())
    # Stale QC report left by an earlier run; it still reads PASS.
    (tmp_path / "qc_report.json").write_text(json.dumps(_good_qc_report()))
    # Leftover trajectory from that earlier run. No FASTA was ever written.
    (tmp_path / "trajectory.csv").write_text("round,score\n0,0.1\n1,1.31")

    result = _verify_design(tmp_path)

    assert result["verdict"] != "ACCEPT"
    assert result["failed_tool_calls"] == 5
    assert any("failed" in b.lower() for b in result["blocking_issues"])
    assert any(
        c["name"] == "design_tool_succeeded" and not c["passed"]
        for c in result["checks"]
    )
    assert any(
        c["name"] == "sequence_artifact_present" and not c["passed"]
        for c in result["checks"]
    )


def test_verify_accepts_healthy_session_with_sequence(tmp_path):
    """Mirror of the failed-run test: a gate that rejects everything is not a gate."""
    _write_metadata(tmp_path)
    _write_observation_log(tmp_path, _good_observation_log())
    (tmp_path / "qc_report.json").write_text(json.dumps(_good_qc_report()))
    (tmp_path / "trajectory.csv").write_text("round,score\n0,0.1\n1,1.31")
    (tmp_path / "final_sequences.fasta").write_text(">design_1\nACGT\n")

    result = _verify_design(tmp_path)

    assert result["verdict"] == "ACCEPT"
    assert result["failed_tool_calls"] == 0
    assert not result["blocking_issues"]


def test_verify_major_revision_when_qc_failed(tmp_path):
    _write_metadata(tmp_path)
    _write_observation_log(tmp_path, _good_observation_log())
    failing_qc = _good_qc_report()
    failing_qc["overall_status"] = "FAIL"
    failing_qc["blocking_issues"] = ["off-target above target"]
    (tmp_path / "qc_report.json").write_text(json.dumps(failing_qc))

    result = _verify_design(tmp_path)
    assert result["verdict"] == "MAJOR_REVISION"
    assert any("FAIL" in b for b in result["blocking_issues"])


def test_verify_major_revision_when_high_risk_no_reasoning(tmp_path):
    _write_metadata(tmp_path)
    bad_obs = [
        {
            "step": 1, "timestamp": "x", "tool": "decima_optimize",
            "args_summary": "{}", "result_summary": "{}",
            "reasoning": "",  # empty!
            "risk_tier": "HIGH", "success": True, "duration_s": 100,
            "artifacts": [],
        },
    ]
    _write_observation_log(tmp_path, bad_obs)
    result = _verify_design(tmp_path)
    assert result["verdict"] == "MAJOR_REVISION"
    assert any("HIGH-risk" in b for b in result["blocking_issues"])


def test_verify_revise_when_no_qc(tmp_path):
    _write_metadata(tmp_path)
    _write_observation_log(tmp_path, _good_observation_log())
    # No qc_report.json
    result = _verify_design(tmp_path)
    assert result["verdict"] == "REVISE"


def test_verify_revise_for_no_observation_log(tmp_path):
    _write_metadata(tmp_path)
    # No observation log at all
    result = _verify_design(tmp_path)
    assert result["verdict"] == "MAJOR_REVISION"
    assert any("No observation log" in b for b in result["blocking_issues"])


def test_verification_subagent_writes_file(tmp_path):
    _write_metadata(tmp_path)
    _write_observation_log(tmp_path, _good_observation_log())
    (tmp_path / "qc_report.json").write_text(json.dumps(_good_qc_report()))

    args = {"session_dir": str(tmp_path)}
    result = asyncio.run(verification_subagent_mcp.handler(args))
    payload = json.loads(result["content"][0]["text"])
    assert payload["verdict"] in ("ACCEPT", "REVISE", "MAJOR_REVISION")
    assert (tmp_path / "verification_report.md").exists()
    md = (tmp_path / "verification_report.md").read_text()
    assert "Verdict" in md
    assert "Checks" in md


def test_verification_subagent_invalid_session_dir(tmp_path):
    args = {"session_dir": str(tmp_path / "does_not_exist")}
    result = asyncio.run(verification_subagent_mcp.handler(args))
    payload = json.loads(result["content"][0]["text"])
    assert "error" in payload


def test_verification_subagent_rejects_output_path_escape(tmp_path):
    session_dir = tmp_path / "session"
    session_dir.mkdir()
    escaped = tmp_path / "verification.md"

    result = asyncio.run(verification_subagent_mcp.handler({
        "session_dir": str(session_dir),
        "output_path": str(escaped),
    }))
    payload = json.loads(result["content"][0]["text"])

    assert "error" in payload
    assert not escaped.exists()


# ---------------------------------------------------------------------------
# Server factory
# ---------------------------------------------------------------------------


def test_create_synthesis_server_registers_tools():
    server = create_synthesis_server()
    # SDK MCP server config uses "instance" for the actual server object.
    assert "instance" in server


# ---------------------------------------------------------------------------
# record_step — PR #134 Option 1 (sub-agent reasoning capture)
# ---------------------------------------------------------------------------


def test_record_step_writes_jsonl_to_session_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTICCRE_SESSION_DIR", str(tmp_path))
    result = asyncio.run(record_step_mcp.handler({
        "role": "biologist",
        "reasoning": "Atlas search to confirm 16hpf MHB coverage",
        "intended_tool": "atlas_search",
        "intended_args_summary": "celltype=MHB tp=16hpf",
    }))
    payload = json.loads(result["content"][0]["text"])
    assert payload["status"] == "recorded"
    out = tmp_path / "biologist_reasoning.jsonl"
    assert out.exists()
    rec = json.loads(out.read_text().splitlines()[0])
    assert rec["role"] == "biologist"
    assert "Atlas search to confirm" in rec["reasoning"]
    assert rec["intended_tool"] == "atlas_search"


def test_record_step_separate_files_per_role(tmp_path, monkeypatch):
    """Two roles writing concurrently produce two distinct files."""
    monkeypatch.setenv("AGENTICCRE_SESSION_DIR", str(tmp_path))
    asyncio.run(record_step_mcp.handler({
        "role": "ai-ml-scientist",
        "reasoning": "Forward inference on all candidates",
        "intended_tool": "predict_activity",
    }))
    asyncio.run(record_step_mcp.handler({
        "role": "comp-biologist",
        "reasoning": "FIMO scan with HOCOMOCO v12 default",
        "intended_tool": "fimo_scan",
    }))
    assert (tmp_path / "ai-ml-scientist_reasoning.jsonl").exists()
    assert (tmp_path / "comp-biologist_reasoning.jsonl").exists()


def test_record_step_no_session_dir_does_not_raise(monkeypatch):
    """If AGENTICCRE_SESSION_DIR isn't set, the tool returns gracefully —
    we never want a missing env var to abort a sub-agent's call chain."""
    monkeypatch.delenv("AGENTICCRE_SESSION_DIR", raising=False)
    result = asyncio.run(record_step_mcp.handler({
        "role": "biologist",
        "reasoning": "fine even without env var",
        "intended_tool": "atlas_search",
    }))
    payload = json.loads(result["content"][0]["text"])
    assert payload["status"] == "recorded"
    assert payload["written_to"] is None


def test_record_step_rejects_path_traversal_role(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTICCRE_SESSION_DIR", str(tmp_path))
    escaped = tmp_path.parent / f"{tmp_path.name}_escaped_reasoning.jsonl"

    result = asyncio.run(record_step_mcp.handler({
        "role": f"../{tmp_path.name}_escaped",
        "reasoning": "must not leave the session directory",
        "intended_tool": "atlas_search",
    }))
    payload = json.loads(result["content"][0]["text"])

    assert payload["status"] == "error"
    assert not escaped.exists()


def test_synthesis_server_in_get_stdio_mcp_configs():
    from agenticcre.mcp.server_runner import get_stdio_mcp_configs
    cfg = get_stdio_mcp_configs()
    assert "synthesis" in cfg, "synthesis missing from stdio MCP configs"


def test_create_all_servers_includes_synthesis():
    from agenticcre.mcp import create_all_servers
    servers = create_all_servers()
    assert "synthesis" in servers
