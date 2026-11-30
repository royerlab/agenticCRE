import json
from pathlib import Path

import pytest


@pytest.fixture
def runtime(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]))
    from scripts.biologist_eval import retrieval_live
    return retrieval_live


@pytest.mark.asyncio
async def test_retrieval_offers_both_atlases_delegation_and_track_names_for_navigation(runtime):
    session = runtime.RetrievalSession(organism="mouse", model="example-model", verbose=False,
                                       enable_sdk_hooks=False)
    session.session_budget_usd = 0.75
    options = session._build_options("Compare public atlas RNA data.")
    assert options.model == "example-model" and options.max_budget_usd == 0.75
    assert set(options.agents) == {"biologist-agent"}
    assert set(options.mcp_servers) == {"discovery", "mammalian", "synthesis"}
    assert set(options.agents["biologist-agent"].tools) == runtime.TOOLS
    assert set(options.allowed_tools) == runtime.TOOLS | runtime.DELEGATES
    assert "AskUserQuestion" in options.tools
    for name, args, allowed in [
        ("mcp__discovery__atlas_search", {}, True),
        ("mcp__discovery__zebrahub_de_genes", {}, True),
        ("mcp__discovery__census_de_genes", {}, True),
        ("mcp__mammalian__mammalian_list_celltypes", {}, True),
        ("mcp__mammalian__mammalian_list_celltypes", {"model": "cellxgene-census"}, True),
        ("mcp__mammalian__mammalian_list_celltypes", {"model": "borzoi"}, True),
        ("Agent", {"subagent_type": "biologist-agent"}, True),
        ("Agent", {"subagent_type": "general-purpose"}, False),
        ("mcp__mammalian__mammalian_predict", {}, False),
        ("mcp__discovery__extract_promoters", {}, False),
        ("Bash", {}, False),
    ]:
        response = await runtime.restrict_retrieval_tools({"tool_name": name, "tool_input": args}, None, None)
        if allowed:
            assert response == {}
        else:
            assert response["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_export_keeps_observed_cell_evidence_and_explicit_mcp_failures(runtime):
    from scripts.biologist_eval.retrieval_evidence import retrieval_observations

    data = {"mode": "joint", "cell_type": "fibroblast", "n_cells": 144,
            "organism": "human", "tissue": "heart", "census_version": "v1",
            "raw_matrix": [[3, 2]], "atlas_path": "/private/location"}
    private = "confidential diagnostic"
    calls = [
        {"tool_name": "Agent", "tool_use_id": "T", "tool_input": {"subagent_type": "biologist-agent"}},
        {"tool_name": "mcp__discovery__census_browse", "agent_role": "biologist", "agent_id": "T",
         "tool_use_id": "B", "tool_input": {"tissue": "heart", "cell_type": "fibroblast"},
         "reasoning": private, "tool_output": {"content": [{"type": "text", "text": json.dumps(data)}]}},
        {"tool_name": "mcp__discovery__census_browse", "tool_use_id": "E", "tool_input": {},
         "tool_output": {"isError": True, "content": [{"type": "text", "text": "Provider unavailable"}]}},
        {"tool_name": "AskUserQuestion", "tool_use_id": "Q", "tool_input": {
            "questions": [{"question": "Which tissue?"}]}},
        {"tool_name": "mcp__synthesis__record_step", "tool_input": {"reasoning": private}},
    ]
    records = runtime.public_calls(calls)
    assert [r["tool_use_id"] for r in records] == ["T", "B", "E", "Q"]
    assert records[-1]["tool_input"] == {"questions": ["Which tissue?"]}
    assert records[2]["is_error"] is True
    assert records[2]["tool_output"]["error"] == "Provider unavailable"
    assert private not in repr(records) and "/private/location" not in repr(records)
    assert "raw_matrix" not in repr(records)
    inventory, failed = retrieval_observations(records)
    assert inventory["kind"] == "inventory" and inventory["counts"] == {"fibroblast": 144}
    assert inventory["role"] == "biologist" and inventory["parent_id"] == "T"
    assert failed["kind"] == "error"


@pytest.mark.parametrize("terminal, expected", [
    ({"is_error": False, "subtype": "success"}, True),
    ({"is_error": True, "subtype": "error_max_budget_usd"}, False),
    ({}, False),
])
def test_sdk_completion_is_separate_from_design_status(runtime, monkeypatch, terminal, expected):
    async def finished(self, prompt):
        assert self.model == "chosen-model" and self.role_agent_model == self.model
        assert self.organism == "mouse" and self.headless_auto_answer is False
        self._result.success = False
        self._result.status = "failed"
        self._result.error_message = "Data source unavailable"
        self._result.metadata.update(sdk_result=terminal, session_id="trial")
        self._final_text = "The data source was unavailable."
        return self._result

    monkeypatch.setattr(runtime.RetrievalSession, "run_once", finished)
    record = runtime.run_retrieval_session(organism="mouse", prompt="Retrieve cells.",
                                           model="chosen-model", effort="low")
    assert record["sdk_success"] is expected
    assert record["agent_status"] == "failed" and record["sdk_session_id"] == "trial"
    assert record["final_response"] == "The data source was unavailable."
    assert (record["error"] is None) == expected


def test_export_preserves_invalid_measurements_for_grading(runtime):
    calls = [{"tool_name": "mcp__discovery__zebrahub_de_genes", "tool_use_id": "X", "tool_output": {
        "top_genes": [{"feature_name": "g", "log2fc": float("nan")}, ["malformed", "row"]],
        "cell_type_counts": {"heart": 30, "myotome": "unknown"}
    }}]
    exported = runtime.public_calls(calls)[0]["tool_output"]
    assert exported["cell_type_counts"] == {"heart": 30, "myotome": None}
    assert exported["top_genes"] == [{"feature_name": "g", "log2fc": None}, None]
    json.dumps(exported, allow_nan=False)
