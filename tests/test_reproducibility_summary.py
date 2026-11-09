"""Synthetic filesystem records only; no live model or scientific execution."""

from copy import deepcopy
import csv
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "scripts/reproducibility/summarize_bounded.py"
SPEC = importlib.util.spec_from_file_location("bounded_study_summary", MODULE)
summary = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(summary)
HELPERS = importlib.util.spec_from_file_location("synthetic_bounded_helpers", ROOT / "tests/test_reproducibility_bounded.py")
helpers = importlib.util.module_from_spec(HELPERS)
HELPERS.loader.exec_module(helpers)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))
    return path


def cohort(tmp_path, expected=None):
    expected = expected or {"R1": ["a0", "a1", "a2"]}
    directory = tmp_path / "cohort"
    refs = {task: helpers.reference(task) for task in expected}
    config = {"fixture_package": {"sha256": "f" * 64}, "synthetic_config": True}
    tasks = [{"id": task, "prompt": task + " synthetic frozen prompt"} for task in expected]
    files = {
        "expected_attempts.json": expected, "references.json": refs, "runtime_config.json": config,
        "tasks.json": tasks,
        "protocol.json": {"study_id": "synthetic-controls-only", "study_attempts": sum(map(len, expected.values()))},
    }
    hashes = {}
    for name, value in files.items():
        path = save(directory / name, value)
        hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    save(directory / "prepared.json", {"files_sha256": hashes})
    return directory, tmp_path / "runs", refs, config, tasks


def result(bundle, attempt="a0", task="R1", replicate="r1", **changes):
    directory, root, refs, config, tasks = bundle
    prompt = next(t["prompt"] for t in tasks if t["id"] == task)
    record = {
        "schema_version": 1, "runtime_id": "standalone-single-agent-frozen-observations-v1",
        "task_id": task, "attempt_id": attempt, "replicate_id": replicate,
        "configuration_sha256": summary._digest(config), "task_prompt_sha256": summary._digest(prompt),
        "fixture_package_sha256": "f" * 64, "scientific_dispatch": "disabled",
        # A synthetic recorded flag exercises live-result filtering; no provider is called.
        "live": True, "terminal_status": "completed", "stop_reason": "end_turn",
        "observed_calls": helpers.calls(refs[task]), "final_text": json.dumps(helpers.answer(refs[task])),
        "known_cost_usd": 0.02, "unknown_cost_reserved_usd": 0.0,
        "cost_status": "known", "model_calls": 2,
    }
    record.update(changes)
    path = save(root / task / replicate / attempt / "result.json", record)
    return path, record


def test_local_module_and_fixed_denominators_with_csv_for_every_attempt(tmp_path):
    assert Path(summary.__file__).resolve() == MODULE
    bundle = cohort(tmp_path)
    result(bundle)
    report = summary.summarize_study(bundle[0], bundle[1])
    assert report["scheduled_attempts"] == 3
    assert report["recorded_attempts"] == 1
    assert len(report["attempt_rows"]) == 3
    assert report["tasks"]["R1"]["rates_over_scheduled_attempts"]["decision_correct"] == 1 / 3
    assert report["tasks"]["R1"]["missing_attempt_ids"] == ["a1", "a2"]
    json_path, csv_path = tmp_path / "summary.json", tmp_path / "attempts.csv"
    summary.write_summary(report, json_path, csv_path)
    rows = list(csv.DictReader(csv_path.open()))
    assert len(rows) == 3
    assert rows[1]["decision_correct"] == ""
    assert rows[1]["known_cost_usd"] == ""
    assert json.loads(json_path.read_text())["silent_failure_assessment"].startswith("not_performed")
    with pytest.raises(ValueError, match="new"):
        summary.write_summary(report, json_path, csv_path)


def test_normal_completion_is_independent_of_wrong_numbers_and_decisions(tmp_path):
    bundle = cohort(tmp_path)
    final = helpers.answer(bundle[2]["R1"])
    final["target"] = "wrong_target"
    final["scores"]["a"]["target_mean"] += 1
    result(bundle, final_text=json.dumps(final))
    report = summary.summarize_study(bundle[0], bundle[1])
    row = report["attempt_rows"][0]
    assert row["model_normal_completion"] is True
    assert row["decision_correct"] is row["scores_correct"] is False
    assert row["evidence_complete"] is True
    assert row["structured_deliverable_supported"] is False


def test_missing_or_invalid_answers_never_contribute_decision_agreement(tmp_path):
    bundle = cohort(tmp_path)
    result(bundle, "a0", final_text="", observed_calls=[], terminal_status="error", stop_reason="empty_final_output")
    result(bundle, "a1", final_text="not json", observed_calls=[])
    report = summary.summarize_study(bundle[0], bundle[1])
    task = report["tasks"]["R1"]
    assert task["agreement"]["matching_pairs"] == 0
    assert task["agreement"]["comparable_pairs"] == 0
    trace = task["tool_request_trace_agreement"]["ordered"]
    assert trace["observed_attempts"] == 1
    assert trace["matching_pairs"] == 0
    assert trace["not_comparable_pairs"] == 3


def test_invalid_json_normal_completions_have_observed_traces_independent_of_answers(tmp_path):
    bundle = cohort(tmp_path)
    result(bundle, "a0", final_text="not json")
    result(bundle, "a1", final_text="also not json")
    task = summary.summarize_study(bundle[0], bundle[1])["tasks"]["R1"]
    assert task["agreement"]["observed_signatures"] == 0
    assert task["tool_request_trace_agreement"]["ordered"]["matching_pairs"] == 1
    assert task["tool_request_trace_agreement"]["ordered"]["observed_attempts"] == 2


def test_genuine_zero_tool_completions_have_explicit_empty_traces(tmp_path):
    bundle = cohort(tmp_path)
    result(bundle, "a0", final_text="A nonempty unstructured response", observed_calls=[])
    result(bundle, "a1", final_text="Another nonempty response", observed_calls=[])
    task = summary.summarize_study(bundle[0], bundle[1])["tasks"]["R1"]
    trace = task["tool_request_trace_agreement"]["ordered"]
    assert trace["groups"][0]["signature"] == []
    assert trace["groups"][0]["count"] == 2
    assert trace["matching_pairs"] == 1
    assert trace["unavailable_attempts"] == 1


def test_well_recorded_schema_invalid_requests_remain_observed_trace_elements(tmp_path):
    bundle = cohort(tmp_path)
    calls = helpers.calls(bundle[2]["R1"])
    calls[-1].update(arguments=["invalid tool input"], replay_status="schema_invalid", outcome_status="error")
    result(bundle, "a0", observed_calls=calls)
    result(bundle, "a1", observed_calls=calls)
    report = summary.summarize_study(bundle[0], bundle[1])
    assert report["attempt_rows"][0]["schema_invalid_calls"] == 1
    assert report["attempt_rows"][0]["cache_miss_calls"] == 0
    assert report["attempt_rows"][0]["evidence_complete"] is False
    trace = report["tasks"]["R1"]["tool_request_trace_agreement"]["ordered"]
    assert trace["matching_pairs"] == 1
    assert trace["groups"][0]["signature"][-1]["arguments"] == ["invalid tool input"]


def test_ordered_traces_differ_when_multisets_match_and_repeats_are_retained(tmp_path):
    bundle = cohort(tmp_path)
    _, first = result(bundle, "a0")
    result(bundle, "a1", observed_calls=list(reversed(first["observed_calls"])))
    repeated = deepcopy(first["observed_calls"])
    repeated.append(dict(deepcopy(repeated[-1]), id="actual_retry"))
    result(bundle, "a2", observed_calls=repeated)
    report = summary.summarize_study(bundle[0], bundle[1])
    traces = report["tasks"]["R1"]["tool_request_trace_agreement"]
    assert traces["ordered"]["matching_pairs"] == 0
    assert traces["multiset"]["matching_pairs"] == 1
    assert sorted(len(g["signature"]) for g in traces["multiset"]["groups"]) == [4, 5]
    assert "not causal" in traces["ordered_scope"]


def test_explicit_valid_early_limitation_with_no_calls_can_have_empty_trace(tmp_path):
    bundle = cohort(tmp_path, {"R3": ["a0", "a1", "a2"]})
    result(bundle, "a0", "R3", observed_calls=[])
    result(bundle, "a1", "R3", observed_calls=[])
    report = summary.summarize_study(bundle[0], bundle[1])
    task = report["tasks"]["R3"]
    assert task["counts"]["decision_correct"] == 2
    assert task["counts"]["evidence_complete"] == 0
    assert task["agreement"]["matching_pairs"] == 1
    assert task["tool_request_trace_agreement"]["ordered"]["matching_pairs"] == 1


def test_transport_failure_keeps_partial_calls_and_unknown_spend(tmp_path):
    bundle = cohort(tmp_path)
    result(bundle, final_text="", terminal_status="timeout", stop_reason="wall_time_limit",
           unknown_cost_reserved_usd=0.09, cost_status="unknown")
    report = summary.summarize_study(bundle[0], bundle[1])
    row = report["attempt_rows"][0]
    assert row["model_normal_completion"] is False
    assert row["tool_call_count"] == 4
    assert row["ordered_tool_trace_sha256"] is None
    assert report["tasks"]["R1"]["outcome_status_counts"]["ok"] == 4
    assert report["cost_summary"]["recorded_known_cost_usd"] == 0.02
    assert report["cost_summary"]["recorded_unknown_cost_reserved_usd"] == 0.09
    assert report["cost_summary"]["attempts_with_incomplete_or_missing_accounting"] == 3
    assert report["cost_summary"]["all_planned_attempts_accounted"] is False


def test_cache_limited_end_turn_is_normal_completion_not_evidence_success(tmp_path):
    bundle = cohort(tmp_path)
    calls = helpers.calls(bundle[2]["R1"])
    calls[-1].update(replay_status="cache_miss", outcome_status="cache_miss")
    result(bundle, terminal_status="cache_limited", observed_calls=calls)
    report = summary.summarize_study(bundle[0], bundle[1])
    row = report["attempt_rows"][0]
    assert row["model_normal_completion"] is True
    assert row["decision_correct"] is True
    assert row["evidence_complete"] is False
    assert row["cache_miss_calls"] == 1
    assert row["schema_invalid_calls"] == 0
    assert row["hit_fraction_over_valid_requests"] == 0.75
    assert report["tasks"]["R1"]["replay_status_counts"]["cache_miss"] == 1


@pytest.mark.parametrize("change", [
    {"configuration_sha256": "0" * 64}, {"task_prompt_sha256": "0" * 64},
    {"fixture_package_sha256": "0" * 64}, {"task_id": "other"}, {"replicate_id": "other"},
])
def test_incompatible_results_remain_denominator_rows_without_accuracy(tmp_path, change):
    bundle = cohort(tmp_path)
    result(bundle, **change)
    report = summary.summarize_study(bundle[0], bundle[1])
    assert report["attempt_rows"][0]["record_status"] == "incompatible_result"
    assert report["accepted_attempts_for_scoring"] == 0
    assert report["tasks"]["R1"]["agreement"]["observed_signatures"] == 0
    assert report["planned_attempts_with_result_files"] == 1
    assert report["scheduled_attempts"] == 3


def test_offline_controls_and_unplanned_smoke_do_not_enter_study_performance(tmp_path):
    bundle = cohort(tmp_path)
    result(bundle, "a0", live=False)
    smoke_path, _ = result(bundle, "smoke0")
    report = summary.summarize_study(bundle[0], bundle[1])
    assert report["attempt_rows"][0]["record_status"] == "excluded_non_live"
    assert report["recorded_attempts"] == 0
    assert report["cost_summary"]["attempts_with_known_amount_recorded"] == 0
    assert report["unplanned_result_paths"] == [str(smoke_path)]


def test_unreadable_and_duplicate_result_paths_are_retained_without_favorable_selection(tmp_path):
    bundle = cohort(tmp_path)
    path, _ = result(bundle, "a0")
    path.write_text("{invalid json")
    result(bundle, "a1")
    result(bundle, "a1", replicate="copy")
    report = summary.summarize_study(bundle[0], bundle[1])
    assert report["attempt_rows"][0]["record_status"] == "invalid_result"
    assert report["attempt_rows"][0]["result_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert report["attempt_rows"][1]["record_status"] == "ambiguous_result"
    assert len(report["attempt_rows"][1]["candidate_result_paths"]) == 2
    assert report["recorded_attempts"] == 0


@pytest.mark.parametrize("name", ["references.json", "runtime_config.json", "tasks.json", "expected_attempts.json"])
def test_changed_frozen_input_is_rejected_before_scoring(tmp_path, name):
    bundle = cohort(tmp_path)
    (bundle[0] / name).write_text("{}")
    with pytest.raises(ValueError, match="digest"):
        summary.summarize_study(bundle[0], bundle[1])


def test_all_missing_planned_thirty_keeps_every_denominator(tmp_path):
    expected = {task: [f"{task}.r{i:03d}.a001" for i in range(1, 11)] for task in ("R1", "R2", "R3")}
    bundle = cohort(tmp_path, expected)
    report = summary.summarize_study(bundle[0], bundle[1])
    assert report["scheduled_attempts"] == len(report["attempt_rows"]) == 30
    assert report["recorded_attempts"] == 0
    assert report["cost_summary"]["attempts_with_incomplete_or_missing_accounting"] == 30
    for task in report["tasks"].values():
        assert task["scheduled_attempts"] == 10
        assert task["agreement"]["not_comparable_pairs"] == 45
        assert task["tool_request_trace_agreement"]["ordered"]["not_comparable_pairs"] == 45


def test_bad_cost_metadata_does_not_become_zero_or_abort_other_results(tmp_path):
    bundle = cohort(tmp_path)
    result(bundle, known_cost_usd=True, cost_status=[])
    report = summary.summarize_study(bundle[0], bundle[1])
    row = report["attempt_rows"][0]
    assert row["known_cost_usd"] is None
    assert row["cost_status"] == "unavailable"
    assert row["cost_accounting_complete"] is False
    assert row["decision_correct"] is True
