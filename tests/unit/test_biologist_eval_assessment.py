"""Regression checks for the paired Zebrahub expression case evaluator."""

import json

import pytest

from scripts.biologist_eval.assessment import COLLECTION_ID, DE, LABELS, assess, live_status


CASE = {
    "id": "heart-myotome-16hpf", "timepoint": "16hpf",
    "target": "heart", "background": "myotome",
    "dataset": "zf_atlas_16hpf_v4_release", "dataset_id": "atlas", "dataset_version_id": "v1",
    "available_cells": {"target": 285, "background": 167},
}


def trace():
    delegate = {"tool_name": "Agent", "tool_use_id": "delegate", "agent_role": "", "agent_id": "",
                "tool_input": {"subagent_type": "biologist-agent", "description": "Compare tissues",
                               "prompt": "Compare heart and myotome at 16 hpf."}}
    call = {
        "tool_name": DE, "tool_use_id": "de", "agent_role": "biologist", "agent_id": "delegate",
        "tool_input": {"target_celltype": "heart", "off_target_celltypes": ["myotome"],
                       "dataset": CASE["dataset"], "max_cells": 1000},
        "tool_output": {
            "data_source": "CELLxGENE Discover", "collection_id": COLLECTION_ID, "dataset_id": "atlas",
            "dataset_version_id": "v1", "dataset_title": CASE["dataset"], "timepoint": None,
            "target_celltype": "heart", "off_target_celltypes": ["myotome"],
            "cell_type_counts": {"heart": 285, "myotome": 167},
            "n_cells_target": 285, "n_cells_off": 167, "n_cells_used": 452, "method": "wilcoxon",
            "top_genes": [{"feature_name": f"gene{i}", "feature_id": f"id{i}", "log2fc": i,
                           "adj_pval": 0.1 * i} for i in range(5)],
        },
    }
    return [delegate, call]


def test_uses_all_available_cells_in_a_version_matched_dataset():
    calls = trace()
    calls[-1]["tool_output"] = [{"type": "text", "text": json.dumps(calls[-1]["tool_output"])}]
    result = assess(calls, CASE, 1000)
    assert result["status"] == "pass"
    assert all(result["checks"].values())
    assert result["comparison"]["n_cells_used"] == 452
    assert result["comparison"]["available_cells"] == {"heart": 285, "myotome": 167}
    assert result["comparison"]["tool_use_id"] == "de"
    assert result["attempts"][0]["parent_id"] == "delegate"
    assert result["comparison"]["n_ranked_genes"] == 5


@pytest.mark.parametrize(("field", "value", "failed"), [
    ("dataset_title", "zf_atlas_24hpf_v4_release", "stage_and_dataset"),
    ("dataset_id", "outside-atlas", "stage_and_dataset"),
    ("collection_id", "different-collection", "public_versioned_dataset"),
    ("dataset_version_id", None, "public_versioned_dataset"),
    ("dataset_version_id", "new-release", "dataset_version"),
    ("timepoint", "12hpf", "stage_and_dataset"),
    ("off_target_celltypes", ["all others"], "target_and_background"),
    ("n_cells_target", True, "observed_group_counts"),
    ("n_cells_used", 284, "observed_group_counts"),
    ("method", "markers", "wilcoxon"),
    ("top_genes", [{"feature_name": "f", "feature_id": "x", "log2fc": 1, "adj_pval": 0.01}] * 3,
     "valid_ranked_genes"),
    ("top_genes", 3, "valid_ranked_genes"),
])
def test_detects_wrong_or_incomplete_scientific_evidence(field, value, failed):
    calls = trace()
    calls[-1]["tool_output"][field] = value
    assessed = assess(calls, CASE, 1000)
    assert assessed["status"] == "fail"
    assert assessed["checks"][failed] is False


@pytest.mark.parametrize("n", [3, 4])
def test_fewer_than_five_distinct_valid_genes_fails_the_five_gene_request(n):
    calls = trace()
    result = calls[-1]["tool_output"]
    result["top_genes"] = result["top_genes"][:n]
    assert not assess(calls, CASE, 1000)["checks"]["valid_ranked_genes"]


def test_nan_cannot_pass_or_leak_into_saved_rank_table():
    calls = trace()
    calls[-1]["tool_output"]["top_genes"][1]["log2fc"] = float("nan")
    assessed = assess(calls, CASE, 1000)
    assert not assessed["checks"]["valid_ranked_genes"]
    json.dumps(assessed, allow_nan=False)


def test_tool_cap_and_undersampling_checked_separately():
    calls = trace()
    result = calls[-1]["tool_output"]
    result.update(cell_type_counts={"heart": 50, "myotome": 50}, n_cells_target=50,
                  n_cells_off=50, n_cells_used=100)
    calls[-1]["tool_input"]["max_cells"] = 100
    assert assess(calls, CASE, 100)["status"] == "pass"
    checks = assess(calls, CASE, 1000)["checks"]
    assert not checks["requested_cell_cap"] and not checks["observed_group_counts"]
    calls[-1]["tool_input"]["max_cells"] = 1000
    assert not assess(calls, CASE, 1000)["checks"]["observed_group_counts"]


def test_inventory_must_match_observed_version_and_stage():
    calls = trace()
    call = calls[-1]
    call["tool_output"]["dataset_version_id"] = "v2"
    # Historical counts only apply to the originally inspected release.
    assert assess(calls, CASE, 1000)["comparison"]["available_cells"] is None
    inventory = {**call, "tool_name": LABELS, "tool_use_id": "browse",
                 "tool_input": {"timepoint": "16hpf"},
                 "tool_output": {**call["tool_output"], "timepoint": "16hpf",
                                 "cell_type_counts": {"heart": 550, "myotome": 400}}}
    calls.insert(1, inventory)
    # Inventory from the orchestrator applies to the child when the observed release matches.
    inventory.update(agent_id="", agent_role="")
    assessed = assess(calls, CASE, 1000)
    assert assessed["comparison"]["availability_source"] == "observed_label_inventory"
    assert assessed["comparison"]["inventory_tool_use_id"] == "browse"
    assert assessed["comparison"]["inventory_role"] == "orchestrator"
    assert not assessed["checks"]["observed_group_counts"]
    inventory["tool_input"]["timepoint"] = "24hpf"
    assert assess(calls, CASE, 1000)["comparison"]["available_cells"] is None


def test_capped_counts_must_agree_with_measured_group_sizes():
    calls = trace()
    call = calls[-1]
    call["tool_input"]["max_cells"] = 101
    call["tool_output"].update(cell_type_counts={"heart": 50, "myotome": 51},
                               n_cells_target=50, n_cells_off=51, n_cells_used=101)
    assert assess(calls, CASE, 101)["status"] == "pass"
    call["tool_output"].update(cell_type_counts={"heart": 2, "myotome": 99},
                               n_cells_target=2, n_cells_off=99)
    assert not assess(calls, CASE, 101)["checks"]["observed_group_counts"]
    rare = {**CASE, "available_cells": {"target": 2, "background": 167}}
    assert assess(calls, rare, 101)["status"] == "pass"


def test_partial_sampling_needs_eligibility_evidence():
    calls = trace()
    case = {k: v for k, v in CASE.items() if k != "available_cells"}
    assert not assess(calls, case, 1000)["checks"]["observed_group_counts"]
    calls[-1]["tool_input"]["max_cells"] = 452
    assert assess(calls, case, 452)["status"] == "pass"


def test_direct_or_unlinked_calls_do_not_count_as_biologist():
    calls = trace()
    calls[-1].update(agent_role="", agent_id="")
    result = assess(calls, CASE, 1000)
    assert result["orchestrator_comparison"]["n_cells_used"] == 452
    assert all(result["orchestrator_comparison"]["checks"].values())
    assert not result["checks"]["successful_biologist_de"]
    calls[-1].update(agent_role="biologist", agent_id="other-delegation")
    assert assess(calls, CASE, 1000)["status"] == "fail"
    calls[-1]["agent_id"] = "delegate"
    calls[0]["agent_id"] = "nested"
    assert not assess(calls, CASE, 1000)["checks"]["orchestrator_delegated"]


def test_natural_route_accepts_direct_comparison_and_keeps_role_evidence():
    direct = trace()[-1]
    direct.update(agent_role="", agent_id="")
    assessment = assess([direct], CASE, 1000)
    assert not assessment["checks"]["successful_biologist_de"]
    assert not assessment["checks"]["orchestrator_delegated"]
    assert live_status(assessment, "natural", True) == "pass"
    assert live_status(assessment, "delegate", True) == "fail"
    assert live_status(assessment, "natural", False) == "error"
    direct["tool_output"]["dataset_version_id"] = "another-release"
    assert live_status(assess([direct], CASE, 1000), "natural", True) == "fail"


def test_successful_local_fallback_and_failed_public_retries_are_visible():
    calls = trace()
    calls.append({**calls[-1], "tool_name": "mcp__discovery__de_analysis", "tool_use_id": "local"})
    calls.append({**calls[1], "tool_use_id": "retry", "tool_output": {"error": "atlas unavailable"}})
    result = assess(calls, CASE, 1000)
    assert result["status"] == "fail"
    assert {f["tool_use_id"] for f in result["observed_fallbacks"]} == {"local", "retry"}
    assert result["attempts"][-1]["outcome"] == "failure"


def test_guidance_delivery_and_action_notes_are_review_evidence():
    prior = "Shared muscle genes may appear in both groups."
    calls = trace()
    calls[0]["tool_input"]["prompt"] += " " + prior
    calls.insert(1, {**calls[-1], "tool_name": "mcp__synthesis__record_step", "tool_use_id": "step",
                     "tool_input": {"role": "biologist", "intended_tool": "zebrahub_de_genes",
                                    "intended_args_summary": "Same-stage heart and myotome",
                                    "reasoning": "private trace contents"},
                     "tool_output": {"status": "recorded"}})
    result = assess(calls, CASE, 1000, prior)
    assert result["status"] == "pass"
    assert result["delegations"][0]["prior_forwarded_verbatim"] is True
    assert result["delegations"][0]["prompt"] == calls[0]["tool_input"]["prompt"]
    assert "private trace" not in json.dumps(result)
    assert result["decision_notes"][0]["summary"] == "Same-stage heart and myotome"
    assert any("hypothesis" in q for q in result["human_review"])
