"""DEFECT-1 regression tests — faithful reasoning capture in query() mode.

run() uses query(); the SDK IPC hooks fire "Stream closed" so the
in-memory ReasoningTrace was empty and ``reasoning_trace.json`` was
written as POST-HOC boilerplate via ``rebuild_from_tool_calls`` (every
``tool_rationale`` reading "Reconstructed from message stream (IPC hooks
inactive ...)"). Meanwhile the GENUINE per-call reasoning IS captured
live by ``AgenticCREAgent._process_message`` (the ``_pending_reasoning_blocks``
buffer attached to tool calls, surfaced in ``observation_log.jsonl``).

This module pins three fixes:

1. **Parallel-batch follower reasoning** — when one AssistantMessage
   carries preceding thinking/text + MULTIPLE ToolUseBlocks (a parallel
   batch), the captured reasoning must attach to ALL of them, not just
   the batch lead. Chosen semantics: *carry* — the reasoning that
   precedes the first tool call in a message is the reasoning for every
   tool call in that same message (it is the single block of thinking
   the model emitted before deciding to fire the batch). It is NOT
   re-emitted into the next message's buffer.

2. **Faithful reasoning_trace** — ``design_result.reasoning`` /
   ``reasoning_trace.json`` / ``reasoning_trace.md`` must be sourced from
   the LIVE captured per-call reasoning whenever live capture exists,
   NOT the ``rebuild_from_tool_calls`` boilerplate. Boilerplate stays
   only as the fallback when no live reasoning was captured at all.

3. **Persist SDK final text** — ``end_session`` writes
   ``<session_dir>/final_text.md`` so the orchestrator's final answer
   survives even without the matrix runner.

The synthetic message stream uses the REAL claude_agent_sdk message
classes (TextBlock / ThinkingBlock / ToolUseBlock / ToolResultBlock /
AssistantMessage / UserMessage) fed straight into a real
``AgenticCREAgent`` instance via ``_process_message`` — the same entry
point ``run_once`` drives.
"""

import json
from pathlib import Path
from typing import List

import pytest

from claude_agent_sdk import (
    AssistantMessage,
    TextBlock,
    ThinkingBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)

from agenticcre.agent import AgenticCREAgent


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_agent(tmp_path: Path) -> AgenticCREAgent:
    agent = AgenticCREAgent(
        organism="zebrafish",
        verbose=False,
        log_dir=str(tmp_path),
        cli_path="/bin/true",
        enable_sdk_hooks=False,  # mirror run() / query() one-shot mode
    )
    agent._hooks.start_session(agent._session_id, "design MHB enhancer", "claude-test")
    return agent


def _assistant(content: List[object]) -> AssistantMessage:
    # model is a required field on the real SDK dataclass.
    return AssistantMessage(content=content, model="claude-test")


def _read_observations(tmp_path: Path) -> List[dict]:
    sessions = list(tmp_path.glob("session_*/observation_log.jsonl"))
    if not sessions:
        return []
    return [
        json.loads(line)
        for line in sessions[0].read_text().splitlines()
        if line.strip()
    ]


# ---------------------------------------------------------------------------
# Fix 1: parallel-batch follower reasoning
# ---------------------------------------------------------------------------


def test_parallel_batch_followers_inherit_reasoning(tmp_path):
    """A single AssistantMessage with thinking + text then TWO ToolUseBlocks
    (a parallel batch) must produce TWO observation records, BOTH carrying
    the same non-empty reasoning — not reason_len=0 for the follower."""
    agent = _make_agent(tmp_path)

    reasoning_text = (
        "I'll fan out two forward passes in parallel — one on the pax2a "
        "candidate and one on the wnt1 candidate — to compare predicted "
        "MHB specificity before committing to ISM."
    )
    batch_msg = _assistant([
        ThinkingBlock(thinking="Two endogenous candidates are worth comparing.", signature="sig"),
        TextBlock(reasoning_text),
        ToolUseBlock(id="lead_1", name="mcp__prediction__decima_predict", input={"gene": "pax2a"}),
        ToolUseBlock(id="follower_1", name="mcp__prediction__decima_predict", input={"gene": "wnt1"}),
    ])
    agent._process_message(batch_msg)

    # Tool results for both arrive (order independent).
    agent._process_message(UserMessage(content=[
        ToolResultBlock(tool_use_id="lead_1", content={"mean": 0.21}, is_error=False),
        ToolResultBlock(tool_use_id="follower_1", content={"mean": 0.18}, is_error=False),
    ]))

    # Both tool_calls carry the reasoning.
    calls = {c["tool_use_id"]: c for c in agent._result.tool_calls}
    assert set(calls) == {"lead_1", "follower_1"}
    assert reasoning_text[:30] in calls["lead_1"]["reasoning"]
    assert reasoning_text[:30] in calls["follower_1"]["reasoning"], (
        "parallel-batch follower must inherit the lead's reasoning, "
        "not reason_len=0"
    )

    # Both observation records carry non-empty reasoning.
    obs = _read_observations(tmp_path)
    assert len(obs) == 2
    for rec in obs:
        assert rec["reasoning"].strip(), (
            f"observation row for {rec['tool']} has empty reasoning"
        )
        assert "fan out two forward passes" in rec["reasoning"]


def test_reasoning_does_not_leak_into_next_message(tmp_path):
    """Carry semantics must NOT re-emit batch reasoning into the next
    message's buffer — a subsequent message with its own reasoning gets
    only its own reasoning."""
    agent = _make_agent(tmp_path)

    agent._process_message(_assistant([
        TextBlock("Reasoning for the parallel batch."),
        ToolUseBlock(id="a1", name="mcp__prediction__decima_predict", input={}),
        ToolUseBlock(id="a2", name="mcp__prediction__decima_predict", input={}),
    ]))
    agent._process_message(UserMessage(content=[
        ToolResultBlock(tool_use_id="a1", content={"ok": True}),
        ToolResultBlock(tool_use_id="a2", content={"ok": True}),
    ]))

    agent._process_message(_assistant([
        TextBlock("Fresh reasoning for the next call."),
        ToolUseBlock(id="b1", name="mcp__optimization__decima_optimize", input={}),
    ]))
    agent._process_message(UserMessage(content=[
        ToolResultBlock(tool_use_id="b1", content={"best_score": 1.0}),
    ]))

    calls = {c["tool_use_id"]: c["reasoning"] for c in agent._result.tool_calls}
    assert "parallel batch" in calls["a1"]
    assert "parallel batch" in calls["a2"]
    assert calls["b1"] == "Fresh reasoning for the next call."
    assert "parallel batch" not in calls["b1"]


# ---------------------------------------------------------------------------
# Fix 2: faithful reasoning_trace (not the rebuild boilerplate)
# ---------------------------------------------------------------------------


_BOILERPLATE = "Reconstructed from message stream"


def test_reasoning_trace_uses_live_reasoning_not_boilerplate(tmp_path):
    agent = _make_agent(tmp_path)

    real_reasoning = (
        "Running log_gap ISM because the MHB benchmark shows log_gap gives "
        "the cleanest lightsheet-imaging specificity profile."
    )
    agent._process_message(_assistant([
        TextBlock(real_reasoning),
        ToolUseBlock(id="opt_1", name="mcp__optimization__decima_optimize",
                     input={"objective_mode": "log_gap"}),
    ]))
    agent._process_message(UserMessage(content=[
        ToolResultBlock(tool_use_id="opt_1", content={"best_score": 7.0}),
    ]))

    trace = agent.get_reasoning_trace()
    assert len(trace.steps) == 1
    step = trace.steps[0]
    assert step.chosen_tool == "decima_optimize"
    # The faithful path must surface the real reasoning ...
    assert "log_gap ISM" in step.tool_rationale
    # ... and NOT the rebuild boilerplate.
    assert _BOILERPLATE not in step.tool_rationale


def test_reasoning_trace_json_and_md_are_faithful(tmp_path):
    agent = _make_agent(tmp_path)

    real_reasoning = "Verifying MHB exists in the Decima task list before optimizing."
    agent._process_message(_assistant([
        TextBlock(real_reasoning),
        ToolUseBlock(id="f1", name="mcp__prediction__decima_filter_tasks",
                     input={"celltype": "MHB"}),
    ]))
    agent._process_message(UserMessage(content=[
        ToolResultBlock(tool_use_id="f1", content={"target_count": 3}),
    ]))

    result = agent.get_design_result(user_goal="design MHB enhancer")
    agent._hooks.end_session(result)

    session_dir = next(tmp_path.glob("session_*"))

    # reasoning_trace.json carries the real reasoning, not boilerplate.
    rt = json.loads((session_dir / "reasoning_trace.json").read_text())
    assert rt["steps"], "reasoning_trace.json must have at least one step"
    rationales = [s["tool_rationale"] for s in rt["steps"]]
    assert any("Verifying MHB exists" in r for r in rationales)
    assert all(_BOILERPLATE not in r for r in rationales)

    # A human-readable reasoning_trace.md is also written and faithful.
    md_path = session_dir / "reasoning_trace.md"
    assert md_path.exists(), "reasoning_trace.md must be written"
    md = md_path.read_text()
    assert "Verifying MHB exists" in md
    assert _BOILERPLATE not in md


def test_reasoning_trace_falls_back_to_boilerplate_without_live(tmp_path):
    """When NO live reasoning was captured (pure tool_calls list with no
    reasoning), the boilerplate rebuild is still the fallback so the
    trace is never empty."""
    agent = _make_agent(tmp_path)
    # Inject a tool call with NO reasoning (simulates a stream we never
    # got live text for).
    agent._result.tool_calls.append({
        "tool_name": "mcp__prediction__decima_predict",
        "tool_input": {},
        "tool_use_id": "x1",
        "tool_output": {"mean": 0.2},
        "reasoning": "",
    })
    trace = agent.get_reasoning_trace()
    assert len(trace.steps) == 1
    # Fallback boilerplate is acceptable here.
    assert _BOILERPLATE in trace.steps[0].tool_rationale


# ---------------------------------------------------------------------------
# Fix 3: persist SDK final text in end_session
# ---------------------------------------------------------------------------


def test_end_session_writes_final_text(tmp_path):
    agent = _make_agent(tmp_path)

    final_answer = (
        "## MHB enhancer design\n\nProposed 3 candidates; top pick reaches "
        "predicted log_gap 7.0. See master report for details."
    )
    # The orchestrator's final TextBlock sets _final_text live.
    agent._process_message(_assistant([
        TextBlock(final_answer),
    ]))
    assert agent.final_text == final_answer

    result = agent.get_design_result(user_goal="design MHB enhancer")
    agent._hooks.end_session(result)

    session_dir = next(tmp_path.glob("session_*"))
    final_path = session_dir / "final_text.md"
    assert final_path.exists(), "end_session must persist final_text.md"
    assert final_answer in final_path.read_text()
