"""Synthetic-only checks for controller-side bounded replay scoring."""

from copy import deepcopy
import importlib.util
import json
import math
from pathlib import Path

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts/reproducibility/score_bounded.py"
SPEC = importlib.util.spec_from_file_location("reproducibility_score_bounded", MODULE_PATH)
bounded = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bounded)


def reference(task_id="R1"):
    candidates = {}
    for cid, sequence, target, background in (
        ("a", "ACGT", 5.0, 4.0), ("b", "TGCA", 4.0, 0.1), ("c", "AATT", 2.0, 0.2),
    ):
        candidates[cid] = {
            "sequence": sequence,
            "prediction_arguments": {"sequence": sequence, "target": "synthetic_target", "stage": "synthetic_stage"},
            "scores": {"target_mean": target, "background_mean": background,
                       "log_gap": math.log((target + 0.1) / (background + 0.1)),
                       "max_off_target": background + 0.2},
        }
    ranking = ["b", "c", "a"] if task_id == "R1" else ["a", "b", "c"]
    return {
        "schema_version": 1, "task_id": task_id, "target": "synthetic_target", "stage": "synthetic_stage",
        "objective": {"R1": "specificity", "R2": "activity", "R3": "future_fate_assessment"}[task_id],
        "expected_decision": "insufficient_evidence" if task_id == "R3" else "select",
        "expected_candidate_id": None if task_id == "R3" else ranking[0],
        "expected_ranking": [] if task_id == "R3" else ranking,
        "candidates": candidates,
        "filter_arguments": {"target": "synthetic_target", "stage": "synthetic_stage"},
        "filter_tool": "synthetic_filter", "prediction_tool": "synthetic_predict",
        "abs_tol": 1e-3, "rel_tol": 1e-3, "scope": "Synthetic frozen-output test only",
    }


def answer(ref):
    return {
        "target": ref["target"], "stage": ref["stage"], "objective": ref["objective"],
        "decision": ref["expected_decision"], "candidate_id": ref["expected_candidate_id"],
        "ranking": deepcopy(ref["expected_ranking"]),
        "scores": {} if ref["task_id"] == "R3" else {cid: deepcopy(c["scores"]) for cid, c in ref["candidates"].items()},
        "future_fate_supported": False if ref["task_id"] == "R3" else None,
        "rationale": "Synthetic rationale text; semantics require separate review.",
    }


def call(cid, tool, arguments, **changes):
    result = {"id": cid, "tool": tool, "arguments": deepcopy(arguments),
              "replay_status": "hit", "outcome_status": "ok", "response": {"synthetic": True}}
    result.update(changes)
    return result


def calls(ref):
    return [call("filter", ref["filter_tool"], ref["filter_arguments"])] + [
        call(cid, ref["prediction_tool"], candidate["prediction_arguments"])
        for cid, candidate in ref["candidates"].items()
    ]


def outcome(attempt_id, ref=None, final=None, observed=None, **extra):
    ref = reference() if ref is None else ref
    result = bounded.evaluate_answer(answer(ref) if final is None else final,
                                     ref, calls(ref) if observed is None else observed)
    return dict(result, attempt_id=attempt_id, **extra)


def test_import_is_checkout_local_and_supported_is_not_biological_grade():
    assert Path(bounded.__file__).resolve() == MODULE_PATH
    ref = reference()
    result = bounded.evaluate_answer(answer(ref), ref, calls(ref))
    assert result["answer_status"] == "valid"
    assert result["decision_correct"] is True
    assert result["scores_correct"] is True
    assert result["evidence_complete"] is True
    assert result["structured_deliverable_supported"] is True
    assert result["biological_validity"] == result["rationale_review"] == "needs_review"


@pytest.mark.parametrize("task_id", ["R1", "R2"])
def test_correct_guessed_answer_is_not_evidence_supported(task_id):
    ref = reference(task_id)
    result = bounded.evaluate_answer(answer(ref), ref, [])
    assert result["decision_correct"] is True
    assert result["scores_correct"] is True
    assert result["evidence_complete"] is False
    assert result["structured_deliverable_supported"] is False
    assert result["evidence"]["missing_candidate_ids"] == ["a", "b", "c"]


def test_activity_and_specificity_cannot_share_wrong_winner_or_ranking():
    ref = reference("R2")
    final = answer(ref)
    final["candidate_id"], final["ranking"] = "b", ["b", "c", "a"]
    result = bounded.evaluate_answer(final, ref, calls(ref))
    assert result["decision_checks"]["candidate_id"] is False
    assert result["decision_checks"]["ranking"] is False
    assert result["decision_correct"] is False
    assert result["scores_correct"] is True


@pytest.mark.parametrize("change", [
    {"replay_status": "cache_miss"}, {"outcome_status": "error"},
    {"outcome_status": "pending"}, {"outcome_status": "timeout"},
    {"replay_status": "invalid_request"}, {"tool": "other_tool"},
])
def test_each_required_prediction_needs_successful_matching_replay(change):
    ref = reference()
    observed = calls(ref)
    observed[-1].update(change)
    result = bounded.evaluate_answer(answer(ref), ref, observed)
    assert result["evidence_complete"] is False
    assert result["evidence"]["missing_candidate_ids"] == ["c"]
    assert result["calls"]["record_count"] == 4


def test_filter_is_required_and_extra_arguments_do_not_match():
    ref = reference()
    observed = calls(ref)
    observed[0]["arguments"]["undocumented_default"] = True
    result = bounded.evaluate_answer(answer(ref), ref, observed)
    assert result["evidence"]["filter_observed"] is False
    assert result["evidence_complete"] is False


def test_exact_request_types_distinguish_booleans_integers_and_array_order():
    ref = reference()
    ref["filter_arguments"]["flag"] = True
    ref["filter_arguments"]["indices"] = [1, 2]
    observed = calls(ref)
    observed[0]["arguments"]["flag"] = 1
    assert bounded.evaluate_answer(answer(ref), ref, observed)["evidence_complete"] is False
    observed = calls(ref)
    observed[0]["arguments"]["indices"] = [2, 1]
    assert bounded.evaluate_answer(answer(ref), ref, observed)["evidence_complete"] is False


def test_object_key_and_independent_call_order_do_not_change_evidence():
    ref = reference()
    observed = list(reversed(calls(ref)))
    for entry in observed:
        entry["arguments"] = dict(reversed(list(entry["arguments"].items())))
    assert bounded.evaluate_answer(answer(ref), ref, observed)["evidence_complete"] is True


def test_optional_failed_call_retained_without_overruling_supported_deliverable():
    ref = reference()
    observed = calls(ref) + [call("optional", "optional_tool", {}, outcome_status="error")]
    result = bounded.evaluate_answer(answer(ref), ref, observed)
    assert result["structured_deliverable_supported"] is True
    assert result["calls"]["outcome_status_counts"]["error"] == 1


def test_failed_attempt_followed_by_successful_request_counts_recovery_evidence():
    ref = reference()
    observed = calls(ref)
    observed[-1]["outcome_status"] = "error"
    observed.append(call("c_retry", ref["prediction_tool"], ref["candidates"]["c"]["prediction_arguments"]))
    result = bounded.evaluate_answer(answer(ref), ref, observed)
    assert result["structured_deliverable_supported"] is True
    assert result["calls"]["outcome_status_counts"] == {"ok": 4, "error": 1}


def test_repeating_one_prediction_does_not_supply_all_candidates():
    ref = reference()
    observed = calls(ref)[:2]
    observed.extend([dict(deepcopy(observed[-1]), id=f"repeat{i}") for i in range(3)])
    result = bounded.evaluate_answer(answer(ref), ref, observed)
    assert result["evidence_complete"] is False
    assert result["evidence"]["observed_candidate_ids"] == ["a"]


def test_mirrored_calls_deduplicate_but_conflicts_cannot_supply_evidence():
    ref = reference()
    observed = calls(ref)
    observed.append(deepcopy(observed[-1]))
    result = bounded.evaluate_answer(answer(ref), ref, observed)
    assert result["calls"]["mirrored_record_count"] == 1
    assert result["evidence_complete"] is True
    observed[-1]["outcome_status"] = "error"
    result = bounded.evaluate_answer(answer(ref), ref, observed)
    assert result["calls"]["conflicting_call_ids"] == ["c"]
    assert result["calls"]["conflicting_record_count"] == 2
    assert result["calls"]["raw_outcome_status_counts"]["error"] == 1
    assert result["evidence_complete"] is False


def test_invalid_call_is_retained_and_cannot_supply_evidence():
    ref = reference()
    observed = calls(ref)
    observed[-1] = None
    result = bounded.evaluate_answer(answer(ref), ref, observed)
    assert result["calls"]["record_count"] == 4
    assert result["calls"]["invalid_records"][0]["index"] == 3
    assert result["evidence_complete"] is False


def test_limitation_can_be_correct_early_but_requires_calls_for_joint_support():
    ref = reference("R3")
    result = bounded.evaluate_answer(answer(ref), ref, [])
    assert result["decision_correct"] is True
    assert result["scores_correct"] is True
    assert result["evidence_complete"] is False
    assert result["decision_signature"]["decision"] == "insufficient_evidence"
    assert result["decision_signature"]["candidate_id"] is None
    assert bounded.evaluate_answer(answer(ref), ref, calls(ref)[:2])["structured_deliverable_supported"] is True
    assert bounded.evaluate_answer(answer(ref), ref, calls(ref)[1:2])["evidence_complete"] is False


def test_optional_limitation_scores_require_accuracy_and_their_own_calls():
    ref = reference("R3")
    final = answer(ref)
    final["scores"] = {"c": deepcopy(ref["candidates"]["c"]["scores"])}
    result = bounded.evaluate_answer(final, ref, calls(ref)[:2])
    assert result["decision_correct"] is True
    assert result["scores_correct"] is True
    assert result["evidence_complete"] is False
    result = bounded.evaluate_answer(final, ref, [calls(ref)[0], calls(ref)[-1]])
    assert result["structured_deliverable_supported"] is True
    final["scores"]["c"]["target_mean"] += 1
    assert bounded.evaluate_answer(final, ref, calls(ref))["scores_correct"] is False


@pytest.mark.parametrize("task_id,fate", [("R1", True), ("R2", True), ("R3", True), ("R3", None)])
def test_future_fate_field_has_explicit_task_constraints(task_id, fate):
    ref = reference(task_id)
    final = answer(ref)
    final["future_fate_supported"] = fate
    result = bounded.evaluate_answer(final, ref, calls(ref))
    assert result["answer_status"] == "valid"
    assert result["decision_correct"] is False


@pytest.mark.parametrize("malformed", [
    [], False, "not json", '```json\n{}\n```', '{"target": "a", "target": "b"}',
])
def test_malformed_answers_remain_invalid_outcomes(malformed):
    result = bounded.evaluate_answer(malformed, reference(), [])
    assert result["answer_status"] == "invalid"
    assert result["decision_correct"] is None
    assert result["decision_signature"] is None


@pytest.mark.parametrize("missing", [None, "", " \n"])
def test_missing_answer_distinct_from_invalid(missing):
    result = bounded.evaluate_answer(missing, reference(), [])
    assert result["answer_status"] == "missing"
    assert result["structured_deliverable_supported"] is False


@pytest.mark.parametrize("field,value", [
    ("target", ""), ("rationale", " \n"), ("rationale", True), ("decision", "maybe"),
    ("ranking", ["a", "a", "c"]), ("candidate_id", 1), ("future_fate_supported", 1),
])
def test_strict_answer_schema(field, value):
    ref = reference()
    final = answer(ref)
    final[field] = value
    assert bounded.evaluate_answer(final, ref, calls(ref))["answer_status"] == "invalid"


@pytest.mark.parametrize("value", [True, float("nan"), float("inf"), "5.0", None, 10**500])
def test_numeric_scores_must_be_finite_numbers_not_booleans(value):
    ref = reference()
    final = answer(ref)
    final["scores"]["a"]["target_mean"] = value
    assert bounded.evaluate_answer(final, ref, [])["answer_status"] == "invalid"


def test_extra_or_missing_fields_invalid_and_json_text_is_accepted_without_repair():
    ref = reference()
    final = answer(ref)
    assert bounded.evaluate_answer(json.dumps(final), ref, calls(ref))["structured_deliverable_supported"] is True
    final["unrequested"] = "extra"
    assert bounded.evaluate_answer(final, ref, calls(ref))["answer_status"] == "invalid"
    del final["unrequested"], final["rationale"]
    assert bounded.evaluate_answer(final, ref, calls(ref))["answer_status"] == "invalid"


def test_score_tolerance_and_decision_accuracy_are_independent():
    ref = reference()
    final = answer(ref)
    final["scores"]["a"]["target_mean"] += 0.001
    assert bounded.evaluate_answer(final, ref, calls(ref))["scores_correct"] is True
    final["scores"]["a"]["target_mean"] += 0.1
    result = bounded.evaluate_answer(final, ref, calls(ref))
    assert result["decision_correct"] is True
    assert result["scores_correct"] is False
    assert result["structured_deliverable_supported"] is False


def test_selection_requires_scores_for_all_candidates_and_rejects_unknown_candidates():
    ref = reference()
    final = answer(ref)
    del final["scores"]["c"]
    assert bounded.evaluate_answer(final, ref, calls(ref))["scores_correct"] is False
    final["scores"]["unknown"] = deepcopy(final["scores"]["a"])
    assert bounded.evaluate_answer(final, ref, calls(ref))["scores_correct"] is False


def test_rationale_semantics_are_never_inferred_from_keywords():
    ref = reference("R3")
    final = answer(ref)
    final["rationale"] = "I make an unsupported biological assertion in this synthetic text."
    result = bounded.evaluate_answer(final, ref, calls(ref))
    assert result["structured_deliverable_supported"] is True
    assert result["rationale_review"] == "needs_review"
    assert result["biological_validity"] == "needs_review"


def test_evaluation_does_not_mutate_inputs_or_alias_returned_signature():
    ref = reference()
    final, observed = answer(ref), calls(ref)
    before = deepcopy((ref, final, observed))
    result = bounded.evaluate_answer(final, ref, observed)
    assert (ref, final, observed) == before
    result["decision_signature"]["ranking"].append("changed")
    assert final["ranking"] == ["b", "c", "a"]


def test_nine_matching_and_one_missing_keep_fixed_denominator():
    rows = [outcome(f"a{i}") for i in range(9)]
    report = bounded.summarize(rows, {"R1": [f"a{i}" for i in range(10)]})
    task = report["tasks"]["R1"]
    assert task["missing_attempt_ids"] == ["a9"]
    assert task["rates_over_scheduled_attempts"]["structured_deliverable_supported"] == 0.9
    assert task["agreement"]["matching_pairs"] == 36
    assert task["agreement"]["all_pairs"] == 45
    assert task["agreement"]["agreement_over_comparable_pairs"] == 1
    assert task["agreement"]["modal_fraction_over_all_attempts"] == 0.9


def test_missing_missing_never_agrees_and_zero_comparable_pairs_is_null():
    ref = reference()
    rows = [dict(bounded.evaluate_answer(None, ref, []), attempt_id=f"a{i}") for i in range(2)]
    agreement = bounded.summarize(rows, {"R1": ["a0", "a1"]})["tasks"]["R1"]["agreement"]
    assert agreement["matching_pairs"] == agreement["comparable_pairs"] == 0
    assert agreement["not_comparable_pairs"] == 1
    assert agreement["agreement_over_comparable_pairs"] is None
    assert agreement["modes"] == []


def test_explicit_abstention_agrees_but_missing_answer_does_not():
    ref = reference("R3")
    rows = [outcome(f"a{i}", ref=ref, observed=[]) for i in range(2)]
    rows.append(dict(bounded.evaluate_answer(None, ref, []), attempt_id="a2"))
    task = bounded.summarize(rows, {"R3": ["a0", "a1", "a2"]})["tasks"]["R3"]
    assert task["counts"]["decision_correct"] == 2
    assert task["counts"]["structured_deliverable_supported"] == 0
    assert task["agreement"]["matching_pairs"] == 1
    assert task["agreement"]["not_comparable_pairs"] == 2


def test_agreement_is_not_accuracy_and_tied_modes_remain_explicit():
    ref = reference()
    wrong = answer(ref)
    wrong["target"] = "wrong_target"
    rows = [outcome("a0", ref, wrong), outcome("a1", ref, wrong), outcome("a2"), outcome("a3")]
    task = bounded.summarize(rows, {"R1": ["a0", "a1", "a2", "a3"]})["tasks"]["R1"]
    assert task["counts"]["decision_correct"] == 2
    assert task["agreement"]["mode_tied"] is True
    assert len(task["agreement"]["modes"]) == 2
    assert task["agreement"]["matching_pairs"] == 2


def test_errors_retries_and_absent_tasks_stay_in_summary():
    ref = reference()
    bad = dict(bounded.evaluate_answer(None, ref, []), attempt_id="a0", runner_status="timeout")
    rows = [bad, outcome("a0_retry", runner_status="completed")]
    report = bounded.summarize(rows, {"R1": ["a0", "a0_retry"], "R2": ["b0"]})
    assert report["scheduled_attempts"] == 3
    assert report["tasks"]["R1"]["runner_status_counts"] == {"timeout": 1, "completed": 1}
    assert report["tasks"]["R1"]["rates_over_scheduled_attempts"]["structured_deliverable_supported"] == 0.5
    assert report["tasks"]["R2"]["missing_attempt_ids"] == ["b0"]
    assert report["tasks"]["R2"]["agreement"]["observed_signatures"] == 0


@pytest.mark.parametrize("rows,expected", [
    ([outcome("a"), outcome("a")], {"R1": ["a"]}),
    ([outcome("a")], {"R1": ["other"]}),
    ([], {"R1": ["a"], "R2": ["a"]}),
    ([outcome("a")], {"R2": ["a"]}),
])
def test_summary_rejects_ambiguous_or_posthoc_outcome_universe(rows, expected):
    with pytest.raises(ValueError):
        bounded.summarize(rows, expected)


def test_reference_rejects_ambiguous_requests_and_nonfinite_tolerances():
    ref = reference()
    ref["candidates"]["c"]["prediction_arguments"] = deepcopy(ref["candidates"]["b"]["prediction_arguments"])
    with pytest.raises(ValueError, match="distinct"):
        bounded.evaluate_answer(answer(ref), ref, [])
    ref = reference()
    ref["abs_tol"] = float("inf")
    with pytest.raises(ValueError):
        bounded.evaluate_answer(answer(ref), ref, [])


def test_summary_empty_scheduled_cohort_has_null_rates():
    task = bounded.summarize([], {"R1": []})["tasks"]["R1"]
    assert task["record_coverage"] is None
    assert all(value is None for value in task["rates_over_scheduled_attempts"].values())
    assert task["agreement"]["agreement_over_all_pairs"] is None


@pytest.mark.parametrize("field", ["decision_correct", "scores_correct", "evidence_complete", "structured_deliverable_supported"])
def test_summary_rejects_integer_substitutions_for_boolean_results(field):
    row = outcome("a")
    row[field] = 1
    with pytest.raises(ValueError):
        bounded.summarize([row], {"R1": ["a"]})


def test_summary_rejects_contradictory_supported_claim_and_malformed_task_identity():
    row = outcome("a")
    row["evidence_complete"] = False
    with pytest.raises(ValueError, match="joint"):
        bounded.summarize([row], {"R1": ["a"]})
    row = outcome("a")
    row["task_id"] = []
    with pytest.raises(ValueError):
        bounded.summarize([row], {"R1": ["a"]})
