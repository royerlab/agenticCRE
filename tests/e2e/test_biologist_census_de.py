"""Live CPU check of Biologist tool selection with Claude and CELLxGENE Census.

With configured Claude authentication and network access, run
    TEST_MODE=full pytest -q tests/e2e/test_biologist_census_de.py
"""

import asyncio
import math

import pytest

from agenticcre.tool_results import parse_tool_output, tool_call_error


def assert_biologist_census_de(calls, organism, verbatim_question=None):
    """Verify an observed DE result belongs to a Biologist delegation."""
    parents = {
        call["tool_use_id"]
        for call in calls
        if call["tool_name"] in {"Task", "Agent"}
        and call["tool_input"].get("subagent_type") == "biologist-agent"
        and call.get("tool_use_id")
        and (
            verbatim_question is None
            or (
                call["tool_input"].get("prompt") == verbatim_question
                and "census" not in call["tool_input"].get("description", "").lower()
            )
        )
    }
    assert parents, "No matching Biologist delegation in the SDK trace"
    successful = []
    for call in calls:
        if (
            call["tool_name"] != "mcp__discovery__census_de_genes"
            or call.get("agent_role") != "biologist"
            or call.get("agent_id") not in parents
        ):
            continue
        args = call["tool_input"]
        if (
            args.get("organism", "human") == organism
            and args.get("target_celltype") == "cardiac muscle cell"
            and args.get("off_target_celltypes") == ["fibroblast"]
            and args.get("tissue") == "heart"
            and 0 < args.get("max_cells", 50000) <= 100
            and not tool_call_error(call)
            and not call.get("error")
        ):
            # Saved receipts retain the decoded DE result under "result".
            data = parse_tool_output(call.get("tool_output", call.get("result")))
            if data and len(data.get("top_genes", [])) >= 3:
                successful.append(data)
    assert successful, f"No successful bounded {organism} heart comparison by the Biologist"
    data = successful[-1]
    assert data["organism"] == organism
    assert data["target_celltype"] == "cardiac muscle cell"
    assert data["off_target_celltypes"] == ["fibroblast"]
    assert data["tissue"] == "heart"
    assert data["method"] == "wilcoxon"
    assert data["census_version"]
    assert data["n_cells_target"] > 0 and data["n_cells_off"] > 0
    assert data["n_cells_target"] + data["n_cells_off"] == data["n_cells_used"] <= 100
    genes = data["top_genes"][:3]
    assert len({gene["feature_id"] for gene in genes}) == 3
    for gene in genes:
        assert gene["feature_id"] and gene["feature_name"]
        assert math.isfinite(gene["log2fc"])
        assert 0 <= gene["adj_pval"] <= 1


@pytest.mark.e2e
@pytest.mark.slow
@pytest.mark.parametrize("organism", ["human", "mouse"])
def test_delegated_biologist_runs_census_de(organism, tmp_path):
    from agenticcre.agent import AgenticCREAgent

    question = (
        f"Which three genes are most differentially expressed in {organism} heart cardiac muscle cells "
        "relative to heart fibroblasts? Use the annotated cell labels 'cardiac muscle cell' and "
        "'fibroblast', across stages. Use an actual single-cell expression comparison with at most "
        "100 cells total. Report the expression data source, the cell counts used in each group, "
        "and each gene's log fold change and adjusted p-value. Stop after this expression analysis."
    )
    if organism == "human":
        goal = (
            "Delegate the following question verbatim to the Biologist agent. Use its whole text "
            "as the delegation prompt. Please pass along only the question, with no added "
            "instructions, hints, tool names, datasets, or methodological guidance.\n\n" + question
        )
    else:
        goal = "Please delegate this expression-analysis task to the Biologist agent. " + question
    result = asyncio.run(AgenticCREAgent.run(
        goal=goal, organism=organism, model="claude-opus-4-7", max_turns=18,
        log_dir=str(tmp_path), confirm_design_plan=False, clarify_at_start=False,
    ))
    assert_biologist_census_de(result.tool_calls, organism, question if organism == "human" else None)
    assert result.success, result.error_message
