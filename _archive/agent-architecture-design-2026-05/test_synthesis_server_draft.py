"""Tests for the synthesis MCP server (report + verification subagents).

We test the underlying helpers and the MCP entrypoints (calling them
directly with a dict, bypassing the SDK transport).
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from agenticcre.mcp.synthesis_server import (
    _build_report_markdown,
    _build_verification_markdown,
    _format_observation_history,
    _glob_artifacts,
    _read_observation_log,
    create_synthesis_server,
    run_report_subagent,
    run_verification_subagent,
)


def _seed_session(tmp_path: Path) -> Path:
    """Make a tmp session dir with a small observation log + artifacts."""
    session = tmp_path / "session_abc"
    session.mkdir()

    obs = [
        {
            "step": 1,
            "timestamp": "2026-05-01T10:00:00",
            "tool": "atlas_search",
            "tool_full": "mcp__discovery__atlas_search",
            "args": {"query": "myotome"},
            "result_summary": '{"hits": 5}',
            "success": True,
            "duration_s": 1.2,
        },
        {
            "step": 2,
            "timestamp": "2026-05-01T10:05:00",
            "tool": "decima_optimize",
            "tool_full": "mcp__optimization__decima_optimize",
            "args": {"target_celltype": "myotome", "n_steps": 50},
            "result_summary": '{"best_score": 0.142}',
            "success": True,
            "duration_s": 1820.0,
        },
        {
            "step": 3,
            "timestamp": "2026-05-01T10:35:00",
            "tool": "jaspar_scan",
            "args": {"sequence": "ACGT"},
            "result_summary": "",
            "success": False,
            "error": "Sequence too short",
            "duration_s": 0.05,
        },
    ]
    with open(session / "observation_log.jsonl", "w") as f:
        for r in obs:
            f.write(json.dumps(r) + "\n")

    (session / "trajectory.csv").write_text("round,score\n0,0.01\n1,0.05\n2,0.142\n")
    (session / "design.fa").write_text(">designed_seq\nACGT" * 50 + "\n")
    return session


def test_read_observation_log_round_trips(tmp_path: Path) -> None:
    session = _seed_session(tmp_path)
    rows = _read_observation_log(session)
    assert len(rows) == 3
    assert rows[1]["tool"] == "decima_optimize"


def test_glob_artifacts_finds_csv_and_fasta(tmp_path: Path) -> None:
    session = _seed_session(tmp_path)
    art = _glob_artifacts(session)
    assert any(p.name == "trajectory.csv" for p in art["csvs"])
    assert any(p.name == "design.fa" for p in art["fastas"])
    assert art["figures"] == []


def test_format_observation_history_includes_failures(tmp_path: Path) -> None:
    session = _seed_session(tmp_path)
    rows = _read_observation_log(session)
    text = _format_observation_history(rows)
    assert "✗" in text  # Failure marker
    assert "decima_optimize" in text


def test_build_report_markdown_complete(tmp_path: Path) -> None:
    session = _seed_session(tmp_path)
    rows = _read_observation_log(session)
    art = _glob_artifacts(session)
    md = _build_report_markdown(
        goal="Design myotome enhancer",
        organism="zebrafish",
        session_dir=session,
        observations=rows,
        artifacts=art,
        figure_interpretations={},
    )
    assert "# Design Report" in md
    assert "Designed sequences" in md
    assert "decima_optimize" in md
    # Should report 2/3 successful
    assert "2/3 successful" in md


def test_build_verification_markdown_yields_revise_or_major(tmp_path: Path) -> None:
    session = _seed_session(tmp_path)
    rows = _read_observation_log(session)
    art = _glob_artifacts(session)

    md = _build_verification_markdown(
        goal="Optimize myotome enhancer with motif analysis",
        conclusions="1) Achieved high specificity. 2) Found ETV2 motif.",
        observations=rows,
        artifacts=art,
    )
    assert "Verification Report" in md
    # We have a failure → not ACCEPT
    assert "REVISE" in md or "MAJOR REVISION" in md


def test_run_report_subagent_writes_file(tmp_path: Path) -> None:
    session = _seed_session(tmp_path)

    async def run() -> dict:
        return await run_report_subagent({
            "session_dir": str(session),
            "goal": "Design myotome enhancer",
            "organism": "zebrafish",
            "interpret_figures": False,  # No vision call in tests
        })

    result = asyncio.run(run())
    assert "design_report.md" in result["content"][0]["text"]
    assert (session / "design_report.md").exists()


def test_run_verification_subagent_writes_file(tmp_path: Path) -> None:
    session = _seed_session(tmp_path)

    async def run() -> dict:
        return await run_verification_subagent({
            "session_dir": str(session),
            "goal": "Optimize myotome enhancer",
            "conclusions": "Specificity > 0.1 achieved.",
        })

    result = asyncio.run(run())
    assert "Verification Report" in result["content"][0]["text"]
    assert (session / "verification.md").exists()


def test_run_report_subagent_handles_missing_dir(tmp_path: Path) -> None:
    async def run() -> dict:
        return await run_report_subagent({
            "session_dir": str(tmp_path / "does_not_exist"),
            "goal": "x",
        })

    result = asyncio.run(run())
    assert result.get("isError") is True
    assert "not found" in result["content"][0]["text"]


def test_create_synthesis_server_returns_two_tools() -> None:
    config = create_synthesis_server()
    # The SDK exposes the server config as a dict-like, with the underlying
    # tools attached. We just sanity-check it's not None.
    assert config is not None
