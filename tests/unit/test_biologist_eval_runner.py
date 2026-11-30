import json
from pathlib import Path

import pytest


@pytest.fixture
def runner(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]))
    from scripts.biologist_eval import run
    return run


def test_panel_lists_twelve_eligible_contrasts_without_credentials(runner, monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert runner.main(["--list"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 12
    assert "heart (285) vs myotome (167)" in lines[0]


def test_published_reference_matches_case_pins_and_independent_agent_runs(runner):
    directory = Path(__file__).resolve().parents[2] / "docs/validation/biologist-expression-eval-2026-11-25"
    calibration = json.loads((directory / "direct.json").read_text())
    cases = {case["id"]: case for case in runner.load_cases(runner.DEFAULT_CASES)}
    reference = {row["case_id"]: row for row in calibration["cases"]}
    assert reference.keys() == cases.keys()
    for case_id, row in reference.items():
        case = cases[case_id]
        assert row["status"] == "passed"
        assert row["dataset_version_id"] == case["dataset_version_id"]
        assert row["available_cells"] == case["available_cells"]
        assert row["n_cells_used"] == min(calibration["parameters"]["max_cells"], sum(case["available_cells"].values()))

    case_id = "heart-myotome-16hpf"
    session_ids = set()
    for arm in ("baseline", "prior"):
        run = json.loads((directory / "pilot" / f"{case_id}.{arm}.json").read_text())
        session_ids.add(run["sdk_session_id"])
        evidence = run["assessment"]
        assert run["status"] == "pass" and all(evidence["checks"].values())
        assert evidence["comparison"]["inventory_role"] == "biologist"
        assert evidence["attempts"][0]["parent_id"] == evidence["delegations"][0]["tool_use_id"]
        assert evidence["comparison"]["top_genes"][:5] == reference[case_id]["top_genes"]
    assert len(session_ids) == 2


def test_paired_prompts_only_add_the_prior_and_preserve_sampling(runner):
    case = runner.load_cases(runner.DEFAULT_CASES)[0]
    assert runner.cell_cap(case, 1000, True) == 452
    assert runner.cell_cap(case, 1000, False) == 1000
    base = runner.make_prompt(case, "baseline", 452, "delegate")
    guided = runner.make_prompt(case, "prior", 452, "delegate")
    assert guided == base + "\n\nBiological prior to evaluate: " + case["prior"]
    assert case["prior"] not in base and "452 total" in base
    assert "Biologist" not in runner.make_prompt(case, "baseline", 452, "natural")
    for counts in ({}, {"target": 1, "background": 30}, {"target": 50000, "background": 22}):
        with pytest.raises(ValueError):
            runner.cell_cap({**case, "available_cells": counts}, 1000, True)


@pytest.mark.asyncio
async def test_production_sdk_options_keep_routing_available_and_confine_scope(runner):
    from scripts.biologist_eval.sdk_session import ExpressionSession, TOOLS, restrict_expression_tools
    session = ExpressionSession(organism="zebrafish", confirm_design_plan=False, clarify_at_start=False,
                                enable_sdk_hooks=False, verbose=False)
    session.session_budget_usd = 2.0
    options = session._build_options("Zebrahub expression comparison")
    assert set(options.agents) == {"biologist-agent"}
    assert set(options.mcp_servers) == {"discovery", "synthesis"}
    assert set(options.agents["biologist-agent"].tools) == TOOLS
    assert "mcp__discovery__zebrahub_de_genes" in options.allowed_tools
    assert options.max_budget_usd == 2
    assert any(restrict_expression_tools in matcher.hooks for matcher in options.hooks["PreToolUse"])
    for name, args, allowed in [
        ("Agent", {"subagent_type": "biologist-agent"}, True),
        ("Task", {"subagent_type": "general-purpose"}, False),
        ("mcp__discovery__zebrahub_list_celltypes", {}, True),
        ("mcp__discovery__extract_genomic_sequences", {}, False),
        ("Bash", {}, False),
    ]:
        verdict = await restrict_expression_tools({"tool_name": name, "tool_input": args}, None, None)
        if allowed:
            assert verdict == {}
        else:
            assert verdict["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_stream_exception_keeps_delegation_evidence_and_public_reports(runner, monkeypatch):
    from scripts.biologist_eval.sdk_session import ExpressionSession, run_session

    async def broken_stream(self, prompt):
        self._result.tool_calls.extend([
            {"tool_name": "Agent", "tool_use_id": "child", "tool_input": {"subagent_type": "biologist-agent"},
             "tool_output": {"content": [{"type": "text", "text": "[Subagent hand-back] The report follows:\n"
                             "  Heart compared with myotome.\nagentId: child\n<usage>12</usage>"}]}},
            {"tool_name": "mcp__discovery__zebrahub_de_genes", "agent_id": "child",
             "agent_role": "biologist", "tool_use_id": "de", "tool_input": {}},
        ])
        self._result.metadata.update(session_id="sdk-123", total_cost_usd=0.11,
                                     run_config={"cli_version": "test-cli", "extra": "unused"})
        self._final_text = "The Biologist started the comparison."
        raise RuntimeError("transport closed") from OSError("peer disconnected")

    monkeypatch.setattr(ExpressionSession, "run_once", broken_stream)
    case = runner.load_cases(runner.DEFAULT_CASES)[0]
    settings = dict(model="test", effort="low", session_budget_usd=2, max_cells=452, routing="delegate")
    record = run_session(case, "baseline", "Compare expression.", settings)
    assert record["status"] == "error" and record["sdk_success"] is False
    assert record["sdk_status"] == "exception"
    assert "RuntimeError: transport closed" in record["error"] and "OSError: peer disconnected" in record["error"]
    assert record["assessment"]["delegations"][0]["tool_use_id"] == "child"
    assert record["assessment"]["attempts"][0]["outcome"] == "pending"
    assert record["biologist_response"] == "Heart compared with myotome."
    assert record["final_response"] == "The Biologist started the comparison."
    assert record["sdk_session_id"] == "sdk-123" and record["cost_usd"] == 0.11
    assert record["run_config"] == {"cli_version": "test-cli"}
