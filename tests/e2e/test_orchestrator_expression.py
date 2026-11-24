"""Live expression comparisons. Run with TEST_MODE=full and Claude authentication."""

import asyncio
import json
import math
from importlib.metadata import version

import pytest

from agenticcre.tool_results import parse_tool_output, tool_call_error


@pytest.mark.e2e
@pytest.mark.slow
@pytest.mark.parametrize("organism", ["human", "mouse", "zebrafish"])
def test_orchestrator_expression(organism, tmp_path, monkeypatch):
    from agenticcre.agent import AgenticCREAgent

    if organism == "zebrafish":
        target, reference = "heart", "myotome"
        tool = "mcp__discovery__zebrahub_de_genes"
        browse = {
            "mcp__discovery__zebrahub_list_celltypes",
            "mcp__discovery__zebrahub_list_datasets",
        }
        context = "in the 16hpf Zebrahub atlas"
    else:
        target, reference = "cardiac muscle cell", "fibroblast"
        tool = "mcp__discovery__census_de_genes"
        browse = {"mcp__discovery__census_browse", "mcp__mammalian__mammalian_list_celltypes"}
        context = "in heart tissue across stages"

    goal = (
        f"Compare single-cell gene expression in {organism} {context}, "
        f"using annotated groups '{target}' (target) and '{reference}' (reference). "
        "Use at most 100 cells total. Perform only differential expression. Report the "
        "data source, group counts, and three genes with log fold change and adjusted p-value."
    )
    build_options = AgenticCREAgent._build_options
    configuration = {}

    def inspect_options(agent, *args, **kwargs):
        options = build_options(agent, *args, **kwargs)
        assert options.agents == {}
        assert options.tools == ["ToolSearch"]
        assert not {"Agent", "Task"}.intersection(options.allowed_tools)
        configuration.update(
            registered_agents=list(options.agents), builtin_tools=options.tools
        )
        return options

    monkeypatch.setattr(AgenticCREAgent, "_build_options", inspect_options)
    result = asyncio.run(
        AgenticCREAgent.run(
            goal=goal,
            organism=organism,
            model="claude-opus-4-7",
            max_turns=18,
            log_dir=str(tmp_path),
            confirm_design_plan=False,
            clarify_at_start=False,
            execution_profile="tool-only",
            use_harness=False,
        )
    )
    assert result.success, result.error_message
    assert configuration
    calls = result.tool_calls
    assert all(call["agent_role"] == call["agent_id"] == "" for call in calls)
    assert {call["tool_name"] for call in calls} <= {"ToolSearch", tool} | browse
    comparisons = [
        call for call in calls if call["tool_name"] == tool and not tool_call_error(call)
    ]
    assert comparisons
    call = comparisons[-1]
    assert 0 < call["tool_input"]["max_cells"] <= 100
    data = parse_tool_output(call["tool_output"])
    assert data and not data.get("error")
    assert data["target_celltype"] == target
    assert data["off_target_celltypes"] == [reference]
    assert data["cell_type_counts"] == {
        target: data["n_cells_target"],
        reference: data["n_cells_off"],
    }
    assert data["method"] == "wilcoxon"
    if organism == "zebrafish":
        assert data["data_source"] == "CELLxGENE Discover"
        assert data["timepoint"] == "16hpf" and data["dataset_id"]
    else:
        assert data["organism"] == organism
        assert data["data_source"] == "CELLxGENE Census"
        assert data["tissue"] == "heart" and data["census_version"]
    assert data["n_cells_target"] > 0 and data["n_cells_off"] > 0
    assert data["n_cells_target"] + data["n_cells_off"] == data["n_cells_used"] <= 100
    genes = data["top_genes"][:3]
    assert len({g["feature_name"] for g in genes if g["feature_name"]}) == 3
    for gene in genes:
        assert math.isfinite(gene["log2fc"])
        assert 0 <= gene["adj_pval"] <= 1
    receipt = dict(
        session_id=result.metadata["session_id"],
        organism=organism,
        goal=goal,
        use_harness=False,
        execution_profile="tool-only",
        **configuration,
        model="claude-opus-4-7",
        versions={
            name: version(name)
            for name in ("claude-agent-sdk", "mcp", "cellxgene-census", "scanpy")
        },
        tools=[c["tool_name"] for c in calls],
        tool_input=call["tool_input"],
        tool_use_id=call["tool_use_id"],
        agent_role=call["agent_role"],
        agent_id=call["agent_id"],
        result={**data, "top_genes": genes},
    )
    (tmp_path / f"{organism}.json").write_text(json.dumps(receipt, indent=2) + "\n")
