"""Retrieval observations must follow the public data, counts and actual caller."""
import json
from pathlib import Path

import pytest

from scripts.biologist_eval.retrieval_evidence import DISCOVERY, MAMMALIAN_BROWSE, retrieval_observations
from agenticcre.sdk.tools.zebrahub_tools import COLLECTION_ID


RECEIPTS = Path(__file__).resolve().parents[2] / "docs/validation"


def census_de():
    case = json.loads((RECEIPTS / "biologist-census-de-2026-11-21.json").read_text())["runs"][0]
    return case["selected_calls"]


def observe(name, args, data):
    call = {"tool_name": name, "tool_use_id": "lookup", "tool_input": args,
            "tool_output": {"content": [{"type": "text", "text": json.dumps(data)}]}}
    return retrieval_observations([call])[0]


def test_published_sdk_routes_preserve_caller_and_observed_contrast():
    runs = json.loads((RECEIPTS / "biologist-census-de-2026-11-21.json").read_text())["runs"]
    for run in runs:
        row, = retrieval_observations(run["selected_calls"])
        assert row["kind"] == "de" and row["source"] == "census"
        assert row["species"] == run["organism"] and row["role"] == run["de_caller"]
        assert row["n_target"] + row["n_background"] == row["n_total"] == 100
        assert row["counts"] == {"cardiac muscle cell": 50, "fibroblast": 50}
        assert row["tissue"] == "heart" and row["version"] == "2025-11-08"
        assert row["stage_scope"] == "unrestricted"
        assert len(row["genes"]) == 3
        assert row["genes"][0]["feature_name"] == run["selected_calls"][-1]["result"]["top_genes"][0]["feature_name"]
    handoff = json.loads((RECEIPTS / "biologist-zebrahub-handoff-2026-11-24.json").read_text())
    row, = retrieval_observations(handoff["continuous_session"]["calls"])
    assert (row["source"], row["species"], row["stage"], row["role"]) == ("zebrahub", "zebrafish", "16hpf", "biologist")
    assert row["collection_id"] == COLLECTION_ID
    assert row["genes"][0]["feature_name"] == "tdgf1"


@pytest.mark.parametrize("changes", [
    {"organism": "mouse"}, {"data_source": "an unrelated database"}, {"census_version": "stable"},
    {"off_target_celltypes": ["neuron"]}, {"n_cells_used": 200},
    {"cell_type_counts": {"cardiac muscle cell": 100}}, {"n_cells_off": 0},
    {"top_genes": [{"feature_id": "A", "feature_name": "A", "log2fc": 1, "adj_pval": float("nan")}]},
])
def test_incoherent_de_is_not_retrieval(changes):
    calls = census_de()
    calls[-1]["result"].update(changes)
    row, = retrieval_observations(calls)
    assert row["kind"] == "error" and row["error_type"] == "unusable_result"


def test_prioritizes_outer_error_and_verifies_delegation_parent():
    calls = census_de()
    calls[-1]["agent_id"] = "missing-parent"
    assert retrieval_observations(calls)[0]["role"] == "unverified"
    calls[-1]["tool_output"] = {"isError": True, "content": [{"text": json.dumps(calls[-1]["result"])}]}
    row, = retrieval_observations(calls)
    assert row["kind"] == "error" and "counts" not in row
    assert row["requested"]["tissue"] == "heart"


def test_versioned_empty_sample_is_distinct_from_failed_access():
    calls = census_de()
    calls[-1]["result"].update(n_cells_used=0, n_cells_target=0, n_cells_off=0, top_genes=[])
    row, = retrieval_observations(calls)
    assert row["kind"] == "error" and row["error_type"] == "insufficient_sample"
    assert row["version"] == "2025-11-08" and not row.get("complete_inventory")


def test_census_equivalent_tools_report_tissue_coverage():
    args = {"organism": "human", "tissue": "heart"}
    data = {"mode": "celltypes_in_tissue", "organism": "human", "tissue": "heart",
            "tissue_recognised": True, "n_distinct_celltypes": 2, "census_version": "2025-11-08"}
    labels = [{"cell_type": "cardiac muscle cell", "n_cells": 12}, {"cell_type": "fibroblast", "n_cells": 19}]
    row = observe(DISCOVERY + "census_browse", args, {**data, "top_celltypes": labels})
    alternate = observe(MAMMALIAN_BROWSE, args, {**data, "source": "census", "model": "census", "celltypes": labels})
    assert row["counts"] == alternate["counts"] == {"cardiac muscle cell": 12, "fibroblast": 19}
    assert row["complete_inventory"] and alternate["complete_inventory"]
    assert row["tissue_column"] == "tissue_general"
    fine = observe(DISCOVERY + "census_browse", {**args, "use_tissue_general": False}, {**data, "top_celltypes": labels})
    assert fine["tissue_column"] == "tissue"
    contradictory = observe(DISCOVERY + "census_browse", args,
                            {**data, "top_celltypes": labels, "coverage_summary": {"tissue_scope": "tissue"}})
    assert contradictory["kind"] == "error"
    for changes in ({"top_celltypes": labels[:1]}, {"tissue_recognised": False}, {"contains": "cardiac"}):
        incomplete = observe(DISCOVERY + "census_browse", args, {**data, "top_celltypes": labels, **changes})
        assert not incomplete["complete_inventory"]
    tracks = observe(MAMMALIAN_BROWSE, args, {**data, "source": "decima", "model": "decima", "celltypes": labels})
    assert tracks["kind"] == "error"


def test_single_label_inventory_has_no_coverage_of_other_labels():
    query = dict(tissue="heart", organism="human", cell_type="fibroblast")
    row = observe(DISCOVERY+"census_browse", query, {**query, "mode": "joint", "census_version": "2025-11-08", "n_cells": 21})
    assert row["counts"] == {"fibroblast": 21} and row["complete_inventory"] is False


def test_zebrahub_scopes_stage_and_inventory_to_the_observed_release():
    title = "zf_atlas_16hpf_v4_release"
    data = {"data_source": "CELLxGENE Discover", "collection_id": COLLECTION_ID,
            "dataset_title": title, "dataset_id": "a", "dataset_version_id": "v",
            "timepoint": None, "celltypes": ["heart"], "cell_type_counts": {"heart": 285}}
    row = observe(DISCOVERY+"zebrahub_list_celltypes", {"dataset": title}, data)
    assert row["stage"] == "16hpf" and row["complete_inventory"] and row["counts"] == {"heart": 285}
    for changes in ({"timepoint": "14hpf"}, {"collection_id": "different-atlas"}, {"celltypes": ["brain"]}):
        row = observe(DISCOVERY+"zebrahub_list_celltypes", {"dataset": title}, {**data, **changes})
        assert row["kind"] == "error"


def test_new_sources_need_explicit_adapter_and_pending_results_do_not_count():
    call = {"tool_name": "mcp__new_atlas__inventory", "tool_use_id": "new",
            "tool_output": {"source": "trusted-atlas", "counts": {"heart": 1}}}
    assert retrieval_observations([call]) == []
    registered = {call["tool_name"]: lambda args, data: {"kind": "inventory", "counts": data["counts"]}}
    row, = retrieval_observations([call], adapters=registered)
    assert row["tool_use_id"] == "new" and row["counts"] == {"heart": 1}
    assert not retrieval_observations([dict(call, tool_output=None)], adapters=registered)
