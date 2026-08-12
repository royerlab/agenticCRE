"""Unit tests for CI1: per-role token accumulator + exact ResultMessage.usage
capture + _compute_cost_breakdown on AgenticCREAgent.

Hermetic: builds real claude_agent_sdk message objects and feeds them through a
fresh AgenticCREAgent._process_message with no real query()/model.
"""

from claude_agent_sdk import (
    AssistantMessage,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)

from agenticcre.agent import AgenticCREAgent
from agenticcre.hooks import ReasoningCaptureHooks
from agenticcre.sdk.result import DesignResult


def _bare_agent() -> AgenticCREAgent:
    """Construct a real AgenticCREAgent, but never run a query against it.

    ``__init__`` only assigns attributes and one uuid4 — no GPU, no network, no
    disk — so the real constructor is the hermetic choice. Leaving ``log_dir``
    unset gives ``_hooks = ReasoningCaptureHooks``, and every ``_direct_log`` /
    ``write_observation`` call site guards on ``isinstance(..., FileLoggingHooks)``,
    so the instrumentation runs without touching disk.

    This used to be ``AgenticCREAgent.__new__(AgenticCREAgent)`` plus a hand-listed
    set of attributes. That set went stale when ``__init__`` gained
    ``_reasoning_provenance``, and ``_process_message`` then raised
    ``AttributeError`` from production code on a half-built object (issue #255).
    Construct the object properly instead, so the fixture cannot drift again.
    """
    return AgenticCREAgent(log_dir=None, verbose=False)


def test_agent_fixture_carries_every_constructor_attribute():
    """Guard against fixture drift (issue #255).

    The instrumentation methods under test read whatever ``__init__`` sets. A
    fixture that hand-lists a subset goes stale the moment ``__init__`` gains an
    attribute, and the symptom is an ``AttributeError`` inside production code
    that looks like a production bug. Compare the fixture's instance dict
    against a real construction so the drift fails here, by name, instead.
    """
    agent = _bare_agent()
    real = AgenticCREAgent(log_dir=None, verbose=False)
    missing = sorted(set(vars(real)) - set(vars(agent)))
    assert not missing, f"fixture is missing constructor attributes: {missing}"

    # Hermetic: every _direct_log / write_observation call site guards on
    # isinstance(_hooks, FileLoggingHooks), so ReasoningCaptureHooks — an
    # unrelated class — keeps the instrumentation off disk.
    assert isinstance(agent._hooks, ReasoningCaptureHooks)


def test_resultmessage_usage_captured():
    agent = _bare_agent()
    rm = ResultMessage(
        subtype="success",
        duration_ms=1000,
        duration_api_ms=900,
        is_error=False,
        num_turns=3,
        session_id="sess1",
        total_cost_usd=2.0,
        usage={
            "input_tokens": 100,
            "output_tokens": 50,
            "cache_read_input_tokens": 900,
            "cache_creation_input_tokens": 10,
        },
        result=None,
    )
    agent._process_message(rm)

    assert agent._result.metadata["usage"]["output_tokens"] == 50
    assert agent._result.metadata["usage"]["input_tokens"] == 100
    assert agent._result.metadata["usage"]["cache_read_input_tokens"] == 900
    assert agent._result.metadata["total_cost_usd"] == 2.0


def test_per_role_token_tally_and_breakdown():
    agent = _bare_agent()

    # 1) Orchestrator emits a Task tool_use binding role 'biologist'.
    orchestrator_msg = AssistantMessage(
        content=[
            ToolUseBlock(
                id="task1",
                name="Task",
                input={"subagent_type": "biologist-agent"},
            )
        ],
        model="claude-opus-4-7",
        parent_tool_use_id=None,
    )
    agent._process_message(orchestrator_msg)
    assert agent._subagent_role_by_parent["task1"] == "biologist"

    # 2) Sub-agent AssistantMessage (parent_tool_use_id="task1") with reasoning
    #    text -> tallies to 'biologist' out_tokens.
    subagent_msg = AssistantMessage(
        content=[TextBlock(text="reasoning text " * 10)],
        model="claude-opus-4-7",
        parent_tool_use_id="task1",
    )
    agent._process_message(subagent_msg)
    assert agent._role_usage_est["biologist"]["out_tokens"] > 0

    # 3) A biologist tool call result -> biologist result_tokens ~100.
    agent._start_observation(
        "t1",
        "mcp__discovery__census_de_genes",
        {"gene": "pax2a"},
        reasoning="r",
        agent_role="biologist",
    )
    agent._finalize_observation("t1", "X" * 400, False)
    assert agent._role_usage_est["biologist"]["result_tokens"] > 0

    # 4) Compute the breakdown apportioning an exact total_cost_usd.
    agent._result.metadata["total_cost_usd"] = 10.0
    cb = agent._compute_cost_breakdown()

    assert "biologist" in cb["per_role"]
    bio = cb["per_role"]["biologist"]
    assert bio["est_output_tokens"] > 0
    assert bio["est_result_tokens"] > 0
    assert bio["est_cost_usd"] > 0

    # Sum of per-role est_cost_usd should ~ equal the exact total (rounding).
    total_attributed = sum(
        v["est_cost_usd"] for v in cb["per_role"].values()
    )
    assert abs(total_attributed - 10.0) < 0.01


def test_end_session_persists_cost_breakdown(tmp_path):
    """CI2: FileLoggingHooks.end_session writes cost_breakdown.json and embeds
    cost_breakdown + usage in metadata.json when the result carries them."""
    import json

    from agenticcre.hooks import FileLoggingHooks

    hooks = FileLoggingHooks(log_dir=str(tmp_path), session_id="ci2", goal="g")
    hooks.start_session(session_id="ci2", goal="g", model="claude-opus-4-7")
    assert hooks.session_dir is not None
    assert (hooks.session_dir / "metadata.json").exists()

    result = DesignResult(
        metadata={
            "total_cost_usd": 3.0,
            "usage": {"output_tokens": 10},
            "cost_breakdown": {
                "total_cost_usd": 3.0,
                "per_role": {
                    "biologist": {
                        "turns": 2,
                        "est_output_tokens": 100,
                        "est_result_tokens": 50,
                        "volume_share": 1.0,
                        "est_cost_usd": 3.0,
                    }
                },
            },
        },
        status="completed",
    )

    hooks.end_session(result)

    cb_path = hooks.session_dir / "cost_breakdown.json"
    assert cb_path.exists()
    with open(cb_path) as f:
        cb = json.load(f)
    assert cb["per_role"]["biologist"]["est_cost_usd"] == 3.0

    with open(hooks.session_dir / "metadata.json") as f:
        metadata = json.load(f)
    assert "cost_breakdown" in metadata
    assert metadata["cost_breakdown"]["per_role"]["biologist"]["est_cost_usd"] == 3.0
    assert metadata["usage"]["output_tokens"] == 10
