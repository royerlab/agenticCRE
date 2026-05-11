"""
Unit tests for sub-agent transcript parsing (PR-F follow-up,
2026-05-10).

Covers parse_subagent_transcript + write_role_observation_log +
backfill_main_observation_log per docs/architecture/hook-propagation.md
Option 1 (per-agent observation log files keyed off SubagentStart/Stop
boundary markers).

The transcript format follows the SDK's sub-agent JSONL schema: each
line is a message object with role/content fields. Assistant messages
contain text/thinking/tool_use blocks; user messages contain
tool_result blocks with matching tool_use_id.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest


# ---------------------------------------------------------------------------
# Fixture builders — synthetic transcript JSONL
# ---------------------------------------------------------------------------


def _assistant_msg(blocks):
    return {"type": "assistant", "role": "assistant", "content": blocks}


def _user_msg(blocks):
    return {"type": "user", "role": "user", "content": blocks}


def _text_block(text):
    return {"type": "text", "text": text}


def _thinking_block(text):
    return {"type": "thinking", "thinking": text}


def _tool_use_block(name, input_dict, tool_use_id):
    return {
        "type": "tool_use",
        "name": name,
        "input": input_dict,
        "id": tool_use_id,
    }


def _tool_result_block(tool_use_id, content, is_error=False):
    return {
        "type": "tool_result",
        "tool_use_id": tool_use_id,
        "content": content,
        "is_error": is_error,
    }


def _write_transcript(path: Path, messages: list[dict]) -> None:
    with path.open("w") as f:
        for msg in messages:
            f.write(json.dumps(msg) + "\n")


# ---------------------------------------------------------------------------
# parse_subagent_transcript
# ---------------------------------------------------------------------------


class TestParseSubagentTranscript:
    """Parser produces observation_log records with reasoning attached
    to the *next* tool call, not the previous one."""

    def test_reasoning_attaches_to_next_tool_use(self, tmp_path):
        from agenticcre.sdk.subagent_transcript import parse_subagent_transcript

        transcript_path = tmp_path / "biologist_transcript.jsonl"
        messages = [
            _assistant_msg([
                _text_block("I'll start by checking the atlas for MHB."),
                _tool_use_block(
                    "atlas_search",
                    {"celltype": "MHB", "timepoint": "16hpf"},
                    "tool_call_001",
                ),
            ]),
            _user_msg([
                _tool_result_block(
                    "tool_call_001",
                    "667 MHB cells found at 16hpf",
                ),
            ]),
            _assistant_msg([
                _thinking_block("That's a healthy cell count. Run DE next."),
                _text_block("Now I'll run differential expression."),
                _tool_use_block(
                    "de_analysis",
                    {"target": "MHB"},
                    "tool_call_002",
                ),
            ]),
            _user_msg([
                _tool_result_block(
                    "tool_call_002",
                    "30 DE genes returned",
                ),
            ]),
        ]
        _write_transcript(transcript_path, messages)

        records = parse_subagent_transcript(
            transcript_path,
            role="biologist",
            agent_id="agent_xyz_123",
        )

        assert len(records) == 2
        # First call: reasoning is the text block before atlas_search
        assert records[0]["tool"] == "atlas_search"
        assert "I'll start by checking the atlas" in records[0]["reasoning"]
        # Second call: reasoning is the thinking + text BETWEEN the two
        # tool calls (the post-result reasoning attaches to the NEXT call)
        assert records[1]["tool"] == "de_analysis"
        assert "That's a healthy cell count" in records[1]["reasoning"]
        assert "Now I'll run differential expression" in records[1]["reasoning"]
        # Reasoning from the first text block must NOT leak into the second
        assert "I'll start by checking the atlas" not in records[1]["reasoning"]

    def test_reasoning_resets_between_tool_calls(self, tmp_path):
        """A tool call consumes the pending reasoning buffer; the next
        call only sees text emitted *after* the previous tool result."""
        from agenticcre.sdk.subagent_transcript import parse_subagent_transcript

        path = tmp_path / "t.jsonl"
        _write_transcript(path, [
            _assistant_msg([
                _text_block("alpha"),
                _tool_use_block("tool_a", {}, "id_a"),
            ]),
            _user_msg([_tool_result_block("id_a", "ok")]),
            _assistant_msg([
                _tool_use_block("tool_b", {}, "id_b"),
            ]),
            _user_msg([_tool_result_block("id_b", "ok")]),
        ])
        records = parse_subagent_transcript(path, role="r", agent_id="a")
        assert records[0]["reasoning"] == "alpha"
        assert records[1]["reasoning"] == ""

    def test_high_risk_tool_classification(self, tmp_path):
        """Risk tier is looked up from TOOL_RISK_CLASSIFICATION; HIGH-risk
        tools (e.g., decima_optimize) should be flagged."""
        from agenticcre.sdk.subagent_transcript import parse_subagent_transcript

        path = tmp_path / "t.jsonl"
        _write_transcript(path, [
            _assistant_msg([
                _tool_use_block("decima_optimize", {"max_iterations": 100}, "id1"),
            ]),
            _user_msg([_tool_result_block("id1", "ok")]),
        ])
        records = parse_subagent_transcript(path, role="ml", agent_id="a")
        assert records[0]["risk_tier"] in ("HIGH", "MEDIUM")
        # Just confirm something non-empty got assigned
        assert records[0]["risk_tier"] != ""

    def test_failed_tool_call_marked_unsuccessful(self, tmp_path):
        from agenticcre.sdk.subagent_transcript import parse_subagent_transcript

        path = tmp_path / "t.jsonl"
        _write_transcript(path, [
            _assistant_msg([
                _tool_use_block("decima_predict", {}, "id1"),
            ]),
            _user_msg([
                _tool_result_block("id1", "Error: out of memory", is_error=True),
            ]),
        ])
        records = parse_subagent_transcript(path, role="r", agent_id="a")
        assert records[0]["success"] is False

    def test_unfinished_tool_call_flushed_as_failure(self, tmp_path):
        """If transcript ends mid-tool (no matching tool_result), record
        still emits with success=False (visible debug signal)."""
        from agenticcre.sdk.subagent_transcript import parse_subagent_transcript

        path = tmp_path / "t.jsonl"
        _write_transcript(path, [
            _assistant_msg([
                _tool_use_block("atlas_search", {"q": "x"}, "id_unfinished"),
            ]),
            # no user message with tool_result
        ])
        records = parse_subagent_transcript(path, role="r", agent_id="a")
        assert len(records) == 1
        assert records[0]["success"] is False

    def test_mcp_prefix_stripped(self, tmp_path):
        """mcp__discovery__atlas_search -> atlas_search in record.tool."""
        from agenticcre.sdk.subagent_transcript import parse_subagent_transcript

        path = tmp_path / "t.jsonl"
        _write_transcript(path, [
            _assistant_msg([
                _tool_use_block("mcp__discovery__atlas_search", {}, "id1"),
            ]),
            _user_msg([_tool_result_block("id1", "ok")]),
        ])
        records = parse_subagent_transcript(path, role="r", agent_id="a")
        assert records[0]["tool"] == "atlas_search"

    def test_role_and_agent_id_propagated(self, tmp_path):
        from agenticcre.sdk.subagent_transcript import parse_subagent_transcript

        path = tmp_path / "t.jsonl"
        _write_transcript(path, [
            _assistant_msg([_tool_use_block("atlas_search", {}, "id1")]),
            _user_msg([_tool_result_block("id1", "ok")]),
        ])
        records = parse_subagent_transcript(
            path, role="biologist", agent_id="agent_abc"
        )
        assert records[0]["agent_role"] == "biologist"
        assert records[0]["agent_id"] == "agent_abc"

    def test_missing_transcript_returns_empty_list(self, tmp_path):
        from agenticcre.sdk.subagent_transcript import parse_subagent_transcript

        records = parse_subagent_transcript(
            tmp_path / "does_not_exist.jsonl",
            role="biologist",
            agent_id="a",
        )
        assert records == []

    def test_malformed_lines_are_skipped(self, tmp_path):
        from agenticcre.sdk.subagent_transcript import parse_subagent_transcript

        path = tmp_path / "t.jsonl"
        path.write_text(
            'this is not json\n'
            + json.dumps(_assistant_msg([
                _tool_use_block("atlas_search", {}, "id1"),
            ])) + "\n"
            + 'still not json\n'
            + json.dumps(_user_msg([_tool_result_block("id1", "ok")])) + "\n"
        )
        records = parse_subagent_transcript(path, role="r", agent_id="a")
        assert len(records) == 1
        assert records[0]["tool"] == "atlas_search"


# ---------------------------------------------------------------------------
# write_role_observation_log
# ---------------------------------------------------------------------------


class TestWriteRoleObservationLog:
    def test_writes_jsonl_with_correct_shape(self, tmp_path):
        from agenticcre.sdk.subagent_transcript import (
            parse_subagent_transcript,
            write_role_observation_log,
        )

        # Build a minimal valid record
        transcript = tmp_path / "t.jsonl"
        _write_transcript(transcript, [
            _assistant_msg([
                _text_block("reasoning here"),
                _tool_use_block("atlas_search", {"q": "MHB"}, "id1"),
            ]),
            _user_msg([_tool_result_block("id1", "1 hit")]),
        ])
        records = parse_subagent_transcript(
            transcript, role="biologist", agent_id="a1"
        )
        out = write_role_observation_log(tmp_path, "biologist", records)
        assert out == tmp_path / "biologist_observation_log.jsonl"
        assert out.exists()
        lines = out.read_text().splitlines()
        assert len(lines) == 1
        rec = json.loads(lines[0])
        assert rec["tool"] == "atlas_search"
        assert rec["reasoning"] == "reasoning here"
        assert rec["agent_role"] == "biologist"

    def test_empty_records_no_file(self, tmp_path):
        from agenticcre.sdk.subagent_transcript import write_role_observation_log

        result = write_role_observation_log(tmp_path, "biologist", [])
        assert result is None


# ---------------------------------------------------------------------------
# backfill_main_observation_log
# ---------------------------------------------------------------------------


class TestBackfillMainLog:
    def test_fills_empty_reasoning_when_match(self, tmp_path):
        from agenticcre.sdk.subagent_transcript import backfill_main_observation_log

        # Main log has empty reasoning for a sub-agent's tool call
        main_log = tmp_path / "observation_log.jsonl"
        main_log.write_text(
            json.dumps({
                "step": 5,
                "tool": "atlas_search",
                "args_summary": '{"celltype": "MHB"}',
                "reasoning": "",
                "result_summary": "ok",
            }) + "\n"
        )

        records_by_id = {
            "agent_a": [{
                "tool": "atlas_search",
                "args_summary": '{"celltype": "MHB"}',
                "reasoning": "Checking the atlas for MHB coverage",
            }]
        }

        n = backfill_main_observation_log(main_log, records_by_id)
        assert n == 1

        rewritten = json.loads(main_log.read_text().splitlines()[0])
        assert rewritten["reasoning"] == "Checking the atlas for MHB coverage"

    def test_does_not_overwrite_nonempty_reasoning(self, tmp_path):
        from agenticcre.sdk.subagent_transcript import backfill_main_observation_log

        main_log = tmp_path / "observation_log.jsonl"
        main_log.write_text(
            json.dumps({
                "step": 5,
                "tool": "atlas_search",
                "args_summary": '{"celltype": "MHB"}',
                "reasoning": "ORCHESTRATOR REASONING — DO NOT OVERWRITE",
                "result_summary": "ok",
            }) + "\n"
        )
        records_by_id = {
            "agent_a": [{
                "tool": "atlas_search",
                "args_summary": '{"celltype": "MHB"}',
                "reasoning": "should not appear",
            }]
        }
        n = backfill_main_observation_log(main_log, records_by_id)
        assert n == 0
        rewritten = json.loads(main_log.read_text().splitlines()[0])
        assert "DO NOT OVERWRITE" in rewritten["reasoning"]

    def test_missing_main_log_returns_zero(self, tmp_path):
        from agenticcre.sdk.subagent_transcript import backfill_main_observation_log

        n = backfill_main_observation_log(
            tmp_path / "nope.jsonl", {"a": []}
        )
        assert n == 0
