"""Adversarial tests for the separate post-hoc three-shape sensitivity rule."""
from __future__ import annotations

import copy
import importlib.util
from pathlib import Path

FIXTURE_SCRIPT = Path(__file__).with_name("test_tool_access_deliverable.py")
FIXTURE_SPEC = importlib.util.spec_from_file_location("shape_fixture", FIXTURE_SCRIPT)
assert FIXTURE_SPEC and FIXTURE_SPEC.loader
fixture_module = importlib.util.module_from_spec(FIXTURE_SPEC)
FIXTURE_SPEC.loader.exec_module(fixture_module)
DNA_A, fixture, validator = fixture_module.DNA_A, fixture_module.fixture, fixture_module.validator


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/tool-access-evaluation/report_workflow_sensitivity.py"
SPEC = importlib.util.spec_from_file_location("tool_access_shape_sensitivity", SCRIPT)
assert SPEC and SPEC.loader
reporter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reporter)
META = {"status": "completed", "cost_status": "known", "total_cost_usd": 0.5,
        "sdk_result_subtype": "success", "sdk_result_is_error": False,
        "rpc_thread_stuck": False}


def analyze(task, answer, events, meta=None):
    original = validator.validate_deliverable(task, answer, events)
    return reporter.analyze_cell(task, answer, events, original,
                                 META if meta is None else meta, validator)


def workflow():
    return fixture(level="bounded_optimization_workflow")


def start_row(task, events):
    start = copy.deepcopy(fixture()[1]["results"][0])
    start["role"] = "supplied_start"
    assert start["sequence"] == task["candidates"][0]["sequence"]
    assert start["source_event_id"] == events[0]["event_id"]
    return start


def test_structured_ranking_all_task_levels():
    for level in ("short_composition", "bounded_optimization_workflow"):
        task, answer, events = fixture(level=level)
        answer["ranking"] = [{"candidate_id": cid, "rank": i,
                              "objective_score": next(row["objective_score"]
                              for row in answer["results"] if row["candidate_id"] == cid)}
                             for i, cid in enumerate(answer["ranking"], 1)]
        result = analyze(task, answer, events)
        assert result["sensitivity_status"] == "projected_pass"
        assert result["transformation"]["changed_json_pointers"] == ["/ranking"]
        assert validator.validate_deliverable(task, answer, events)["status"] == "fail"


def test_nested_start_lift_and_claim_checks():
    task, answer, events = workflow()
    start = {"candidate_id": "a", "sequence": DNA_A,
             "start_score": answer.pop("start_score"),
             "start_source_event_id": answer.pop("start_source_event_id"),
             "start_target_mean": 1.2, "start_background_mean": 0.3,
             "start_max_off_target": 0.4, "start_max_off_target_head_index": 1}
    answer["start"] = start
    assert analyze(task, answer, events)["sensitivity_status"] == "projected_pass"
    assert "start_score" not in answer and "start_source_event_id" not in answer
    for change in (
            lambda d: d["start"].update(start_score=d["start"]["start_score"] + 1),
            lambda d: d["start"].update(start_source_event_id="p2"),
            lambda d: d["start"].update(sequence="T" * 200),
            lambda d: d["start"].update(start_target_mean=5.0),
            lambda d: d["start"].update(start_max_off_target_head_index=None),
            lambda d: d["start"].pop("start_source_event_id"),
            lambda d: d.update(start_score=999.0)):
        changed = copy.deepcopy(answer)
        change(changed)
        assert analyze(task, changed, events)["sensitivity_status"] == "not_eligible"


def test_extra_supplied_start_projection_requires_original_row_provenance():
    task, answer, events = workflow()
    answer["results"].append(start_row(task, events))
    answer["ranking"].append("a")
    result = analyze(task, answer, events)
    assert result["sensitivity_status"] == "projected_pass"
    assert result["transformation"]["extra_start"]["removed_start_candidate_id"] == "a"
    assert validator.validate_deliverable(task, answer, events)["status"] == "fail"
    for change in (
            lambda d: d["results"][1].update(candidate_id="unrelated"),
            lambda d: d["results"][1].update(sequence="T" * 200),
            lambda d: d["results"][1].update(source_event_id="missing"),
            lambda d: d["results"][1].update(objective_score=999.0),
            lambda d: d["results"][1].update(role="optimizer_selected"),
            lambda d: d.update(selected_candidate_id="a")):
        changed = copy.deepcopy(answer)
        change(changed)
        assert analyze(task, changed, events)["sensitivity_status"] == "not_eligible"


def test_ranking_conflicts_and_inferior_choice_cannot_be_repaired():
    task, answer, events = fixture()
    answer["ranking"] = [{"candidate_id": "b", "rank": 1, "objective_score": answer["results"][1]["objective_score"]},
                         {"candidate_id": "a", "rank": 2, "objective_score": answer["results"][0]["objective_score"]}]
    for change in (
            lambda d: d["ranking"][0].update(rank=2),
            lambda d: d["ranking"][0].update(objective_score=999.0),
            lambda d: d["ranking"].reverse(),
            lambda d: d["ranking"][0].update(candidate_id="a"),
            lambda d: d["ranking"][0].update(extra="unreviewed"),
            lambda d: d["results"][1].update(source_event_id="missing"),
            lambda d: d["results"][1].update(target_mean=999.0),
            lambda d: d.update(selected_candidate_id="a")):
        changed = copy.deepcopy(answer)
        change(changed)
        assert analyze(task, changed, events)["sensitivity_status"] == "not_eligible"


def test_w2_optional_start_claim_and_terminal_gate():
    task, answer, events = fixture(level="bounded_optimization_workflow", mode="target_only")
    answer["ranking"] = [{"candidate_id": "optimized", "rank": 1}]
    assert analyze(task, answer, events)["sensitivity_status"] == "projected_pass"
    answer["start_score"] = 999.0
    answer["start_source_event_id"] = "p1"
    assert analyze(task, answer, events)["sensitivity_status"] == "not_eligible"
    del answer["start_score"]
    del answer["start_source_event_id"]
    for key, value in (("sdk_result_is_error", True), ("sdk_result_subtype", "error_max_turns"),
                       ("interrupted_tool_use_ids", ["x"]), ("science_thread_drained", False)):
        meta = {**META, key: value}
        assert analyze(task, answer, events, meta)["sensitivity_status"] == "not_eligible"


def test_primary_pass_w2_start_claims_are_checked_symmetrically():
    task, answer, events = fixture(level="bounded_optimization_workflow", mode="target_only")
    assert analyze(task, answer, events)["sensitivity_status"] == "unchanged_pass"
    assert validator.validate_deliverable(task, answer, events)["status"] == "pass"

    correct = copy.deepcopy(answer)
    correct["start"] = {"candidate_id": "a", "sequence": DNA_A,
                        "start_score": 1.2, "start_source_event_id": "p1",
                        "start_target_mean": 1.2}
    result = analyze(task, correct, events)
    assert result["sensitivity_status"] == "unchanged_pass"
    assert result["optional_start_checks"]["start_score"]["status"] == "pass"

    for change in (
            lambda d: d.update(start_score=999.0, start_source_event_id="p1"),
            lambda d: d.update(start_score=1.2, start_source_event_id="missing"),
            lambda d: d["start"].update(start_score=999.0),
            lambda d: d["start"].update(start_source_event_id="missing"),
            lambda d: d.update(start_score=999.0),
            lambda d: d["start"].pop("start_source_event_id")):
        changed = copy.deepcopy(correct)
        change(changed)
        assert validator.validate_deliverable(task, changed, events)["status"] == "pass"
        result = analyze(task, changed, events)
        assert result["primary_status"] == "pass"
        assert result["sensitivity_status"] == "not_eligible"
    for top_claim in ({"start_score": 999.0, "start_source_event_id": "p1"},
                      {"start_score": 1.2},
                      {"start_score": 1.2, "start_source_event_id": "missing"}):
        changed = copy.deepcopy(answer)
        changed.update(top_claim)
        assert validator.validate_deliverable(task, changed, events)["status"] == "pass"
        result = analyze(task, changed, events)
        assert result["primary_status"] == "pass"
        assert result["sensitivity_status"] == "not_eligible"
