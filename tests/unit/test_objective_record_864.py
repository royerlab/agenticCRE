"""The reported objective must be the one the tools ran (#864).

A run with an imported reporter already reconciles this. A run without one did
not, so its master report could name an objective no tool executed. Every
expected value below is a literal; none is read from the code under test.
"""

import json

from agenticcre.agent import AgenticCREAgent


def _agent():
    return AgenticCREAgent(verbose=False)


def _call(agent, tool_name, output, tool_input=None):
    agent._result.tool_calls.append({
        "tool_name": "mcp__optimization__" + tool_name,
        "tool_input": tool_input if tool_input is not None else {},
        "tool_output": json.dumps(output),
    })


def _refused(agent, tool_name, tool_input, message):
    agent._result.tool_calls.append({
        "tool_name": "mcp__optimization__" + tool_name,
        "tool_input": tool_input,
        "tool_output": json.dumps({"error": message}),
    })


REFUSAL = ("A cassette Ledidi objective requires an imported reporter and the "
           "Ledidi optimizer.")


def test_no_optimizer_call_reports_no_objective():
    """The control. With nothing to read, the helper must invent nothing.

    If this returned a mode, every other assertion here would be meaningless.
    """
    agent = _agent()
    assert agent._objective_modes_from_tool_calls() == ([], [])


def test_a_non_optimizer_call_is_not_read_for_an_objective():
    agent = _agent()
    _call(agent, "decima_predict", {"objective_mode": "log_gap"})
    assert agent._objective_modes_from_tool_calls() == ([], [])


def test_the_executed_mode_comes_from_the_result():
    agent = _agent()
    _call(agent, "ledidi_optimize",
          {"best_sequence": "ACGT", "objective_mode": "simple"})
    assert agent._objective_modes_from_tool_calls() == (["simple"], [])


def test_a_refused_mode_comes_from_the_arguments():
    """A refusal carries no result, so the requested mode is in the call."""
    agent = _agent()
    _refused(agent, "ledidi_optimize", {"objective_mode": "log_gap"}, REFUSAL)
    assert agent._objective_modes_from_tool_calls() == ([], ["log_gap"])


def test_the_refused_and_the_executed_mode_are_both_recorded():
    """The #768 sequence: log_gap is refused, the retry runs simple."""
    agent = _agent()
    _refused(agent, "ledidi_optimize", {"objective_mode": "log_gap"}, REFUSAL)
    _call(agent, "ledidi_optimize",
          {"best_sequence": "ACGT", "objective_mode": "simple"})
    assert agent._objective_modes_from_tool_calls() == (["simple"], ["log_gap"])


def test_seed_wait_entries_are_read_one_by_one():
    agent = _agent()
    _call(agent, "decima_optimize_seeds_wait", {"seeds": [
        {"best_sequence": "ACGT", "objective_mode": "log_gap"},
        {"best_sequence": "TGCA", "objective_mode": "log_gap"},
    ]})
    assert agent._objective_modes_from_tool_calls() == (["log_gap"], [])


def test_two_different_executed_modes_are_both_named():
    agent = _agent()
    _call(agent, "ledidi_edit",
          {"edited_sequence": "ACGT", "objective_mode": "simple"})
    _call(agent, "decima_optimize",
          {"best_sequence": "TGCA", "objective_mode": "log_gap"})
    assert agent._objective_modes_from_tool_calls() == (
        ["log_gap", "simple"], [])


def test_a_result_without_an_objective_contributes_nothing():
    agent = _agent()
    _call(agent, "ledidi_optimize", {"best_sequence": "ACGT"})
    assert agent._objective_modes_from_tool_calls() == ([], [])


def test_a_malformed_result_does_not_raise():
    agent = _agent()
    agent._result.tool_calls.append({
        "tool_name": "mcp__optimization__ledidi_optimize",
        "tool_input": "not a dict",
        "tool_output": "not json",
    })
    assert agent._objective_modes_from_tool_calls() == ([], [])


# --- the consolidation path, not just the helper -----------------------------


def _assembled(tmp_path, claimed, calls):
    """Assemble a master report with an agent-claimed objective and real calls."""
    (tmp_path / "ml_prediction_report.json").write_text(json.dumps({
        "model_used": "test",
        "objective_function": claimed,
        "ism_designs": [dict(id="x", target_mean=2, background_mean=1)],
    }))
    agent = AgenticCREAgent(log_dir=str(tmp_path), verbose=False)
    agent._hooks.session_dir = tmp_path
    agent._final_text = "one design"
    for tool_name, output in calls:
        _call(agent, tool_name, output)
    master = agent._assemble_master_report("test")
    return agent, master


def test_the_report_names_the_objective_the_tool_ran_not_the_one_claimed(tmp_path):
    """The #768 outcome: the agent writes log_gap, the optimizer ran simple.

    Before #864 the shipped report said log_gap.
    """
    agent, master = _assembled(tmp_path, "log_gap", [
        ("ledidi_optimize", {"best_sequence": "ACGT", "objective_mode": "simple"}),
    ])
    assert master.ml.objective_function == "simple"
    assert agent._result.metadata["executed_objective_modes"] == ["simple"]
    assert agent._result.metadata["reported_objective_function"] == "log_gap"
    assert "Executed objective modes: simple." in master.summary_markdown


def test_an_agreeing_claim_records_no_disagreement(tmp_path):
    """The control. When the two agree, nothing is flagged."""
    agent, master = _assembled(tmp_path, "simple", [
        ("ledidi_optimize", {"best_sequence": "ACGT", "objective_mode": "simple"}),
    ])
    assert master.ml.objective_function == "simple"
    assert "reported_objective_function" not in agent._result.metadata


def test_no_optimizer_call_leaves_the_agents_claim_alone(tmp_path):
    """With nothing executed, the helper must not blank the field."""
    agent, master = _assembled(tmp_path, "log_gap", [])
    assert master.ml.objective_function == "log_gap"
    assert "executed_objective_modes" not in agent._result.metadata
