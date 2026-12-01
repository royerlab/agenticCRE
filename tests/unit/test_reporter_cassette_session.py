"""Bind the CLI-approved reporter to the SDK plan, tools and verified result."""

import asyncio
import io
import json

import pytest

from agenticcre.agent import AgenticCREAgent
from agenticcre.cli.stream import StreamingUI
from agenticcre.cli.theme import make_console
from agenticcre.construct import build_scaffold
from agenticcre.construct.reporter_import import REPORTER_CASSETTE_ENV, load_reporter_cassette


@pytest.fixture
def cassette(tmp_path):
    path = tmp_path / "private.fasta"
    scaffold = build_scaffold()
    path.write_text(">example\nAAAACCTTT" + scaffold.minimal_promoter_seq + scaffold.transcript_body)
    return load_reporter_cassette(path, "5-6", "pIGLET14a")


@pytest.mark.parametrize("optimizer", ["ism", "ledidi"])
def test_plan_uses_imported_interval_and_per_session_context(cassette, monkeypatch, optimizer):
    monkeypatch.setenv("AGENTICCRE_DEFAULT_OPTIMIZER", "ledidi")
    monkeypatch.setenv(REPORTER_CASSETTE_ENV, "unrelated-parent-context")
    output = io.StringIO()
    ui = StreamingUI(console=make_console(file=output, force_terminal=False, width=140), interactive=True)
    agent = AgenticCREAgent(reporter_cassette=cassette, cassette_optimizer=optimizer,
                            interactive=True, can_use_tool=ui._can_use_tool)
    ui._agent = agent
    options = agent._build_options("Design with my reporter")
    assert f"Optimizer pinned for this run: `{optimizer}`" in options.system_prompt
    if optimizer == "ledidi":
        assert "State the objective in the plan as simple" in options.system_prompt
        assert "Objective:         {objective_mode} (default: log_gap)" not in options.system_prompt
    assert options.mcp_servers["optimization"]["env"]["AGENTICCRE_DEFAULT_OPTIMIZER"] == optimizer
    assert "5-6" in options.agents["ai-ml-scientist-agent"].prompt
    assert options.mcp_servers["optimization"]["env"][REPORTER_CASSETTE_ENV] == cassette.to_env()
    other = AgenticCREAgent()._build_options("Another run")
    assert other.mcp_servers["optimization"]["env"][REPORTER_CASSETTE_ENV] == ""

    monkeypatch.setattr("rich.prompt.Prompt.ask", lambda *args, **kwargs: "1")
    asyncio.run(ui._can_use_tool("AskUserQuestion", {"questions": [{
        "question": "Approve design?", "options": [{"label": "Proceed"}, {"label": "Decline"}],
    }]}, None))
    assert "editable bases 5-6" in output.getvalue()
    assert "mNeonGreen" in output.getvalue() and "SV40_polyA (+)" in output.getvalue()
    assert agent._result.metadata["approved_cassette_sha256"] == cassette.metadata["cassette_sha256"]
    assert agent._result.metadata["approved_cassette_optimizer"] == optimizer
    assert ("target_mean − background_mean" in output.getvalue()) == (optimizer == "ledidi")
    assert agent._result.metadata.get("approved_cassette_objective_mode") == (
        "simple" if optimizer == "ledidi" else None)


@pytest.mark.parametrize("alter_fixed_base", [False, True])
def test_export_requires_matching_fixed_bases(cassette, alter_fixed_base):
    agent = AgenticCREAgent(reporter_cassette=cassette)
    edited = cassette.with_element("AC")
    entry = {"best_sequence": "AC", "best_score": 1.0, "status": "completed",
             "reporter_cassette": cassette.metadata,
             "optimized_cassette_sequence": ("T" + edited[1:]) if alter_fixed_base else edited}
    agent._result.tool_calls.append({"tool_name": "mcp__optimization__decima_optimize_seeds_wait",
                                     "tool_output": {"seeds": [entry], "best_seed": entry}})
    result = agent.get_design_result("Optimize the imported enhancer")
    if alter_fixed_base:
        assert not result.success
        assert "optimized_cassette_sequence" not in result.metadata
    else:
        assert result.success, result.error_message
        assert result.metadata["optimized_cassette_sequence"] == edited


@pytest.mark.parametrize("status,corrupt", [("completed", False), ("running", False), ("completed", True)])
def test_master_export_only_ranks_verified_optimizer_records(cassette, tmp_path, status, corrupt):
    agent = AgenticCREAgent(reporter_cassette=cassette, cassette_optimizer="ledidi",
                            log_dir=str(tmp_path), verbose=False)
    agent._hooks.session_dir = tmp_path
    # Live role reports can omit IDs or put a Ledidi design in the ISM table.
    # Even a report with apparently better measurements cannot supply a design.
    (tmp_path / "ml_prediction_report.json").write_text(json.dumps({
        "model_used": "decima", "objective_function": "log_gap",
        "candidate_predictions": [{"label": "baseline", "sequence": "CC",
                                   "target_mean": 2.0, "background_mean": 1.0}],
        "ism_designs": [{"sequence_id": "invented", "sequence": "TT", "target_mean": 500.0,
                         "background_mean": 0.0, "objective": "log_gap"}],
    }))
    edited = cassette.with_element("AC")
    entry = {
        "best_sequence": "AC", "target_mean": 3.0, "background_mean": 1.0, "best_score": 2.0,
        "objective_mode": "simple", "status": status, "reporter_cassette": cassette.metadata,
        "optimized_cassette_sequence": ("T" + edited[1:]) if corrupt else edited,
    }
    agent._result.tool_calls.append({"tool_name": "mcp__optimization__ledidi_optimize",
                                     "tool_output": entry})
    result = agent.get_design_result("Optimize this imported reporter")
    exported = tmp_path / "final_sequences.fasta"
    if status != "completed" or corrupt:
        assert not result.success
        assert not exported.exists()
        assert "optimized_cassette_sequence" not in result.metadata
        return
    assert result.success, result.error_message
    assert result.master_report.clarifications["objective"] == "simple"
    assert result.master_report.ml.objective_function == "simple"
    assert result.metadata["cassette_objective_modes"] == ["simple"]
    assert json.loads((tmp_path / "ml_prediction_report.json").read_text())["objective_function"] == "log_gap"
    row, = result.master_report.ranked_candidates
    assert (row["sequence"], row["source"], row["objective"], row["target_mean"]) == (
        "AC", "ledidi", "simple", 3.0)
    assert exported.read_text().splitlines()[1:] == ["AC"]
    assert result.metadata["optimized_cassette_sequence"] == edited
