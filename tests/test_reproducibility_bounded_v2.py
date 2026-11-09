"""Synthetic controls for v2 evidence aliases; never live model observations."""

from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
# Behavioral guarantees belong to the explicit maintained entrypoint. Frozen
# source hashes and ordinary-input equivalence are checked in the compat suite.
PATH = ROOT / "scripts/reproducibility/score_bounded_v2_compat.py"
SPEC = importlib.util.spec_from_file_location("bounded_v2_test_scorer", PATH)
score = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(score)
HELPERS = importlib.util.spec_from_file_location("bounded_v2_synthetic_helpers", ROOT / "tests/test_reproducibility_bounded.py")
helpers = importlib.util.module_from_spec(HELPERS)
HELPERS.loader.exec_module(helpers)


def setup():
    ref = helpers.reference()
    ref["full_vector_evidence_aliases"] = []
    for cid, candidate in ref["candidates"].items():
        candidate["prediction_arguments"]["return_full"] = True
        response = {"predictions": [1.0, 2.0, 3.0]}
        ref["full_vector_evidence_aliases"].append({
            "tool": ref["prediction_tool"],
            "arguments": dict(candidate["prediction_arguments"], legacy_scaffold=False),
            "canonical_arguments": deepcopy(candidate["prediction_arguments"]),
            "response_sha256": score.response_digest(response), "vector_length": 3,
            "verification_kind": "verified_default_equivalence", "fixture_id": cid + "-alias",
            "fixture_package_sha256": "a" * 64,
        })
    calls = helpers.calls(ref)
    for call in calls[1:]:
        call["response"] = {"predictions": [1.0, 2.0, 3.0]}
    return ref, calls


def test_verified_alias_matches_evidence_without_mutating_raw_trace_or_v1():
    assert Path(score.__file__).resolve() == PATH
    ref, calls = setup()
    for call in calls[1:]:
        call["arguments"]["legacy_scaffold"] = False
    before = deepcopy(calls)
    assert score.v1.evaluate_answer(helpers.answer(ref), ref, calls)["evidence_complete"] is False
    result = score.evaluate_answer(helpers.answer(ref), ref, calls)
    assert result["structured_deliverable_supported"] is True
    assert result["raw_observed_calls"] == calls == before
    assert len(result["v2_evidence_normalization"]) == 3
    assert all(a["status"] == "normalized" for a in result["v2_evidence_normalization"])


def test_verified_recorded_mcp_text_envelope_is_bound_before_vector_use():
    ref, calls = setup()
    for call, alias in zip(calls[1:], ref["full_vector_evidence_aliases"]):
        call["arguments"]["legacy_scaffold"] = False
        call["response"] = [{"type": "text", "text": json.dumps(call["response"])}]
        alias["response_sha256"] = score.response_digest(call["response"])
    assert score.evaluate_answer(helpers.answer(ref), ref, calls)["evidence_complete"] is True
    calls[-1]["response"][0]["text"] += " "
    assert score.evaluate_answer(helpers.answer(ref), ref, calls)["evidence_complete"] is False


@pytest.mark.parametrize("return_full", [False, None])
def test_summary_only_requests_never_become_full_vector_evidence(return_full):
    ref, calls = setup()
    for call in calls[1:]:
        call["arguments"]["legacy_scaffold"] = False
        if return_full is None:
            del call["arguments"]["return_full"]
        else:
            call["arguments"]["return_full"] = return_full
        call["response"] = {"mean": 2.0}
    result = score.evaluate_answer(helpers.answer(ref), ref, calls)
    assert result["decision_correct"] is True
    assert result["evidence_complete"] is False
    assert result["v2_evidence_normalization"] == []


@pytest.mark.parametrize("change", [
    {"outcome_status": "error"}, {"outcome_status": "unknown"},
    {"replay_status": "cache_miss"}, {"replay_status": "invalid_request"},
])
def test_unsuccessful_calls_are_not_promoted(change):
    ref, calls = setup()
    calls[-1]["arguments"]["legacy_scaffold"] = False
    calls[-1].update(change)
    result = score.evaluate_answer(helpers.answer(ref), ref, calls)
    assert result["evidence_complete"] is False
    assert result["v2_evidence_normalization"] == []


@pytest.mark.parametrize("response", [{"mean": 2.0}, {"predictions": [1.0, 2.0]}, {"predictions": [1.0, 2.0, 4.0]}])
def test_alias_requires_the_actual_frozen_full_response(response):
    ref, calls = setup()
    calls[-1]["arguments"]["legacy_scaffold"] = False
    calls[-1]["response"] = response
    result = score.evaluate_answer(helpers.answer(ref), ref, calls)
    assert result["evidence_complete"] is False
    assert result["v2_evidence_normalization"][0]["status"] == "rejected"


@pytest.mark.parametrize("mutation", [
    lambda a: a["arguments"].update(legacy_scaffold=True),
    lambda a: a["arguments"].update(legacy_scaffold=0),
    lambda a: a["arguments"].update(return_full=False),
    lambda a: a.update(verification_kind="unverified"),
    lambda a: a.update(response_sha256="missing"),
    lambda a: a["arguments"].update(target="other"),
])
def test_reference_cannot_declare_unverified_or_scientifically_different_aliases(mutation):
    ref, calls = setup()
    mutation(ref["full_vector_evidence_aliases"][0])
    with pytest.raises(ValueError):
        score.evaluate_answer(helpers.answer(ref), ref, calls)


def test_accuracy_and_numerical_tolerances_are_unchanged():
    ref, calls = setup()
    for call in calls[1:]:
        call["arguments"]["legacy_scaffold"] = False
    final = helpers.answer(ref)
    final["scores"]["a"]["target_mean"] += 1
    result = score.evaluate_answer(final, ref, calls)
    assert result["evidence_complete"] is True
    assert result["decision_correct"] is True
    assert result["scores_correct"] is False
    assert result["structured_deliverable_supported"] is False


def test_v2_single_fence_extraction_separate_from_strict_format_and_prose_grade():
    ref, calls = setup()
    raw = json.dumps(helpers.answer(ref))
    fenced = "Here is the result.\n```json\n" + raw + "\n```\nFurther ungraded interpretation."
    assert score.v1.evaluate_answer(fenced, ref, calls)["answer_status"] == "invalid"
    result = score.evaluate_answer(fenced, ref, calls)
    assert result["structured_deliverable_supported"] is True
    assert result["v2_answer_extraction"]["status"] == "fenced_json"
    assert result["v2_answer_extraction"]["strict_raw_json_compliance"] is False
    assert result["v2_answer_extraction"]["prose_review"] == "needs_review"
    assert result["raw_final_answer"] == fenced
    assert score.evaluate_answer(raw, ref, calls)["v2_answer_extraction"]["strict_raw_json_compliance"] is True


@pytest.mark.parametrize("text", [
    '```json\n{"a": 1}\n```\n```json\n{"a": 2}\n```',
    '```json\n{"a": 1}\n```\nAlso {"a": 2}',
    '```json\n{"a": 1, "a": 2}\n```',
    '```json\n{"a": NaN}\n```',
    '```json\n{"a": 1,}\n```',
    '```json\n[1, 2]\n```',
    'Leading prose {"a": 1}',
    '```python\n{"a": 1}\n```',
])
def test_extraction_rejects_ambiguity_invalid_json_and_unfrozen_repairs(text):
    assert score.extract_answer(text)["status"] == "invalid"


def test_unlabelled_single_fence_is_supported_but_does_not_coerce_fields():
    ref, calls = setup()
    final = helpers.answer(ref)
    final["scores"]["a"]["target_mean"] = "5.0"
    result = score.evaluate_answer("```\n" + json.dumps(final) + "\n```", ref, calls)
    assert result["v2_answer_extraction"]["status"] == "fenced_json"
    assert result["answer_status"] == "invalid"
    assert result["decision_signature"] is None


def test_extracted_wrong_decision_stays_wrong_and_missingness_stays_missing():
    ref, calls = setup()
    final = helpers.answer(ref)
    final["candidate_id"] = "wrong"
    result = score.evaluate_answer("```json\n" + json.dumps(final) + "\n```", ref, calls)
    assert result["decision_correct"] is False
    missing = score.evaluate_answer(None, ref, [])
    assert missing["answer_status"] == "missing"
    assert missing["v2_answer_extraction"]["strict_raw_json_compliance"] is None


@pytest.mark.parametrize("kind", ["raw", "fenced", "outside"])
def test_excessive_json_nesting_becomes_invalid_outcome_not_summary_abort(kind):
    ref, calls = setup()
    deep = '{"x":' + '[' * 1100 + '0' + ']' * 1100 + '}'
    text = deep if kind == "raw" else '```json\n' + deep + '\n```'
    if kind == "outside":
        text = '```json\n' + json.dumps(helpers.answer(ref)) + '\n```\n' + deep
    result = score.evaluate_answer(text, ref, calls)
    assert result["answer_status"] == "invalid"
    assert result["decision_signature"] is None
    report = score.summarize([dict(result, attempt_id="a0")], {"R1": ["a0", "a1"]})
    assert report["tasks"]["R1"]["agreement"]["comparable_pairs"] == 0


def test_normalization_cannot_erase_conflicting_raw_call_ids():
    ref, calls = setup()
    duplicate = deepcopy(calls[-1])
    duplicate["arguments"]["legacy_scaffold"] = False
    calls.append(duplicate)
    result = score.evaluate_answer(helpers.answer(ref), ref, calls)
    assert result["raw_conflicting_call_ids"] == ["c"]
    assert result["calls"]["conflicting_call_ids"] == ["c"]
    assert result["evidence_complete"] is False
    assert result["structured_deliverable_supported"] is False


def test_literal_backticks_inside_json_string_are_not_extra_fence_delimiters():
    ref, calls = setup()
    final = helpers.answer(ref)
    final["rationale"] = "A literal ``` substring is ordinary JSON string data."
    result = score.evaluate_answer('```json\n' + json.dumps(final) + '\n```', ref, calls)
    assert result["answer_status"] == "valid"
