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


@pytest.mark.parametrize("wire", ["dict", "json", "blocks", "envelope", "plain"])
@pytest.mark.parametrize("sdk_error", [False, True])
def test_failed_design_retains_failure_in_result_and_trace(wire, sdk_error):
    payload = {"error": "GPU unavailable"}
    value = payload
    if wire == "json": value = json.dumps(payload)
    elif wire == "blocks": value = [{"type": "text", "text": json.dumps(payload)}]
    elif wire == "envelope": value = {"isError": True, "content": [{"type": "text", "text": json.dumps(payload)}]}
    elif wire == "plain":
        value = "GPU unavailable"
        sdk_error = True
    agent = AgenticCREAgent(verbose=False, enable_sdk_hooks=False)
    if wire in ("dict", "envelope"):
        agent._result.tool_calls = [{"tool_name": "optimize_sequence", "tool_input": {},
                                     "tool_output": value, "is_error": sdk_error}]
    else:
        emit(agent, "optimize_sequence", value, is_error=sdk_error)
    result = agent.get_design_result()
    assert result.status == "failed" and not result.success
    assert "GPU unavailable" in result.error_message
    assert result.reasoning.steps[0].outcome == "failure"
    assert result.metadata["tool_errors"]


def test_successful_retry_recovers_run_but_preserves_failed_step():
    agent = AgenticCREAgent(verbose=False, enable_sdk_hooks=False)
    emit(agent, "optimize_sequence", {"error": "OOM"}, is_error=True)
    assert not agent.get_design_result().success
    emit(agent, "optimize_sequence", {"best_sequence": SEQ, "best_score": 2}, uid="retry")
    result = agent.get_design_result()
    assert result.status == "designed" and result.success
    assert result.error_message is None
    assert [s.outcome for s in result.reasoning.steps] == ["failure", "success"]
    assert len(agent.get_reasoning_trace().steps) == 2
    assert len(result.metadata["tool_errors"]) == 1


def test_late_result_updates_pending_trace_without_duplicate():
    agent = AgenticCREAgent(verbose=False, enable_sdk_hooks=False)
    agent._process_message(AssistantMessage(model="stub", content=[
        ToolUseBlock(id="pending", name="optimize_sequence", input={})]))
    assert agent.get_reasoning_trace().steps[0].outcome == "pending"
    agent._process_message(UserMessage(content=[ToolResultBlock(
        tool_use_id="pending", content="timeout", is_error=True)]))
    trace = agent.get_reasoning_trace()
    assert len(trace.steps) == 1 and trace.steps[0].outcome == "failure"


def test_unrelated_lookup_does_not_recover_a_failed_design():
    agent = AgenticCREAgent(verbose=False)
    emit(agent, "optimize_sequence", {"best_sequence": SEQ, "best_score": 2}, uid="first")
    emit(agent, "optimize_sequence", {"error": "OOM"}, uid="second", is_error=True)
    emit(agent, "atlas_search", {"matches": []}, uid="lookup")
    result = agent.get_design_result()
    assert result.status == "failed" and not result.success
    assert result.designed_sequence == SEQ  # valid partial output remains inspectable
    assert result.error_message == "OOM"


@pytest.mark.asyncio
async def test_partial_live_hooks_and_streamed_failure_merge_by_id():
    from agenticcre.hooks import ReasoningCaptureHooks
    hooks = ReasoningCaptureHooks()
    await hooks.pre_tool_use({"tool_name": "atlas_search"}, "live", None)
    original_rationale = hooks.trace.steps[0].tool_rationale
    hooks.rebuild_from_tool_calls([
        {"tool_use_id": "live", "tool_name": "atlas_search", "tool_output": "timeout", "is_error": True},
        {"tool_use_id": "unhooked", "tool_name": "jaspar_scan", "tool_output": {"motifs": []}},
    ])
    assert len(hooks.trace.steps) == 2
    assert hooks.trace.steps[0].tool_rationale == original_rationale
    assert [s.outcome for s in hooks.trace.steps] == ["failure", "success"]


@pytest.mark.asyncio
@pytest.mark.parametrize("recover", [False, True])
async def test_headless_wait_recovery_is_bounded_and_honest(monkeypatch, recover):
    queries = []
    good = {"best_sequence": SEQ, "best_score": 2.0}

    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def query(self, text): queries.append(text)
        async def receive_response(self):
            number = len(queries)
            if number == 1:
                name, args, output = "decima_optimize_seeds", {}, {"run_id": "r", "status": "submitted"}
            else:
                name, args = "decima_optimize_seeds_wait", {"run_id": "r"}
                output = {"error": "Unknown run_id"}
                if recover:
                    output = {"run_id": "r", "n_seeds": 1, "seeds": [good], "best_seed": good}
            yield AssistantMessage(model="stub", content=[ToolUseBlock(id=str(number), name=name, input=args)])
            yield UserMessage(content=[ToolResultBlock(tool_use_id=str(number), content=json.dumps(output))])

    monkeypatch.setattr("agenticcre.agent.ClaudeSDKClient", Client)
    agent = AgenticCREAgent(verbose=False, max_turns=10)
    await agent._run_once_bidirectional("goal", None)
    result = agent.get_design_result()
    assert len(queries) == (2 if recover else 4)
    assert result.success is recover
    assert result.metadata["uncollected_ism_runs"] == ([] if recover else ["r"])
    if not recover:
        assert result.status == "failed" and "not collected" in result.error_message


def test_json_error_envelope_with_plain_text_is_not_a_success():
    from agenticcre.tool_results import tool_call_error
    raw = json.dumps({"isError": True, "content": [{"type": "text", "text": "permission denied"}]})
    assert "permission denied" in tool_call_error({"tool_output": raw})


def test_successful_analysis_followup_clears_current_failure_but_keeps_trace():
    agent = AgenticCREAgent(verbose=False)
    emit(agent, "atlas_search", {"error": "unavailable"})
    assert not agent.get_design_result().success
    emit(agent, "atlas_search", {"matches": []}, uid="retry")
    result = agent.get_design_result()
    assert result.status == "completed" and result.success and result.error_message is None
    assert [s.outcome for s in result.reasoning.steps] == ["failure", "success"]


def test_successful_sdk_followup_preserves_prior_terminal_error_history():
    agent = AgenticCREAgent(verbose=False)
    emit(agent, "atlas_search", {"matches": []})
    terminal(agent)
    assert not agent.get_design_result().success
    terminal(agent, is_error=False, subtype="success", message="Completed after retry")
    result = agent.get_design_result()
    assert result.success and result.status == "completed" and result.error_message is None
    assert result.metadata["sdk_failures"][0]["subtype"] == "error_max_turns"


@pytest.mark.parametrize("status", ["cancelled", "failed", "error", "running", "pending"])
def test_seed_winner_with_non_success_status_is_not_a_design(status):
    agent = AgenticCREAgent(verbose=False)
    invalid = {"status": status, "best_sequence": SEQ, "best_score": 3}
    emit(agent, "decima_optimize_seeds_wait", {"seeds": [invalid], "best_seed": invalid})
    result = agent.get_design_result()
    assert not result.success and result.designed_sequence is None
    assert result.metadata["design_candidates"] == []


@pytest.mark.parametrize("output", ["not JSON", "[]", "null", "42", [], {"content": []}])
@pytest.mark.parametrize("partial", [False, True])
def test_malformed_design_result_fails_and_preserves_valid_partial_output(output, partial):
    agent = AgenticCREAgent(verbose=False)
    if partial:
        emit(agent, "optimize_sequence", {"best_sequence": SEQ, "best_score": 2}, uid="first")
    emit(agent, "optimize_sequence", output, uid="malformed")
    result = agent.get_design_result()
    assert result.status == "failed" and not result.success
    assert result.error_message == "Design tool returned no usable structured result"
    assert result.designed_sequence == (SEQ if partial else None)
    assert result.scores == ({"best_score": 2} if partial else {})


def test_nullable_error_field_does_not_discard_valid_design():
    agent = AgenticCREAgent(verbose=False)
    emit(agent, "optimize_sequence", {"error": None, "best_sequence": SEQ, "best_score": 0})
    result = agent.get_design_result()
    assert result.status == "designed" and result.success
    assert result.designed_sequence == SEQ and result.scores == {"best_score": 0}


def test_requested_design_with_failed_oracle_and_successful_report_is_failure():
    agent = AgenticCREAgent(verbose=False)
    emit(agent, "write_session_report", {"status": "written"}, uid="report")
    emit(agent, "decima_predict", {"success": False, "message": "checkpoint missing"}, uid="oracle")
    for _ in range(2):
        result = agent.get_design_result(user_goal="Design a myotome enhancer")
        assert result.status == "failed" and result.success is False
        assert "checkpoint missing" in result.error_message
        assert result.reasoning.metadata["task_outcome"]["status"] == "failed"
    assert [step.outcome for step in result.reasoning.steps] == ["success", "failure"]


def test_requested_design_without_attempt_is_incomplete_but_analysis_can_complete():
    design = AgenticCREAgent(verbose=False)
    emit(design, "atlas_search", {"matches": []})
    result = design.get_design_result(user_goal="Please create an enhancer")
    assert result.status == "incomplete" and not result.success
    assert "without a tool-derived sequence" in result.summary()

    analysis = AgenticCREAgent(verbose=False)
    emit(analysis, "atlas_search", {"matches": []})
    result = analysis.get_design_result(user_goal="Analyze the design of this enhancer")
    assert result.status == "completed" and result.success


def test_plan_refusal_dominates_successful_non_design_tool_and_repeated_finalization():
    agent = AgenticCREAgent(verbose=False)
    emit(agent, "atlas_search", {"matches": []})
    agent._result.metadata["user_declined_plan"] = True
    for _ in range(2):
        result = agent.get_design_result(user_goal="Design an enhancer")
        assert result.status == "declined" and result.success is False
        assert result.reasoning.metadata["task_outcome"]["status"] == "declined"


def test_cancellation_dominates_successful_non_design_tool():
    agent = AgenticCREAgent(verbose=False)
    emit(agent, "atlas_search", {"matches": []})
    agent._result.metadata["user_cancelled"] = True
    agent._result.error_message = "Earlier incomplete design"
    result = agent.get_design_result(user_goal="Design an enhancer")
    assert result.status == "cancelled" and result.success is False
    assert result.error_message == "Agent stopped by user"
    assert result.reasoning.metadata["task_outcome"]["error_message"] == result.error_message


def test_goal_intent_is_recomputed_after_an_earlier_empty_goal():
    agent = AgenticCREAgent(verbose=False)
    emit(agent, "atlas_search", {"matches": []})
    assert agent.get_design_result().status == "completed"
    assert agent.get_design_result(user_goal="Can you please design an enhancer?").status == "incomplete"


@pytest.mark.parametrize("goal", ["Create a report comparing models", "Analyze the design of this enhancer"])
def test_analysis_phrasing_with_design_words_stays_analysis(goal):
    agent = AgenticCREAgent(verbose=False)
    emit(agent, "atlas_search", {"matches": []})
    result = agent.get_design_result(user_goal=goal)
    assert result.status == "completed" and result.success


def test_unrecognized_design_goal_still_fails_when_every_oracle_fails():
    agent = AgenticCREAgent(verbose=False)
    emit(agent, "write_session_report", {"status": "written"}, uid="report")
    emit(agent, "decima_predict", {"error": "checkpoint unavailable"}, uid="oracle")
    result = agent.get_design_result(user_goal="I would like a muscle-specific enhancer")
    assert result.status == "failed" and not result.success
    assert "checkpoint unavailable" in result.error_message


def test_analysis_oracle_failure_is_not_recovered_by_report_write_but_oracle_retry_is():
    agent = AgenticCREAgent(verbose=False)
    emit(agent, "decima_predict", {"error": "GPU unavailable"}, uid="predict")
    emit(agent, "write_session_report", {"status": "written"}, uid="report")
    result = agent.get_design_result(user_goal="Analyze this sequence")
    assert result.status == "failed" and not result.success
    emit(agent, "decima_predict", {"predictions": [0.2]}, uid="retry")
    result = agent.get_design_result(user_goal="Analyze this sequence")
    assert result.status == "completed" and result.success


def test_approved_plan_is_design_intent_even_when_goal_wording_is_ambiguous():
    agent = AgenticCREAgent(verbose=False)
    agent._result.metadata["user_approved_plan"] = True
    emit(agent, "atlas_search", {"matches": []})
    result = agent.get_design_result(user_goal="I would like a muscle-specific enhancer")
    assert result.status == "incomplete" and not result.success
    assert result.metadata["task_intent"] == "design"
