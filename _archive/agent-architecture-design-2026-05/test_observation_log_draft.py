"""Tests for FileLoggingHooks.observation_log.jsonl."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from agenticcre.hooks import FileLoggingHooks


def _make_hooks(tmp_path: Path) -> FileLoggingHooks:
    hooks = FileLoggingHooks(log_dir=str(tmp_path), session_id="test1234")
    hooks.start_session("test1234", "Design a test enhancer", model="claude-sonnet-4-5")
    return hooks


def test_observation_log_written_on_success(tmp_path: Path) -> None:
    hooks = _make_hooks(tmp_path)

    async def run() -> None:
        await hooks.pre_tool_use(
            {"tool_name": "mcp__optimization__decima_optimize", "tool_input": {"target_celltype": "myotome"}},
            tool_use_id="t1",
            context=None,
        )
        await hooks.post_tool_use(
            {
                "tool_name": "mcp__optimization__decima_optimize",
                "tool_use_id": "t1",
                "tool_input": {"target_celltype": "myotome"},
                "tool_output": {"best_score": 0.15, "n_steps": 50},
            },
            tool_use_id="t1",
            context=None,
        )

    asyncio.run(run())

    log_path = hooks.observation_log_file
    assert log_path is not None and log_path.exists()
    rows = [json.loads(line) for line in log_path.read_text().splitlines() if line]
    assert len(rows) == 1
    row = rows[0]
    assert row["step"] == 1
    assert row["tool"] == "decima_optimize"  # mcp__ prefix stripped
    assert row["tool_full"] == "mcp__optimization__decima_optimize"
    assert row["success"] is True
    assert "best_score" in row["result_summary"]
    assert row["args"] == {"target_celltype": "myotome"}
    # Duration recorded (>= 0)
    assert row["duration_s"] is not None and row["duration_s"] >= 0


def test_observation_log_written_on_failure(tmp_path: Path) -> None:
    hooks = _make_hooks(tmp_path)

    async def run() -> None:
        await hooks.pre_tool_use(
            {"tool_name": "mcp__prediction__decima_predict", "tool_input": {"sequence": "ACGT"}},
            tool_use_id="t2",
            context=None,
        )
        await hooks.post_tool_use_failure(
            {
                "tool_name": "mcp__prediction__decima_predict",
                "tool_use_id": "t2",
                "tool_input": {"sequence": "ACGT"},
                "error": "Sequence too short",
            },
            tool_use_id="t2",
            context=None,
        )

    asyncio.run(run())

    rows = [
        json.loads(line)
        for line in hooks.observation_log_file.read_text().splitlines()
        if line
    ]
    assert len(rows) == 1
    assert rows[0]["success"] is False
    assert "Sequence too short" in rows[0].get("error", "")


def test_result_summary_truncates_long_outputs(tmp_path: Path) -> None:
    hooks = _make_hooks(tmp_path)
    big = "x" * 5000

    async def run() -> None:
        await hooks.pre_tool_use(
            {"tool_name": "mcp__analysis__jaspar_scan", "tool_input": {"sequence": "ACGT"}},
            tool_use_id="t3",
            context=None,
        )
        await hooks.post_tool_use(
            {
                "tool_name": "mcp__analysis__jaspar_scan",
                "tool_use_id": "t3",
                "tool_input": {"sequence": "ACGT"},
                "tool_output": big,
            },
            tool_use_id="t3",
            context=None,
        )

    asyncio.run(run())
    rows = [
        json.loads(line)
        for line in hooks.observation_log_file.read_text().splitlines()
        if line
    ]
    summary = rows[0]["result_summary"]
    # 2000 char cap + truncation marker
    assert len(summary) < 5000
    assert summary.endswith("...[truncated]")


def test_rebuild_from_tool_calls_backfills_log(tmp_path: Path) -> None:
    hooks = _make_hooks(tmp_path)
    # No tool calls yet → observation log file does not exist (was never written)
    assert hooks.observation_log_file is not None
    if hooks.observation_log_file.exists():
        hooks.observation_log_file.unlink()

    hooks.rebuild_from_tool_calls(
        [
            {
                "tool_name": "mcp__discovery__atlas_search",
                "tool_use_id": "x1",
                "tool_input": {"query": "myotome"},
                "tool_output": {"hits": 3},
            },
            {
                "tool_name": "mcp__optimization__decima_optimize",
                "tool_use_id": "x2",
                "tool_input": {"target_celltype": "myotome"},
                "tool_output": {"score": 0.2},
            },
        ]
    )
    assert hooks.observation_log_file.exists()
    rows = [
        json.loads(line)
        for line in hooks.observation_log_file.read_text().splitlines()
        if line
    ]
    assert len(rows) == 2
    assert rows[0]["tool"] == "atlas_search"
    assert rows[1]["tool"] == "decima_optimize"
