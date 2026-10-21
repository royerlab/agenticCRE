"""Offline repeat aggregation regressions; no providers or live files."""
import importlib.util
import json
from pathlib import Path
import sys

import pytest


SCRIPT = Path(__file__).resolve().parents[2] / "scripts/harness-comparison/summarize_repeats.py"
SPEC = importlib.util.spec_from_file_location("harness_comparison_summarize_repeats", SCRIPT)
summary = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = summary
SPEC.loader.exec_module(summary)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))
    return path


def assessment(kind, completed, decisions, task_id="P1"):
    return {
        "task_id": task_id, "assessor": "reviewer-1", "outcome_kind": kind,
        "requested_design_completed": completed, "decisions": decisions,
    }


def decisions(objective="activity"):
    return {
        "intended": {"targets": ["muscle"], "stage": "somite", "objective": objective},
        "implemented": {"targets": ["muscle"], "stage": "somite", "objective": objective},
        "selected_sequence_sha256": "sequence-hash",
        "provenance": {"optimizer_tool_use_id": "call-1"},
    }


def add_run(root, rep, *, status="completed", cost=1.0, adequate="pass", objective="activity",
            outcome_kind="design", completed=True, collected=True, rounds=20):
    run = root / f"P1/off/rep{rep}/attempt0001"
    write_json(run / "run_meta.json", {
        "status": status, "total_cost_usd": cost, "task_prompt_sha256": "prompt-hash",
        "common_contract_sha256": "contract-hash", "model": "pinned-model", "effort": "xhigh",
        "max_turns": 60, "timeout_seconds": 21000, "max_budget_usd": 35,
        "execution_profile": "tool-only", "selected_environment": {
            "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT": "14400000", "MCP_TOOL_TIMEOUT": "14400000",
            "MAX_MCP_OUTPUT_TOKENS": "100000", "AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS": "200000"},
    })
    write_json(run / "provenance.json", {"source_sha256": "same-frozen-source", "tasks_sha256": "same-tasks"})
    write_json(run / "effective_options.json", {"cli_executable": {"sha256": "cli-hash"}})
    write_json(run / "evaluation.json", {
        "task_outcome": {"status": adequate},
        "tool_summary": {"all": {"total": 2, "success": 1, "failure": 0, "pending": 1,
                                    "accepted_async": 1, "collected_async": int(collected),
                                    "uncollected_async": int(not collected)}}})
    assess = write_json(root / f"assessment-{rep}.json", assessment(outcome_kind, completed, decisions(objective)))
    return {
        "task_id": "P1", "arm": "off", "rep": rep, "attempt": 1,
        "run_dir": str(run), "assessment_path": str(assess),
        "evaluation_path": str(run / "evaluation.json"), "eligible": True,
        "exclusion_reason": None, "compute_summary": {"completed_rounds": rounds, "allocated_wall_seconds": 1000},
    }


def manifest(cells, reps):
    return {"expected": {"tasks": ["P1"], "arms": ["off"], "replicates": reps, "attempt": 1, "automatic_retries": False},
            "plannedcells": cells}


def test_repeat_group_keeps_pending_failed_and_unstarted_separate(tmp_path):
    first = add_run(tmp_path, 0, adequate="pass", cost=1.25, outcome_kind="design", completed=True)
    second = add_run(tmp_path, 1, status="failed", adequate="fail", cost=None,
                     outcome_kind="supported_limitation", completed=False, collected=True,
                     objective="specificity", rounds=7)
    diagnostic_root = tmp_path / "20261008T191500Z-diagnostic"
    write_json(diagnostic_root / "protocol_deviation.json", {
        "decision": "stop_remaining_diagnostic_runs",
        "analysis_scope": "Diagnostic infrastructure only; do not count as matched production repeats.",
    })
    diagnostic_run = diagnostic_root / "P1/off/rep2/attempt0001"
    diagnostic = {**first, "run_dir": str(diagnostic_run), "rep": 2,
                  "eligible": True, "exclusion_reason": None}
    result = summary.summarize(manifest([first, second, diagnostic], [0, 1, 2]), tmp_path)
    group = result["groups"]["P1/off"]
    assert group["adequate_response"] == {"pass": 1, "fail": 1, "pending_review": 0,
                                                    "not_started": 1, "reviewed_denominator": 2,
                                                    "normalized_pass_rate": 0.5}
    assert group["cell_states"] == {"failed": 1, "not_started": 1, "completed": 1}
    assert group["requested_design_completed"] == {"true": 1, "false": 1, "missing": 1}
    assert group["outcome_kind_counts"] == {"design": 1, "missing": 1, "supported_limitation": 1}
    assert group["cost_usd"] == {"known_sum": 1.25, "started_unknown_count": 1, "not_started_count": 1}
    assert group["async_collection"] == {"accepted": 2, "collected": 2, "unresolved": 0}
    assert group["compute"] == {
        "completed_rounds_sum": 27, "completed_rounds_cells": 2,
        "allocated_wall_seconds_sum": 2000, "allocated_wall_seconds_cells": 2,
        "gpu_active_time_inferred": False,
    }
    assert group["decision_agreement"]["intended.objective"]["pairwise_agreement"] == 0
    assert group["decision_agreement"]["complete_decision_bundle"]["pairwise_agreement"] == 0
    assert len(result["excluded_cells"]) == 1
    assert result["excluded_cells"][0]["excluded"] is True
    assert result["readiness_policy"]["launches_work"] is False


def test_same_protocol_and_no_retry_readiness_is_within_group(tmp_path):
    cells = [add_run(tmp_path, rep, rounds=10 + rep) for rep in (0, 1)]
    result = summary.summarize(manifest(cells, [0, 1]), tmp_path)
    readiness = result["groups"]["P1/off"]["readiness"]
    assert readiness["same_frozen_source_and_protocol"]["status"] == "pass"
    assert readiness["automatic_retries_disabled"]["status"] == "pass"
    cells[1]["attempt"] = 2
    with pytest.raises(ValueError, match="outside expected design"):
        summary.summarize(manifest(cells, [0, 1]), tmp_path)


def test_rejects_duplicate_eligible_cells_and_malformed_manifest():
    row = {"task_id": "P1", "arm": "off", "rep": 0, "attempt": 1,
           "eligible": True, "run_dir": "/missing", "assessment_path": None,
           "evaluation_path": None}
    with pytest.raises(ValueError, match="duplicate eligible"):
        summary.summarize(manifest([row, row], [0]), Path("."))
    with pytest.raises(ValueError, match="expected.tasks"):
        summary.summarize({"expected": {}, "plannedcells": []})


def test_protocol_mismatch_fails_and_single_started_cell_stays_pending(tmp_path):
    first, second = add_run(tmp_path, 0), add_run(tmp_path, 1)
    provenance = Path(second["run_dir"]) / "provenance.json"
    write_json(provenance, {"source_sha256": "different-source", "tasks_sha256": "same-tasks"})
    result = summary.summarize(manifest([first, second], [0, 1]), tmp_path)
    assert result["groups"]["P1/off"]["readiness"]["same_frozen_source_and_protocol"]["status"] == "fail"
    one = summary.summarize(manifest([first], [0, 1]), tmp_path)
    assert one["groups"]["P1/off"]["readiness"]["same_frozen_source_and_protocol"]["status"] == "pending"


def test_decision_bundle_ignores_provenance_sorts_target_assets_and_separates_sequence_hash(tmp_path):
    first, second = add_run(tmp_path, 0), add_run(tmp_path, 1)
    first_assessment = json.loads(Path(first["assessment_path"]).read_text())
    second_assessment = json.loads(Path(second["assessment_path"]).read_text())
    first_assessment["decisions"]["intended"]["targets"] = ["heart", "muscle"]
    second_assessment["decisions"]["intended"]["targets"] = ["muscle", "heart"]
    second_assessment["decisions"]["provenance"] = {"optimizer_tool_use_id": "different-evidence"}
    second_assessment["decisions"]["selected_sequence_sha256"] = "different-sequence-hash"
    write_json(Path(first["assessment_path"]), first_assessment)
    write_json(Path(second["assessment_path"]), second_assessment)
    result = summary.summarize(manifest([first, second], [0, 1]), tmp_path)
    agreement = result["groups"]["P1/off"]["decision_agreement"]
    assert agreement["intended.targets"]["pairwise_agreement"] == 1
    assert agreement["complete_decision_bundle"]["pairwise_agreement"] == 1
    assert agreement["selected_sequence_sha256"]["pairwise_agreement"] == 0
    assert "provenance" not in agreement


def test_path_name_alone_does_not_exclude_but_old_protocol_record_does(tmp_path):
    ineligible = add_run(tmp_path, 0)
    ineligible["run_dir"] = "/archive/191500/path-without-study-deviation"
    ineligible["assessment_path"] = None
    ineligible["eligible"] = True
    old_root = tmp_path / "archive" / "20261008T174850Z-old"
    write_json(old_root / "protocol_deviation.json", {
        "analysis_eligibility": "Exclude these attempts from confirmatory comparisons.",
        "reason": "setup-confounded pilot",
    })
    old_run = {**ineligible, "run_dir": str(old_root / "P1/off/rep1/attempt0001"), "rep": 1}
    result = summary.summarize(manifest([ineligible, old_run], [0, 1]), tmp_path)
    assert result["groups"]["P1/off"]["cell_count"] == 2
    assert result["groups"]["P1/off"]["cell_states"] == {"not_started": 2}
    assert len(result["excluded_cells"]) == 1
    assert "exclude" in result["excluded_cells"][0]["exclusion_reason"].lower()
