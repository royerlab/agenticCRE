"""Release regressions using actual SDK message shapes, without model calls."""
import json

import pytest
from claude_agent_sdk import AssistantMessage, ToolUseBlock, ToolResultBlock, UserMessage

from agenticcre.agent import AgenticCREAgent

SEQ = "ACGT" * 50


def emit(agent, name, output, *, uid="tool-1", is_error=False):
    agent._process_message(AssistantMessage(model="stub", content=[
        ToolUseBlock(id=uid, name=name, input={})
    ]))
    # Dict is a historical input format; newer SDKs deliver text/content lists.
    if isinstance(output, dict):
        output = json.dumps(output)
    agent._process_message(UserMessage(content=[
        ToolResultBlock(tool_use_id=uid, content=output, is_error=is_error)
    ]))


@pytest.mark.parametrize("name", ["optimize_sequence", "grelu_optimize", "mammalian_optimize"])
@pytest.mark.parametrize("wire_format", ["json", "blocks"])
def test_modern_optimizer_preserves_tool_sequence_and_metrics(name, wire_format):
    payload = {"best_sequence": SEQ, "best_score": 0.0, "model": "mpra-gosai",
               "target_mean_final": 1.3, "background_mean_final": 0.4}
    encoded = json.dumps(payload)
    if wire_format == "blocks":
        encoded = [{"type": "text", "text": encoded}]
    agent = AgenticCREAgent(verbose=False)
    emit(agent, "mcp__optimization__" + name, encoded)
    result = agent.get_design_result()
    assert result.success and result.status == "designed"
    assert result.designed_sequence == SEQ
    assert result.sequence_provenance == "tool"
    assert result.scores == {"best_score": 0.0}
    assert result.metadata["optimization_result"] == payload


def test_seed_wait_keeps_winner_and_all_candidates():
    good = {"best_sequence": SEQ, "best_score": 2.0, "objective_mode": "log_gap"}
    other = {"best_sequence": "TGCA" * 50, "best_score": 1.0, "objective_mode": "log_gap"}
    agent = AgenticCREAgent(verbose=False)
    emit(agent, "decima_optimize_seeds_wait", {
        "run_id": "r", "seeds": [good, other, {"error": "failed"}], "best_seed": good,
    })
    result = agent.get_design_result()
    assert result.designed_sequence == SEQ and result.success
    assert len(result.metadata["design_candidates"]) == 2
    assert result.scores["best_score"] == 2.0


def test_multiobjective_seed_wait_never_invents_scalar_winner_from_prose():
    one = {"best_sequence": SEQ, "best_score": 2.0, "objective_mode": "log_gap"}
    two = {"best_sequence": "TGCA" * 50, "best_score": 20.0, "objective_mode": "target_only"}
    agent = AgenticCREAgent(verbose=False)
    agent._final_text = "Best: " + SEQ
    emit(agent, "decima_optimize_seeds_wait", {
        "run_id": "r", "seeds": [one, two], "best_seed": None,
        "best_seed_per_objective": {"log_gap": one, "target_only": two},
    })
    result = agent.get_design_result()
    assert result.designed_sequence is None and result.scores == {}
    assert result.success and result.status == "completed"
    assert result.metadata["design_selection_required"] is True
    assert {c["best_sequence"] for c in result.metadata["design_candidates"]} == {SEQ, "TGCA" * 50}


@pytest.mark.parametrize("name", ["optimize_sequence", "grelu_optimize", "mammalian_optimize", "decima_optimize_seeds_wait"])
def test_modern_optimizer_missing_sequence_is_failed(name):
    agent = AgenticCREAgent(verbose=False)
    emit(agent, name, {"seeds": [], "best_seed": None, "best_score": 1.0})
    result = agent.get_design_result()
    assert not result.success and result.status == "failed"
    assert result.designed_sequence is None


def terminal(agent, *, is_error=True, subtype="error_max_turns", message="Exceeded maximum turns"):
    from claude_agent_sdk import ResultMessage
    agent._process_message(ResultMessage(
        subtype=subtype, duration_ms=10, duration_api_ms=10, is_error=is_error,
        num_turns=2, session_id="stub", result=message,
    ))


@pytest.mark.parametrize("prior", ["none", "lookup", "design"])
@pytest.mark.parametrize("subtype", ["error_max_turns", "error_during_execution", "error_max_budget_usd"])
def test_sdk_terminal_failure_dominates_partial_outputs(prior, subtype):
    agent = AgenticCREAgent(verbose=False)
    if prior == "lookup":
        emit(agent, "atlas_search", {"matches": []})
    elif prior == "design":
        emit(agent, "optimize_sequence", {"best_sequence": SEQ, "best_score": 2.0})
    terminal(agent, subtype=subtype)
    for _ in range(2):
        result = agent.get_design_result()
        assert result.status == "failed" and not result.success
        assert result.error_message == "Exceeded maximum turns"
        assert result.metadata["sdk_result"]["subtype"] == subtype
        assert result.designed_sequence == (SEQ if prior == "design" else None)


def test_sdk_error_without_message_retains_subtype():
    agent = AgenticCREAgent(verbose=False)
    terminal(agent, message=None)
    assert agent.get_design_result().error_message == "error_max_turns"


@pytest.mark.asyncio
async def test_headless_sdk_failure_does_not_trigger_another_query(monkeypatch):
    from claude_agent_sdk import ResultMessage
    queries = []

    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def query(self, text): queries.append(text)
        async def receive_response(self):
            yield AssistantMessage(model="stub", content=[ToolUseBlock(id="ask", name="AskUserQuestion", input={})])
            yield ResultMessage(subtype="error_max_turns", duration_ms=1, duration_api_ms=1,
                                is_error=True, num_turns=1, session_id="stub", result="Limit")

    monkeypatch.setattr("agenticcre.agent.ClaudeSDKClient", Client)
    agent = AgenticCREAgent(verbose=False)
    await agent._run_once_bidirectional("goal", None)
    assert queries == ["goal"]
    assert not agent.get_design_result().success
