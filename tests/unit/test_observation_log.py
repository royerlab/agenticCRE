"""Tests for M2: observation_log.jsonl + reasoning capture.

The observation log is the substrate for biologist evaluation of the
agent's reasoning. Each tool call must produce one JSONL record with:

    {step, timestamp, tool, args_summary, result_summary,
     reasoning, risk_tier, success, duration_s, artifacts}

HIGH-risk tool calls must have non-empty reasoning. LOW-risk lookups
may have empty reasoning.
"""
import json
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any, List

import pytest

from agenticcre.agent import AgenticCREAgent, _summarize_args, _summarize_result
from agenticcre.hooks import FileLoggingHooks


# ---------------------------------------------------------------------------
# Mock SDK message blocks
# ---------------------------------------------------------------------------


class _TextBlock:
    """Mimics claude_agent_sdk.TextBlock."""
    def __init__(self, text: str):
        self.text = text


class _ThinkingBlock:
    """Mimics claude_agent_sdk.ThinkingBlock."""
    def __init__(self, thinking: str):
        self.thinking = thinking


class _ToolUseBlock:
    """Mimics claude_agent_sdk.ToolUseBlock."""
    def __init__(self, id: str, name: str, input_: dict):
        self.id = id
        self.name = name
        self.input = input_


class _ToolResultBlock:
    """Mimics claude_agent_sdk.ToolResultBlock."""
    def __init__(self, tool_use_id: str, content: Any, is_error: bool = False):
        self.tool_use_id = tool_use_id
        self.content = content
        self.is_error = is_error


# Make isinstance() work against the agent's imported SDK types.
# We patch the agent module's symbols so _process_message branches fire.
@pytest.fixture
def patched_sdk_types(monkeypatch):
    import agenticcre.agent as agent_mod
    monkeypatch.setattr(agent_mod, "TextBlock", _TextBlock)
    monkeypatch.setattr(agent_mod, "ThinkingBlock", _ThinkingBlock)
    monkeypatch.setattr(agent_mod, "ToolUseBlock", _ToolUseBlock)
    monkeypatch.setattr(agent_mod, "ToolResultBlock", _ToolResultBlock)
    yield


class _AssistantMessage:
    """Mimics claude_agent_sdk.AssistantMessage."""
    def __init__(self, content: List[Any]):
        self.content = content


class _UserMessage:
    """Mimics claude_agent_sdk.UserMessage."""
    def __init__(self, content: List[Any]):
        self.content = content


@pytest.fixture
def patched_message_types(monkeypatch, patched_sdk_types):
    import agenticcre.agent as agent_mod
    monkeypatch.setattr(agent_mod, "AssistantMessage", _AssistantMessage)
    monkeypatch.setattr(agent_mod, "UserMessage", _UserMessage)
    yield


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_agent(tmp_path: Path) -> AgenticCREAgent:
    agent = AgenticCREAgent(
        organism="zebrafish",
        verbose=False,
        log_dir=str(tmp_path),
        cli_path="/bin/true",  # don't try to actually launch CLI
    )
    # Manually start a session so log files are created.
    agent._hooks.start_session(agent._session_id, "test goal", "claude-test")
    return agent


def _read_observations(tmp_path: Path) -> List[dict]:
    # find the session_*/observation_log.jsonl
    sessions = list(tmp_path.glob("session_*/observation_log.jsonl"))
    if not sessions:
        return []
    return [json.loads(line) for line in sessions[0].read_text().splitlines() if line.strip()]


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_summarize_args_truncates():
    s = _summarize_args({"x": "a" * 1000})
    assert len(s) <= 500
    assert s.endswith("...")


def test_summarize_args_empty():
    assert _summarize_args({}) == ""
    assert _summarize_args(None) == ""


def test_summarize_result_handles_dict_list_string_none():
    assert _summarize_result(None) == ""
    assert _summarize_result("hello") == "hello"
    assert "k" in _summarize_result({"k": "v"})
    out = _summarize_result([{"type": "text", "text": "ok"}])
    assert "ok" in out


def test_observation_log_writes_one_record_per_tool_call(tmp_path, patched_message_types):
    agent = _make_agent(tmp_path)

    # Simulate: assistant emits text reasoning + tool call
    msg1 = _AssistantMessage([
        _TextBlock("I need to verify MHB exists in Decima before optimizing."),
        _ToolUseBlock(
            id="tool_1",
            name="mcp__prediction__decima_filter_tasks",
            input_={"celltype": "midbrain_hindbrain_boundary", "timepoint": "16hpf"},
        ),
    ])
    agent._process_message(msg1)

    # Result comes back via UserMessage
    msg2 = _UserMessage([
        _ToolResultBlock(
            tool_use_id="tool_1",
            content={"target_count": 3, "target_tasks": [12, 45, 78]},
            is_error=False,
        ),
    ])
    agent._process_message(msg2)

    obs = _read_observations(tmp_path)
    assert len(obs) == 1
    rec = obs[0]
    for k in ("step", "timestamp", "tool", "args_summary", "result_summary",
              "reasoning", "risk_tier", "success", "duration_s", "artifacts"):
        assert k in rec, f"missing field {k}"
    assert rec["tool"] == "decima_filter_tasks"
    assert rec["risk_tier"] == "LOW"
    assert rec["success"] is True
    assert rec["reasoning"].startswith("I need to verify MHB")
    assert "midbrain_hindbrain_boundary" in rec["args_summary"]
    assert "target_count" in rec["result_summary"]
    assert isinstance(rec["duration_s"], float)


def test_high_risk_tool_call_captures_non_empty_reasoning(tmp_path, patched_message_types):
    agent = _make_agent(tmp_path)

    # decima_optimize is HIGH-risk; reasoning must be non-empty
    reasoning_text = (
        "I'll run ISM with log_gap because per the MHB benchmark "
        "log_gap gives the cleanest specificity profile for lightsheet imaging."
    )
    msg1 = _AssistantMessage([
        _TextBlock(reasoning_text),
        _ToolUseBlock(
            id="tool_1",
            name="mcp__optimization__decima_optimize",
            input_={"target_celltype": "midbrain_hindbrain_boundary",
                    "objective_mode": "log_gap", "n_steps": 100},
        ),
    ])
    agent._process_message(msg1)
    agent._process_message(_UserMessage([
        _ToolResultBlock("tool_1", {"best_score": 1.31}, is_error=False),
    ]))

    obs = _read_observations(tmp_path)
    assert len(obs) == 1
    rec = obs[0]
    assert rec["risk_tier"] == "HIGH"
    assert rec["reasoning"], "HIGH-risk tool call must have non-empty reasoning"
    assert "log_gap" in rec["reasoning"]


def test_thinking_block_contributes_to_reasoning(tmp_path, patched_message_types):
    agent = _make_agent(tmp_path)

    msg = _AssistantMessage([
        _ThinkingBlock("Considering options... log_gap is best per the MHB benchmark."),
        _TextBlock("Picking log_gap."),
        _ToolUseBlock(
            id="tool_1",
            name="mcp__optimization__decima_optimize",
            input_={"target_celltype": "MHB"},
        ),
    ])
    agent._process_message(msg)
    agent._process_message(_UserMessage([
        _ToolResultBlock("tool_1", {"ok": True}),
    ]))

    obs = _read_observations(tmp_path)
    assert len(obs) == 1
    reasoning = obs[0]["reasoning"]
    assert "Considering options" in reasoning
    assert "log_gap" in reasoning


def test_reasoning_resets_between_tool_calls(tmp_path, patched_message_types):
    agent = _make_agent(tmp_path)

    # First tool call with reasoning A
    agent._process_message(_AssistantMessage([
        _TextBlock("Reasoning A"),
        _ToolUseBlock("t1", "mcp__prediction__decima_filter_tasks", {"x": 1}),
    ]))
    agent._process_message(_UserMessage([
        _ToolResultBlock("t1", {"ok": True}),
    ]))

    # Second tool call with different reasoning B
    agent._process_message(_AssistantMessage([
        _TextBlock("Reasoning B"),
        _ToolUseBlock("t2", "mcp__prediction__decima_predict", {"y": 2}),
    ]))
    agent._process_message(_UserMessage([
        _ToolResultBlock("t2", {"ok": True}),
    ]))

    obs = _read_observations(tmp_path)
    assert len(obs) == 2
    assert obs[0]["reasoning"] == "Reasoning A"
    assert obs[1]["reasoning"] == "Reasoning B"
    assert "Reasoning A" not in obs[1]["reasoning"]


def test_steps_are_monotonic_and_start_at_one(tmp_path, patched_message_types):
    agent = _make_agent(tmp_path)
    for i, name in enumerate([
        "mcp__prediction__decima_filter_tasks",
        "mcp__optimization__decima_optimize",
        "mcp__analysis__jaspar_scan",
    ], start=1):
        agent._process_message(_AssistantMessage([
            _TextBlock(f"step {i}"),
            _ToolUseBlock(f"t{i}", name, {}),
        ]))
        agent._process_message(_UserMessage([
            _ToolResultBlock(f"t{i}", {"ok": True}),
        ]))

    obs = _read_observations(tmp_path)
    assert [r["step"] for r in obs] == [1, 2, 3]


def test_failed_tool_reports_success_false(tmp_path, patched_message_types):
    agent = _make_agent(tmp_path)
    agent._process_message(_AssistantMessage([
        _TextBlock("trying anyway"),
        _ToolUseBlock("t1", "mcp__optimization__decima_optimize", {}),
    ]))
    agent._process_message(_UserMessage([
        _ToolResultBlock("t1", "Error: GPU OOM", is_error=True),
    ]))

    obs = _read_observations(tmp_path)
    assert len(obs) == 1
    assert obs[0]["success"] is False
    assert "GPU OOM" in obs[0]["result_summary"]


def test_rebuild_observation_log_from_tool_calls(tmp_path):
    """IPC-free fallback: write observation_log.jsonl post-hoc."""
    hooks = FileLoggingHooks(log_dir=str(tmp_path), session_id="test")
    hooks.start_session("test", "rebuild test", "claude-test")

    tool_calls = [
        {
            "tool_name": "mcp__prediction__decima_filter_tasks",
            "tool_input": {"celltype": "MHB"},
            "tool_use_id": "id1",
            "tool_output": {"target_count": 3},
            "reasoning": "verify celltype",
        },
        {
            "tool_name": "mcp__optimization__decima_optimize",
            "tool_input": {"target": "MHB"},
            "tool_use_id": "id2",
            "tool_output": {"best_score": 1.2},
            "reasoning": "now optimize using log_gap",
        },
    ]
    hooks.rebuild_observation_log_from_tool_calls(tool_calls)

    obs_path = hooks.observation_log_file
    records = [json.loads(l) for l in obs_path.read_text().splitlines() if l.strip()]
    assert len(records) == 2
    assert records[0]["tool"] == "decima_filter_tasks"
    assert records[0]["risk_tier"] == "LOW"
    assert records[1]["tool"] == "decima_optimize"
    assert records[1]["risk_tier"] == "HIGH"
    assert records[1]["reasoning"] == "now optimize using log_gap"
    assert records[0]["success"] is True
    assert records[1]["success"] is True


def test_observation_log_record_fields_are_jsonl_safe(tmp_path, patched_message_types):
    """Every record on disk must be parseable as JSON."""
    agent = _make_agent(tmp_path)
    agent._process_message(_AssistantMessage([
        _TextBlock("reasoning with \"quotes\" and {braces} and \\backslash"),
        _ToolUseBlock("t1", "mcp__prediction__decima_filter_tasks", {"k": "v"}),
    ]))
    agent._process_message(_UserMessage([
        _ToolResultBlock("t1", {"ok": True, "nested": {"a": [1, 2, 3]}}),
    ]))

    obs_path = next(tmp_path.glob("session_*/observation_log.jsonl"))
    for line in obs_path.read_text().splitlines():
        if line.strip():
            json.loads(line)  # must not raise
