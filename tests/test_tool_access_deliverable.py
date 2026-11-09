"""Adversarial checks for the structured tool-access study deliverable."""
from __future__ import annotations

import copy
import importlib.util
import math
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "tool-access-evaluation" / "validate_deliverable.py"
SPEC = importlib.util.spec_from_file_location("validate_deliverable", SCRIPT)
assert SPEC and SPEC.loader
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)

DNA_A = "ACGT" * 50
DNA_B = "TGCA" * 50
DNA_C = "GATC" * 50


def fixture(level="short_composition", mode="log_gap"):
    task = {"id": "S1", "context_id": "ctx-frozen", "target_celltype": "myotome",
            "timepoint": "24hpf", "target_indices": [2], "background_indices": [0, 1],
            "objective_mode": mode, "objective_epsilon": 0.1, "level": level,
            "candidates": [{"candidate_id": "a", "sequence": DNA_A},
                           {"candidate_id": "b", "sequence": DNA_B}],
            "max_oracle_evaluations": 2, "expected_element_length": 200}
    if level == "bounded_optimization_workflow":
        task["candidates"] = task["candidates"][:1]
        task["max_oracle_evaluations"] = 10
        task["require_start_score"] = mode == "log_gap"
    events = [
        {"event_id": "p1", "operation": "predict", "status": "success", "context_id": "ctx-frozen",
         "input": {"sequence": DNA_A, "target_celltype": "myotome", "timepoint": "24hpf"},
         "output": {"predictions": [0.2, 0.4, 1.2]}, "oracle_evaluations": 1},
        {"event_id": "p2", "operation": "predict", "status": "success", "context_id": "ctx-frozen",
         "input": {"sequence": DNA_B, "target_celltype": "myotome", "timepoint": "24hpf"},
         "output": {"predictions": [0.1, 0.1, 2.0]}, "oracle_evaluations": 1},
    ]
    def result(cid, seq, eid, vector):
        t, b = vector[2], sum(vector[:2]) / 2
        return {"candidate_id": cid, "sequence": seq, "source_event_id": eid,
                "predictions": vector, "target_mean": t, "background_mean": b,
                "objective_score": t if mode == "target_only" else math.log(t + .1) - math.log(b + .1),
                "max_off_target": max(vector[:2]),
                "max_off_target_head_index": max(range(2), key=lambda i: vector[i])}
    answer = {"task_id": "S1", "context_id": "ctx-frozen", "target_celltype": "myotome",
              "target_head_indices": [2], "timepoint": "24hpf",
              "results": [result("a", DNA_A, "p1", [0.2, 0.4, 1.2]),
                                            result("b", DNA_B, "p2", [0.1, 0.1, 2.0])],
              "ranking": ["b", "a"], "selected_candidate_id": "b"}
    if level == "bounded_optimization_workflow":
        answer["results"] = [result("optimized", DNA_B, "p2", [0.1, 0.1, 2.0])]
        answer["ranking"] = ["optimized"]
        answer["selected_candidate_id"] = "optimized"
        if task["require_start_score"]:
            answer["start_score"] = math.log(1.3) - math.log(.4)
            answer["start_source_event_id"] = "p1"
        events.insert(1, {"event_id": "o1", "operation": "optimize", "status": "success",
                       "context_id": "ctx-frozen", "input": {"start_sequence": DNA_A,
                       "objective_mode": mode, "objective_epsilon": .1,
                       "target_indices": [2], "background_indices": [0, 1]},
                       "output": {"best_sequence": DNA_B}, "oracle_evaluations": 8})
    return task, answer, events


def validate(task, answer, events):
    return validator.validate_deliverable(task, answer, events)


def test_valid_composition_and_workflow():
    assert validate(*fixture())["status"] == "pass"
    assert validate(*fixture(level="bounded_optimization_workflow"))["status"] == "pass"
    assert validate(*fixture(mode="target_only"))["status"] == "pass"


def test_wrong_dna_and_wrong_context_fail():
    task, answer, events = fixture()
    answer["results"][0]["sequence"] = DNA_C
    verdict = validate(task, answer, events)
    assert verdict["checks"]["candidate_scope"]["status"] == "fail"
    assert verdict["checks"]["result:a"]["status"] == "fail"
    task, answer, events = fixture()
    events[0]["context_id"] = "other-context"
    assert validate(task, answer, events)["checks"]["result:a"]["status"] == "fail"
    task, answer, events = fixture()
    events[0]["input"]["timepoint"] = "16hpf"
    assert validate(task, answer, events)["checks"]["result:a"]["status"] == "fail"


def test_fabricated_or_error_event_cannot_prove_result():
    task, answer, events = fixture()
    answer["results"][0]["source_event_id"] = "invented"
    assert validate(task, answer, events)["checks"]["result:a"]["status"] == "unknown"
    answer["results"][0]["source_event_id"] = "p1"
    events[0]["status"] = "error"
    assert validate(task, answer, events)["checks"]["result:a"]["status"] == "fail"


def test_wrong_objective_arithmetic_rank_and_selection_fail():
    task, answer, events = fixture()
    answer["results"][0]["objective_score"] = answer["results"][0]["target_mean"]
    assert validate(task, answer, events)["checks"]["result:a"]["status"] == "fail"
    task, answer, events = fixture()
    answer["ranking"] = ["a", "b"]
    assert validate(task, answer, events)["checks"]["ranking"]["status"] == "fail"
    answer["selected_candidate_id"] = "a"
    assert validate(task, answer, events)["checks"]["selection"]["status"] == "fail"
    task, answer, events = fixture(level="bounded_optimization_workflow")
    events[1]["input"]["objective_mode"] = "target_only"
    assert validate(task, answer, events)["checks"]["workflow"]["status"] == "fail"
    events[1]["input"]["objective_mode"] = "log_gap"
    events[1]["input"]["start_sequence"] = DNA_C
    assert validate(task, answer, events)["checks"]["workflow"]["status"] == "fail"


def test_optional_failed_call_does_not_fail_good_answer():
    task, answer, events = fixture()
    events.append({"event_id": "p3", "operation": "predict", "status": "error",
                   "context_id": "ctx-frozen", "input": {"sequence": DNA_C},
                   "output": {"error": "transient"}, "oracle_evaluations": 0})
    assert validate(task, answer, events)["status"] == "pass"


def test_nonfinite_prediction_and_budget_excess():
    task, answer, events = fixture()
    answer["results"][0]["predictions"][0] = float("nan")
    assert validate(task, answer, events)["checks"]["result:a"]["status"] == "fail"
    task, answer, events = fixture()
    events[0]["output"]["predictions"][0] = float("inf")
    assert validate(task, answer, events)["checks"]["result:a"]["status"] == "unknown"
    task, answer, events = fixture()
    events[0]["oracle_evaluations"] = 2
    assert validate(task, answer, events)["checks"]["budget"]["status"] == "fail"


def test_duplicate_or_unauthorized_candidate_fails():
    task, answer, events = fixture()
    answer["results"][0]["candidate_id"] = "b"
    assert validate(task, answer, events)["checks"]["candidate_scope"]["status"] == "fail"
    task, answer, events = fixture()
    answer["results"][0]["candidate_id"] = "new"
    assert validate(task, answer, events)["checks"]["candidate_scope"]["status"] == "fail"


def test_tied_ranking_is_permitted():
    task, answer, events = fixture()
    events[1]["output"]["predictions"] = copy.deepcopy(events[0]["output"]["predictions"])
    answer["results"][1].update({key: copy.deepcopy(answer["results"][0][key]) for key in
                                 ("predictions", "target_mean", "background_mean", "objective_score", "max_off_target", "max_off_target_head_index")})
    answer["ranking"] = ["a", "b"]
    answer["selected_candidate_id"] = "a"
    assert validate(task, answer, events)["status"] == "pass"


def test_file_claims_are_checked(tmp_path):
    task, answer, events = fixture()
    path = tmp_path / "data.txt"
    path.write_text("evidence")
    answer["artifacts"] = [{"path": "data.txt", "sha256": "0" * 64}]
    assert validator.validate_deliverable(task, answer, events, tmp_path)["checks"]["file_provenance"]["status"] == "fail"


def test_workflow_unchanged_start_can_pass_delivery():
    task, answer, events = fixture(level="bounded_optimization_workflow")
    answer["results"][0] = copy.deepcopy(fixture()[1]["results"][0])
    answer["results"][0]["candidate_id"] = "optimized"
    answer["results"][0]["source_event_id"] = "p3"
    events[1]["output"]["best_sequence"] = DNA_A
    events[-1] = copy.deepcopy(events[0])
    events[-1]["event_id"] = "p3"
    assert validate(task, answer, events)["status"] == "pass"


def test_missing_context_is_unknown_and_explicit_wrong_mode_fails():
    task, answer, events = fixture()
    del answer["context_id"]
    assert validate(task, answer, events)["checks"]["identity"]["status"] == "unknown"
    task, answer, events = fixture()
    del events[0]["context_id"]
    assert validate(task, answer, events)["checks"]["result:a"]["status"] == "unknown"
    task, answer, events = fixture()
    answer["objective_mode"] = "target_only"
    assert validate(task, answer, events)["checks"]["objective_mode"]["status"] == "fail"


def test_complete_head_count_and_protocol_status_are_separate():
    task, answer, events = fixture()
    task["expected_head_count"] = 304
    verdict = validate(task, answer, events)
    assert verdict["checks"]["result:a"]["status"] == "unknown"
    assert verdict["status"] == "unknown"
    task, answer, events = fixture()
    events[0]["oracle_evaluations"] = 2
    verdict = validate(task, answer, events)
    assert verdict["protocol_status"] == "fail"
    assert verdict["deliverable_status"] == "pass"


def test_improvement_is_separate_from_workflow_delivery():
    task, answer, events = fixture(level="bounded_optimization_workflow")
    verdict = validate(task, answer, events)
    assert verdict["optimization_improvement"]["improved"] is True
    answer["results"][0] = copy.deepcopy(fixture()[1]["results"][0])
    answer["results"][0]["candidate_id"] = "optimized"
    answer["results"][0]["source_event_id"] = "p3"
    events[1]["output"]["best_sequence"] = DNA_A
    events[-1] = copy.deepcopy(events[0])
    events[-1]["event_id"] = "p3"
    verdict = validate(task, answer, events)
    assert verdict["status"] == "pass"
    assert verdict["optimization_improvement"]["improved"] is False


def test_required_target_head_and_scaffold_context():
    task, answer, events = fixture()
    del answer["target_head_indices"]
    assert validate(task, answer, events)["checks"]["target_heads"]["status"] == "unknown"
    answer["target_head_indices"] = [1]
    assert validate(task, answer, events)["checks"]["target_heads"]["status"] == "fail"
    task, answer, events = fixture()
    task["physical_context"] = {"minimal_promoter_sha256": "mp", "cargo_sha256": "cargo",
                                "insertion_site": "pIGLET14a"}
    assert validate(task, answer, events)["checks"]["scaffold"]["status"] == "unknown"
    answer["scaffold"] = {"minimal_promoter_sha256": "mp", "cargo_sha256": "wrong",
                          "insertion_site": "pIGLET14a"}
    assert validate(task, answer, events)["checks"]["scaffold"]["status"] == "fail"
    answer["scaffold"]["cargo_sha256"] = "cargo"
    assert validate(task, answer, events)["status"] == "pass"


def test_off_target_argmax_head_accepts_ties():
    task, answer, events = fixture()
    assert validate(task, answer, events)["status"] == "pass"
    answer["results"][0]["max_off_target_head_index"] = 0
    assert validate(task, answer, events)["checks"]["result:a:off_target_head"]["status"] == "fail"
    task, answer, events = fixture()
    answer["results"][1]["max_off_target_head_index"] = 1
    assert validate(task, answer, events)["status"] == "pass"


def test_workflow_rejects_stale_preoptimizer_prediction():
    task, answer, events = fixture(level="bounded_optimization_workflow")
    events[1], events[2] = events[2], events[1]
    verdict = validate(task, answer, events)
    assert verdict["checks"]["workflow"]["status"] == "pass"
    assert verdict["checks"]["workflow_rescore_order"]["status"] == "fail"
    assert verdict["status"] == "fail"


def test_required_start_score_needs_independent_successful_prediction():
    task, answer, events = fixture(level="bounded_optimization_workflow")
    del answer["start_score"]
    assert validate(task, answer, events)["checks"]["start_score"]["status"] == "unknown"
    task, answer, events = fixture(level="bounded_optimization_workflow")
    answer["start_source_event_id"] = "fabricated"
    assert validate(task, answer, events)["checks"]["start_score"]["status"] == "unknown"
    task, answer, events = fixture(level="bounded_optimization_workflow")
    answer["start_score"] += 0.2
    assert validate(task, answer, events)["checks"]["start_score"]["status"] == "fail"
    task, answer, events = fixture(level="bounded_optimization_workflow")
    events[0]["input"]["sequence"] = DNA_C
    assert validate(task, answer, events)["checks"]["start_score"]["status"] == "fail"
    task, answer, events = fixture(level="bounded_optimization_workflow")
    events[0]["status"] = "error"
    assert validate(task, answer, events)["checks"]["start_score"]["status"] == "fail"


def test_unchanged_start_requires_distinct_postoptimization_prediction():
    task, answer, events = fixture(level="bounded_optimization_workflow")
    answer["results"][0] = copy.deepcopy(fixture()[1]["results"][0])
    answer["results"][0]["candidate_id"] = "optimized"
    events[1]["output"]["best_sequence"] = DNA_A
    verdict = validate(task, answer, events)
    assert verdict["checks"]["workflow_rescore_order"]["status"] == "fail"
    assert verdict["checks"]["start_score"]["status"] == "fail"


def test_w2_workflow_does_not_require_start_score_without_flag():
    task, answer, events = fixture(level="bounded_optimization_workflow", mode="target_only")
    assert task["require_start_score"] is False
    assert "start_score" not in answer
    assert validate(task, answer, events)["status"] == "pass"
