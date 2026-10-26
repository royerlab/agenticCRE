"""Headless delegation must complete, with optional logging switched off too."""
import asyncio
from unittest.mock import patch

import pytest
from claude_agent_sdk import AssistantMessage, ResultMessage, ToolUseBlock, UserMessage, ToolResultBlock

from agenticcre.agent import AgenticCREAgent
from agenticcre.cli.main import _result_exit_code
from agenticcre.sdk.headless_guard import deny_background_delegation, headless_completion


def call(name, output=None, args=None, **extra):
    result = {"tool_name": name, "tool_input": args or {}, "tool_use_id": "task-1", **extra}
    if output is not None:
        result["tool_output"] = output
    return result


@pytest.mark.parametrize("tool", ["Task", "Agent"])
@pytest.mark.parametrize("value", [True, "true", "false", 1, 0, None, [], {}])
def test_background_or_malformed_boolean_is_denied(tool, value):
    args = {"run_in_background": value, "subagent_type": "biologist-agent"}
    decision = asyncio.run(deny_background_delegation(
        {"tool_name": tool, "tool_input": args}, "task-1", {},
    ))
    assert decision["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert "synchronously" in decision["hookSpecificOutput"]["permissionDecisionReason"]
    assert args["run_in_background"] is value


@pytest.mark.parametrize("args", [{}, {"run_in_background": False}])
def test_synchronous_calls_preserve_other_permission_policies(args):
    assert asyncio.run(deny_background_delegation({"tool_name": "Agent", "tool_input": args}, None, {})) == {}


def test_guard_does_not_touch_scientific_tools_with_similar_names():
    assert asyncio.run(deny_background_delegation({"tool_name": "mcp__custom__Agent", "tool_input": {}}, None, {})) == {}
    assert asyncio.run(deny_background_delegation({"tool_name": "Agent", "tool_input": []}, None, {}))["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("hooks", [False, True])
@pytest.mark.parametrize("profile", ["tool-only", "trusted-shell"])
def test_correctness_guard_survives_logging_toggle_and_permission_mode(hooks, profile):
    agent = AgenticCREAgent(enable_sdk_hooks=hooks, execution_profile=profile, verbose=False)
    options = agent._build_options("task")
    matchers = options.hooks["PreToolUse"]
    assert any(deny_background_delegation in matcher.hooks for matcher in matchers)
    assert "Background delegation is rejected" in options.system_prompt
    assert ("PostToolUse" in options.hooks) is hooks


def test_interactive_profile_does_not_gain_headless_guard():
    options = AgenticCREAgent(interactive=True, enable_sdk_hooks=False, verbose=False)._build_options("task")
    assert options.hooks is None


@pytest.mark.parametrize("output,args", [
    (None, {}),
    ("Async agent launched successfully. agentId: child-1", {}),
    ([{"type": "text", "text": "Async agent launched successfully. agentId: child-1"}], {}),
    ({"isAsync": True, "agentId": "child-1"}, {}),
    ({"content": [{"type": "text", "text": "Async agent launched successfully. agentId: child-1"}]}, {}),
    ({"status": " running ", "agentId": "child-1"}, {}),
    ("Agent started", {"run_in_background": True}),
])
def test_unfinished_delegation_cannot_be_hidden_by_other_work(output, args):
    agent = AgenticCREAgent(verbose=False)
    agent._result.tool_calls = [
        call("mcp__discovery__atlas_search", {"results": []}),
        call("Agent", output, args),
    ]
    result = agent.get_design_result()
    assert result.status == "failed" and result.success is False
    assert result.metadata["headless_completion"]["unresolved_delegations"] == ["task-1"]


def test_original_toolsearch_and_background_dispatch_is_failed():
    agent = AgenticCREAgent(verbose=False)
    agent._result.tool_calls = [call("ToolSearch", "Agent available"), call("Agent", "launched", {"run_in_background": True})]
    agent._result.metadata["sdk_result"] = {"is_error": False, "subtype": "success"}
    result = agent.get_design_result()
    assert result.status == "failed" and not result.success


def test_denied_dispatch_then_synchronous_retry_can_succeed():
    agent = AgenticCREAgent(verbose=False)
    agent._result.tool_calls = [call("Agent", "Background denied", {"run_in_background": True}, is_error=True)]
    assert not agent.get_design_result().success
    agent._result.tool_calls.append(call("Agent", "Analysis completed", {"run_in_background": False}, tool_use_id="retry"))
    result = agent.get_design_result()
    assert result.status == "completed" and result.success
    assert result.error_message is None


@pytest.mark.parametrize("name,output", [("ToolSearch", "loaded"), ("AskUserQuestion", ""), ("mcp__synthesis__record_step", {"recorded": True})])
def test_housekeeping_only_is_not_completed_work(name, output):
    agent = AgenticCREAgent(verbose=False)
    agent._result.tool_calls = [call(name, output)]
    assert agent.get_design_result().status == "failed"


def test_completed_specialist_without_child_tool_trace_is_legitimate():
    state = headless_completion([call("Task", "The requested conceptual analysis is complete.")])
    assert not state["unresolved_delegations"] and not state["orchestration_only"]
    assert state["successful_work_calls"] == 1


def test_empty_delegation_and_failed_scientific_call_are_not_work():
    assert headless_completion([call("Agent", [])])["orchestration_only"]
    assert headless_completion([call("atlas_search", {"error": "offline"})])["successful_work_calls"] == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("auto_answer", [False, True])
async def test_run_once_keeps_hook_channel_open_even_if_interactive_was_set(auto_answer):
    observed = []

    class Client:
        def __init__(self, options):
            observed.append(options)
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return None
        async def query(self, text):
            observed.append(text)
        async def receive_response(self):
            yield AssistantMessage(content=[ToolUseBlock(id="s1", name="Agent", input={"run_in_background": False})], model="test")
            yield UserMessage(content=[ToolResultBlock(tool_use_id="s1", content="Completed analysis", is_error=False)])
            yield ResultMessage(subtype="success", duration_ms=1, duration_api_ms=1, is_error=False, num_turns=1, session_id="test", total_cost_usd=0)

    agent = AgenticCREAgent(interactive=True, enable_sdk_hooks=False, headless_auto_answer=auto_answer, verbose=False)
    with patch("agenticcre.agent.ClaudeSDKClient", Client):
        result = await agent.run_once("analyze")
    assert result.success and result.status == "completed"
    assert len(observed) == 2
    assert any(deny_background_delegation in matcher.hooks for matcher in observed[0].hooks["PreToolUse"])


@pytest.mark.parametrize("output", ["   ", [{"type": "text", "text": "\n"}],
    {"content": [{"type": "text", "text": ""}]}, {"result": ""}, {"status": "completed"}])
def test_empty_delegation_envelopes_are_not_completed_work(output):
    assert headless_completion([call("Agent", output)])["orchestration_only"]


@pytest.mark.parametrize("status", ["unverified_sequence", "error", "failed"])
@pytest.mark.parametrize("diagnostic", ["Original actionable failure", None])
def test_noop_guard_preserves_existing_failure_diagnosis(status, diagnostic):
    agent = AgenticCREAgent(verbose=False)
    agent._result.status = status
    agent._result.success = True  # A stale success flag must still be cleared.
    agent._result.error_message = diagnostic
    agent._result.tool_calls = [call("ToolSearch", "Agent available")]

    result = agent.get_design_result()

    assert result.status == status
    assert result.success is False
    assert result.metadata["headless_completion"]["orchestration_only"]
    assert result.error_message == diagnostic

    # A later completed delegation must not let this guard take ownership of
    # an unrelated pre-existing failure, even when it had no diagnostic.
    agent._result.tool_calls.append(call("Agent", "Analysis completed", tool_use_id="retry"))
    result = agent.get_design_result()
    assert result.status == status
    assert result.success is False
    assert result.error_message == diagnostic


def _delegations(*outcomes):
    """One Task call per role, plus one unrelated scientific call that works."""
    calls = []
    for index, (role, failed) in enumerate(outcomes):
        output = {"error": f"{role} crashed"} if failed else {"report": f"{role} analysis"}
        calls.append(call("Task", output, {"subagent_type": role},
                          tool_use_id=f"task-{index}", is_error=failed))
    calls.append(call("mcp__discovery__atlas_search", {"results": ["peak-1"]}, tool_use_id="science-1"))
    return calls


def test_run_where_every_delegation_failed_is_not_a_success():
    """A successful scientific call must not absorb three dead sub-agents."""
    agent = AgenticCREAgent(verbose=False)
    agent._result.tool_calls = _delegations(
        ("biologist-agent", True), ("ai-ml-scientist", True), ("comp-biologist", True),
    )

    result = agent.get_design_result()

    assert result.success is False
    assert result.status == "failed"
    assert _result_exit_code(result) != 0
    completion = result.metadata["headless_completion"]
    assert completion["failed_delegations"] == [
        "biologist-agent", "ai-ml-scientist", "comp-biologist",
    ]
    assert completion["completed_delegations"] == 0
    for role in ("biologist-agent", "ai-ml-scientist", "comp-biologist"):
        assert role in result.error_message


def test_run_where_every_delegation_succeeded_still_reports_success():
    """The mirror case: a fix that fails everything must not pass test one."""
    agent = AgenticCREAgent(verbose=False)
    agent._result.tool_calls = _delegations(
        ("biologist-agent", False), ("ai-ml-scientist", False), ("comp-biologist", False),
    )

    result = agent.get_design_result()

    assert result.success is True
    assert result.status == "completed"
    assert _result_exit_code(result) == 0
    assert result.error_message is None
    completion = result.metadata["headless_completion"]
    assert completion["failed_delegations"] == []
    assert completion["completed_delegations"] == 3


def test_one_surviving_delegation_keeps_the_run_recoverable():
    """A sub-agent that came back with work is the existing retry path."""
    state = headless_completion(_delegations(("biologist-agent", True), ("comp-biologist", False)))
    assert state["failed_delegations"] == ["biologist-agent"]
    assert state["completed_delegations"] == 1

    agent = AgenticCREAgent(verbose=False)
    agent._result.tool_calls = _delegations(("biologist-agent", True), ("comp-biologist", False))
    result = agent.get_design_result()
    assert result.success is True and result.status == "completed"
