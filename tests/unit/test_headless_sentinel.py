"""Unit tests for the headless AskUserQuestion sentinel (Option 3).

Covers the wiring added so that in headless (``query()``/one-shot) runs, a
fired ``AskUserQuestion`` no longer returns an empty answer and stalls the
agent mid-plan. Instead ``run_once`` drives a bidirectional client and injects
``HEADLESS_ASKUSER_SENTINEL`` as the next user turn.

These are pure-Python tests of the detection helper + flag wiring + sentinel
content; the end-to-end behavior (5/5 grounded full plans, 0 stalls) is
validated by the live neutral headless experiment, not here.
"""

from __future__ import annotations

from types import SimpleNamespace

from agenticcre.agent import AgenticCREAgent, HEADLESS_ASKUSER_SENTINEL


def test_headless_auto_answer_defaults_on():
    agent = AgenticCREAgent(organism="human", enable_sdk_hooks=False)
    assert agent.headless_auto_answer is True


def test_headless_auto_answer_can_be_disabled():
    agent = AgenticCREAgent(
        organism="human", enable_sdk_hooks=False, headless_auto_answer=False
    )
    assert agent.headless_auto_answer is False


def test_sentinel_is_actionable_and_no_human():
    # The sentinel must (a) tell the agent no human is available, (b) forbid
    # re-asking, (c) require it to proceed, and (d) require documenting the
    # assumption — that combination is what converts a stall into an
    # auditable plan.
    low = HEADLESS_ASKUSER_SENTINEL.lower()
    assert "no interactive user" in low
    assert "do not ask again" in low
    assert "proceed" in low
    assert "assumption" in low


def test_msg_has_askuserquestion_detects_tool_use():
    from claude_agent_sdk import AssistantMessage, ToolUseBlock

    block = ToolUseBlock(id="t1", name="AskUserQuestion", input={"questions": []})
    msg = AssistantMessage(content=[block], model="claude-sonnet-4-5")
    assert AgenticCREAgent._msg_has_askuserquestion(msg) is True


def test_msg_has_askuserquestion_ignores_other_tools():
    from claude_agent_sdk import AssistantMessage, ToolUseBlock

    block = ToolUseBlock(
        id="t2", name="mammalian_list_celltypes", input={"organism": "human"}
    )
    msg = AssistantMessage(content=[block], model="claude-sonnet-4-5")
    assert AgenticCREAgent._msg_has_askuserquestion(msg) is False


def test_msg_has_askuserquestion_ignores_non_assistant_messages():
    # A plain object that is not an AssistantMessage must not match.
    assert AgenticCREAgent._msg_has_askuserquestion(SimpleNamespace(content=[])) is False
