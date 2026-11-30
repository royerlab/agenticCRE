import copy
import importlib.util
from pathlib import Path

import pytest


script = Path(__file__).resolve().parents[2] / "scripts/biologist_eval/review.py"
spec = importlib.util.spec_from_file_location("biologist_review", script)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


def record(arm):
    comparison = {
        "tool_use_id": "de-1", "dataset_version_id": "version-1",
        "target_celltype": "heart", "off_target_celltypes": ["myotome"],
        "n_cells_target": 285, "n_cells_off": 167, "method": "wilcoxon",
        "requested_max_cells": 1000,
        "inventory_tool_use_id": "labels-3", "inventory_role": "biologist",
        "top_genes": [{"feature_id": "g1", "feature_name": "myl7", "log2fc": 3.5, "adj_pval": .001}],
    }
    return {
        "arm": arm, "case": {"id": "heart", "target": "heart", "background": "myotome",
                            "timepoint": "16hpf", "dataset_version_id": "version-1",
                            "prior": "Hypothesis", "reference": "https://example.org/paper"},
        "routing": "natural", "model": "model", "max_cells": 1000, "status": "pass",
        "effort": "medium", "session_budget_usd": 2,
        "run_config": {"model": "model", "role_agent_model": "model", "effort": "medium",
                       "cli_version": "1.2", "thinking": {"type": "adaptive"}},
        "assessment": {"comparison": comparison, "attempts": [{"role": "biologist", "outcome": "success"}],
                       "delegations": [{"prior_forwarded_verbatim": True, "tool_use_id": "delegate-2",
                                        "prompt": "Compare the evidence; strong interpretation."}],
                       "checks": {"stage_and_dataset": True}, "decision_notes": [{"summary": "Check groups."}]},
        "final_response": "The public analysis found a difference.",
        "biologist_response": "I interpreted the stage-specific contrast.",
    }


def test_paired_review_preserves_trace_evidence_and_public_interpretation(tmp_path):
    base, prior = record("baseline"), record("prior")
    prior["final_response"] = "The unexpected marker complicates the hypothesis."
    report = review.write_review([base, prior], tmp_path).read_text()
    for text in ("same pinned dataset", "retained gene", "285 cells", "167 cells", "myl7", "3.5", "0.001",
                 "version-1", "Biological source", "verbatim", "Check groups.", "unexpected marker",
                 "independent specimens", "Reviewer judgment", "delegate-2", "strong interpretation",
                 "stronger claim", "labels-3", "matching configuration"):
        assert text in report


def test_pair_requires_matching_requested_effort_budget_and_recorded_sdk_settings(tmp_path):
    base, prior = record("baseline"), record("prior")
    prior["effort"] = "high"
    prior["session_budget_usd"] = 3
    prior["run_config"]["effort"] = "high"
    report = review.write_review([base, prior], tmp_path).read_text()
    assert "requested effort, session budget" in report
    assert "SDK run configuration differs or is missing for effort" in report
    assert "SDK recorded effort high" in report
    del prior["run_config"]
    assert "SDK run configuration was unavailable" in review.write_review([base, prior], tmp_path).read_text()


def test_direct_natural_route_identifies_observed_caller(tmp_path):
    record_direct = record("baseline")
    assessment = record_direct["assessment"]
    assessment["orchestrator_comparison"] = assessment.pop("comparison")
    assessment["orchestrator_comparison"]["checks"] = {"stage_and_dataset": True}
    assessment.update(attempts=[{"role": "orchestrator", "outcome": "success"}], delegations=[])
    report = review.write_review([record_direct], tmp_path).read_text()
    assert "the orchestrator performed the comparison directly" in report
    assert "no delegated Biologist DE evidence" in report


def test_same_unpinned_release_and_mixed_natural_route(tmp_path):
    arms = [record(name) for name in ("baseline", "prior")]
    for arm in arms:
        arm["assessment"]["comparison"]["dataset_version_id"] = "other-release"
    report = review.write_review(arms, tmp_path).read_text()
    assert "same returned dataset version" in report
    assert "same pinned dataset" not in report
    assessment = arms[0]["assessment"]
    direct = copy.deepcopy(assessment["comparison"])
    direct.update(checks={"stage_and_dataset": True}, dataset_version_id="version-1")
    assessment.update(status="fail", checks={"dataset_version": False}, orchestrator_comparison=direct)
    report = review.write_review(arms, tmp_path).read_text()
    assert "A delegated Biologist comparison also returned data" in report
    assert "changed from orchestrator to delegated Biologist" in report


def test_fallback_and_changed_input_are_visible(tmp_path):
    base, prior = record("baseline"), record("prior")
    assessment = prior["assessment"]
    assessment["orchestrator_comparison"] = assessment.pop("comparison")
    direct = assessment["orchestrator_comparison"]
    direct.update(dataset_version_id="version-2", n_cells_target=50)
    direct["top_genes"][0]["log2fc"] = -1.0
    assessment.update(delegations=[], attempts=[{"role": "orchestrator", "outcome": "success"}])
    prior["status"] = "fail"
    report = review.write_review([base, prior], tmp_path).read_text()
    for text in ("pinned dataset, target count", "changed from delegated Biologist to orchestrator",
                 "effect size or adjusted P value differs", "version-2", "50 cells", "**fail**"):
        assert text in report


def test_unpaired_error_and_duplicate(tmp_path):
    error = record("baseline")
    error.update(assessment={}, final_response="", error="Timed out.", status="error")
    assert "Pair incomplete" in review.write_review([error], tmp_path).read_text()
    prior = copy.deepcopy(error)
    prior["arm"] = "prior"
    report = review.write_review([error, prior], tmp_path).read_text()
    assert "Paired DE evidence is incomplete" in report and "Timed out." in report
    with pytest.raises(ValueError, match="duplicate"):
        review.write_review([error, error], tmp_path)
