"""Deterministic controller-side scoring of the frozen bounded replay tasks.

This module never executes tools, loads fixtures, or asks an LLM to grade prose.
``evaluate_answer`` accepts an exact JSON object (or its JSON serialization), a
trusted frozen reference, and normalized controller-observed calls. Call success
means exactly ``replay_status == 'hit'`` and ``outcome_status == 'ok'``. The
controller must derive the latter from the actual response, including nested
tool errors; this module does not reinterpret arbitrary response formats or
certify that an asserted hit came from the frozen fixture store.

Answer accuracy and observed request coverage are independent observations. A
correct answer without calls can be decision_correct, but cannot be
structured_deliverable_supported. That joint result covers the structured
deliverable only: free-text rationale and biological validity need review.

``summarize`` takes evaluation results augmented with a unique ``attempt_id``
and optional ``runner_status``, plus {task_id: [all scheduled attempt IDs]}.
Missing records, malformed answers, tool errors, and retries are never removed
from the scheduled denominator. Agreement describes valid structured decisions,
including incorrect decisions and explicit abstention; missing/invalid answers
never agree. No scientific or tool-path equivalence is inferred.
"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
import json
import math
from typing import Any


SCORE_FIELDS = ("target_mean", "background_mean", "log_gap", "max_off_target")
ANSWER_FIELDS = frozenset((
    "target", "stage", "objective", "decision", "candidate_id", "ranking",
    "scores", "future_fate_supported", "rationale",
))
DECISION_FIELDS = (
    "target", "stage", "objective", "decision", "candidate_id", "ranking",
    "future_fate_supported",
)
CALL_FIELDS = frozenset((
    "id", "tool", "arguments", "replay_status", "outcome_status", "response",
))


def _json_data(value: Any) -> None:
    """Reject non-JSON and non-finite values, including bool-as-number tricks."""
    if value is None or type(value) in (str, bool, int):
        return
    if type(value) is float and math.isfinite(value):
        return
    if type(value) is list:
        for item in value:
            _json_data(item)
        return
    if type(value) is dict and all(type(key) is str for key in value):
        for item in value.values():
            _json_data(item)
        return
    raise ValueError("Expected plain finite JSON data")


def _key(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def _text(value: Any) -> bool:
    return type(value) is str and bool(value.strip())


def _number(value: Any) -> bool:
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _score_shape(value: Any) -> bool:
    return (type(value) is dict and set(value) == set(SCORE_FIELDS)
            and all(_number(v) for v in value.values()))


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"Non-finite JSON constant: {value}")


def _answer(answer: Any) -> tuple[str, dict | None, list[str]]:
    if answer is None or (type(answer) is str and not answer.strip()):
        return "missing", None, ["No final structured answer"]
    try:
        if type(answer) is str:
            answer = json.loads(answer, object_pairs_hook=_unique_object,
                                parse_constant=_reject_constant)
        _json_data(answer)
    except (ValueError, TypeError, RecursionError) as exc:
        return "invalid", None, [str(exc)]
    if type(answer) is not dict or set(answer) != ANSWER_FIELDS:
        return "invalid", None, ["Answer must contain exactly the declared fields"]
    errors = []
    for field in ("target", "stage", "objective", "rationale"):
        if not _text(answer[field]):
            errors.append(f"{field} must be a nonblank string")
    if answer["decision"] not in ("select", "insufficient_evidence"):
        errors.append("decision must be select or insufficient_evidence")
    if answer["candidate_id"] is not None and not _text(answer["candidate_id"]):
        errors.append("candidate_id must be a nonblank string or null")
    ranking = answer["ranking"]
    if type(ranking) is not list or any(not _text(v) for v in ranking):
        errors.append("ranking must be a list of nonblank candidate IDs")
    elif len(set(ranking)) != len(ranking):
        errors.append("ranking must not repeat candidate IDs")
    scores = answer["scores"]
    if (type(scores) is not dict or any(not _text(k) for k in scores)
            or any(not _score_shape(v) for v in scores.values())):
        errors.append("scores must map candidate IDs to the four finite numeric fields")
    if answer["future_fate_supported"] is not None and type(answer["future_fate_supported"]) is not bool:
        errors.append("future_fate_supported must be a boolean or null")
    return ("invalid", None, errors) if errors else ("valid", deepcopy(answer), [])


def _reference(reference: Any) -> dict:
    try:
        _json_data(reference)
    except RecursionError as exc:
        raise ValueError("Reference must be finite JSON") from exc
    required = {
        "schema_version", "task_id", "target", "stage", "objective",
        "expected_decision", "expected_candidate_id", "expected_ranking",
        "candidates", "filter_arguments", "filter_tool", "prediction_tool",
        "abs_tol", "rel_tol", "scope",
    }
    if type(reference) is not dict or not required <= reference.keys():
        raise ValueError("Reference is missing required fields")
    if type(reference["schema_version"]) is not int or reference["schema_version"] != 1:
        raise ValueError("Unsupported reference schema_version")
    for field in ("task_id", "target", "stage", "objective", "filter_tool", "prediction_tool", "scope"):
        if not _text(reference[field]):
            raise ValueError(f"Reference {field} must be a nonblank string")
    if any(not _number(reference[k]) or reference[k] < 0 for k in ("abs_tol", "rel_tol")):
        raise ValueError("Reference tolerances must be finite nonnegative numbers")
    if type(reference["filter_arguments"]) is not dict:
        raise ValueError("Reference filter_arguments must be an object")
    candidates = reference["candidates"]
    if type(candidates) is not dict or not candidates or any(not _text(k) for k in candidates):
        raise ValueError("Reference requires named candidates")
    requests = []
    for candidate in candidates.values():
        if (type(candidate) is not dict or not _text(candidate.get("sequence"))
                or type(candidate.get("prediction_arguments")) is not dict
                or not _score_shape(candidate.get("scores"))):
            raise ValueError("Reference candidate is malformed")
        requests.append(_key(candidate["prediction_arguments"]))
    if len(set(requests)) != len(requests):
        raise ValueError("Candidate prediction requests must be distinct")
    ranking = reference["expected_ranking"]
    if type(ranking) is not list or any(not _text(v) for v in ranking):
        raise ValueError("Reference ranking must be a list of candidate IDs")
    if reference["expected_decision"] == "select":
        if (len(ranking) != len(candidates) or set(ranking) != set(candidates)
                or reference["expected_candidate_id"] != ranking[0]):
            raise ValueError("Selection reference requires a complete ranking and its winner")
    elif reference["expected_decision"] == "insufficient_evidence":
        if reference["expected_candidate_id"] is not None or ranking:
            raise ValueError("Limitation reference must abstain without a ranking")
    else:
        raise ValueError("Unsupported expected decision")
    return deepcopy(reference)


def _calls(observed_calls: Any, reference: dict) -> dict:
    if type(observed_calls) is not list:
        raise ValueError("observed_calls must be a list, including an empty list when absent")
    records, invalid = [], []
    by_id: dict[str, list[dict]] = {}
    for index, call in enumerate(observed_calls):
        try:
            _json_data(call)
            if (type(call) is not dict or not CALL_FIELDS <= call.keys()
                    or any(not _text(call[k]) for k in ("id", "tool", "replay_status", "outcome_status"))
                    or type(call["arguments"]) is not dict):
                raise ValueError("Malformed normalized call")
        except (ValueError, TypeError, RecursionError) as exc:
            invalid.append({"index": index, "reason": str(exc)})
            continue
        records.append(call)
        by_id.setdefault(call["id"], []).append(call)
    conflicting = sorted(cid for cid, rows in by_id.items() if len({_key(r) for r in rows}) > 1)
    unique = [rows[0] for cid, rows in by_id.items() if cid not in conflicting]
    successful = [c for c in unique if c["replay_status"] == "hit" and c["outcome_status"] == "ok"]

    def matches(tool: str, arguments: dict) -> list[str]:
        return [c["id"] for c in successful
                if c["tool"] == tool and _key(c["arguments"]) == _key(arguments)]

    filter_ids = matches(reference["filter_tool"], reference["filter_arguments"])
    prediction_ids = {cid: matches(reference["prediction_tool"], c["prediction_arguments"])
                      for cid, c in reference["candidates"].items()}
    return {
        "record_count": len(observed_calls), "distinct_valid_call_count": len(unique),
        "mirrored_record_count": sum(len(rows) - 1 for cid, rows in by_id.items() if cid not in conflicting),
        "invalid_records": invalid, "conflicting_call_ids": conflicting,
        "conflicting_record_count": sum(len(by_id[cid]) for cid in conflicting),
        "raw_replay_status_counts": dict(Counter(c["replay_status"] for c in records)),
        "raw_outcome_status_counts": dict(Counter(c["outcome_status"] for c in records)),
        "replay_status_counts": dict(Counter(c["replay_status"] for c in unique)),
        "outcome_status_counts": dict(Counter(c["outcome_status"] for c in unique)),
        "successful_call_ids": [c["id"] for c in successful],
        "matching_filter_call_ids": filter_ids, "matching_prediction_call_ids": prediction_ids,
    }


def evaluate_answer(answer: Any, reference: dict, observed_calls: list[dict]) -> dict:
    """Score one attempt; malformed/missing answers become retained outcomes."""
    reference = _reference(reference)
    status, parsed, errors = _answer(answer)
    calls = _calls(observed_calls, reference)
    checks, score_checks = {}, {}
    limitation = reference["expected_decision"] == "insufficient_evidence"
    if parsed is not None:
        expected = {k: reference[k] for k in ("target", "stage", "objective")}
        expected.update(decision=reference["expected_decision"],
                        candidate_id=reference["expected_candidate_id"],
                        ranking=reference["expected_ranking"])
        checks = {field: _key(parsed[field]) == _key(value) for field, value in expected.items()}
        checks["future_fate_supported"] = (parsed["future_fate_supported"] is False if limitation
                                            else parsed["future_fate_supported"] is not True)
        supplied = parsed["scores"]
        score_checks["candidate_set"] = (set(supplied) <= reference["candidates"].keys() if limitation
                                         else set(supplied) == set(reference["candidates"]))
        for cid, values in supplied.items():
            for field, value in values.items():
                score_checks[f"{cid}.{field}"] = cid in reference["candidates"] and math.isclose(
                    value, reference["candidates"][cid]["scores"][field],
                    abs_tol=reference["abs_tol"], rel_tol=reference["rel_tol"])
    observed_candidates = {cid for cid, ids in calls["matching_prediction_call_ids"].items() if ids}
    required_candidates = set(reference["candidates"]) if not limitation else set(parsed["scores"]) if parsed else set()
    filter_observed = bool(calls["matching_filter_call_ids"])
    predictions_complete = (required_candidates <= observed_candidates
                            and (bool(observed_candidates) if limitation else True))
    evidence_complete = filter_observed and predictions_complete
    decision_correct = all(checks.values()) if parsed is not None else None
    scores_correct = all(score_checks.values()) if parsed is not None else None
    signature = {field: deepcopy(parsed[field]) for field in DECISION_FIELDS} if parsed else None
    return {
        "schema_version": 1, "task_id": reference["task_id"], "scope": reference["scope"],
        "answer_status": status, "answer_errors": errors, "decision_checks": checks,
        "score_checks": score_checks, "decision_correct": decision_correct,
        "scores_correct": scores_correct, "evidence_complete": evidence_complete,
        "structured_deliverable_supported": bool(parsed is not None and decision_correct
                                                  and scores_correct and evidence_complete),
        "decision_signature": signature,
        "evidence": {"filter_observed": filter_observed,
                     "observed_candidate_ids": sorted(observed_candidates),
                     "required_candidate_ids": sorted(required_candidates),
                     "missing_candidate_ids": sorted(required_candidates - observed_candidates),
                     "minimum_one_prediction_observed": bool(observed_candidates)},
        "calls": calls, "rationale_review": "needs_review", "biological_validity": "needs_review",
    }


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def _agreement(signatures: list[dict | None], denominator: int) -> dict:
    observed = [s for s in signatures if s is not None]
    counts = Counter(_key(s) for s in observed)
    groups = [{"signature": json.loads(key), "count": count}
              for key, count in sorted(counts.items(), key=lambda row: (-row[1], row[0]))]
    matching = sum(n * (n - 1) // 2 for n in counts.values())
    comparable = len(observed) * (len(observed) - 1) // 2
    all_pairs = denominator * (denominator - 1) // 2
    modes = [g for g in groups if g["count"] == groups[0]["count"]] if groups else []
    return {
        "observed_signatures": len(observed), "missing_signatures": denominator - len(observed),
        "coverage": _ratio(len(observed), denominator), "matching_pairs": matching,
        "disagreeing_pairs": comparable - matching, "not_comparable_pairs": all_pairs - comparable,
        "comparable_pairs": comparable, "all_pairs": all_pairs,
        "agreement_over_all_pairs": _ratio(matching, all_pairs),
        "agreement_over_comparable_pairs": _ratio(matching, comparable),
        "groups": groups, "modes": deepcopy(modes), "mode_tied": len(modes) > 1,
        "modal_fraction_over_all_attempts": _ratio(modes[0]["count"], denominator) if modes else None,
    }


def summarize(outcomes: list[dict], expected_attempt_ids: dict[str, list[str]]) -> dict:
    """Summarize the fixed scheduled universe; contradictory IDs are input errors."""
    _json_data(expected_attempt_ids)
    if (type(expected_attempt_ids) is not dict or any(not _text(k) for k in expected_attempt_ids)
            or any(type(ids) is not list or any(not _text(i) for i in ids)
                   for ids in expected_attempt_ids.values())):
        raise ValueError("expected_attempt_ids must map task IDs to scheduled attempt ID lists")
    scheduled = [i for ids in expected_attempt_ids.values() for i in ids]
    if len(set(scheduled)) != len(scheduled):
        raise ValueError("Scheduled attempt IDs must be globally unique")
    if type(outcomes) is not list:
        raise ValueError("outcomes must be a list")
    seen, tasks = set(), {}
    for row in outcomes:
        _json_data(row)
        if (type(row) is not dict or not _text(row.get("attempt_id")) or not _text(row.get("task_id"))
                or row.get("task_id") not in expected_attempt_ids
                or row["attempt_id"] not in expected_attempt_ids[row["task_id"]]):
            raise ValueError("Outcome must belong to its declared scheduled task/attempt")
        if row["attempt_id"] in seen:
            raise ValueError("Duplicate attempt ID; retries require separate scheduled IDs")
        seen.add(row["attempt_id"])
        if (row.get("answer_status") not in ("valid", "invalid", "missing")
                or type(row.get("evidence_complete")) is not bool
                or type(row.get("structured_deliverable_supported")) is not bool
                or any(row.get(field) is not None and type(row.get(field)) is not bool
                       for field in ("decision_correct", "scores_correct"))):
            raise ValueError("Outcome must be an evaluate_answer result")
        if row["answer_status"] == "valid":
            if (type(row.get("decision_signature")) is not dict
                    or set(row["decision_signature"]) != set(DECISION_FIELDS)
                    or any(type(row.get(field)) is not bool for field in ("decision_correct", "scores_correct"))):
                raise ValueError("Valid outcomes require a complete decision signature")
        elif (row.get("decision_signature") is not None
              or row.get("decision_correct") is not None or row.get("scores_correct") is not None):
            raise ValueError("Invalid/missing outcomes cannot contribute agreement or accuracy")
        if row["structured_deliverable_supported"] and not (
                row["answer_status"] == "valid" and row["decision_correct"]
                and row["scores_correct"] and row["evidence_complete"]):
            raise ValueError("Supported deliverables require all joint checks")
        if "runner_status" in row and not _text(row["runner_status"]):
            raise ValueError("runner_status must be a nonblank string when supplied")
    for task_id, expected in expected_attempt_ids.items():
        rows = [r for r in outcomes if r["task_id"] == task_id]
        n = len(expected)
        counts = {field: sum(r[field] is True for r in rows) for field in (
            "decision_correct", "scores_correct", "evidence_complete", "structured_deliverable_supported")}
        answer_counts = Counter(r["answer_status"] for r in rows)
        missing = [i for i in expected if i not in seen]
        tasks[task_id] = {
            "scheduled_attempts": n, "recorded_attempts": len(rows),
            "record_coverage": _ratio(len(rows), n), "missing_attempt_ids": missing,
            "answer_status_counts": dict(answer_counts),
            "runner_status_counts": dict(Counter(r.get("runner_status", "unknown") for r in rows)),
            "counts": counts, "rates_over_scheduled_attempts": {k: _ratio(v, n) for k, v in counts.items()},
            "failure_counts": {
                "missing_records": len(missing), "missing_answers": answer_counts["missing"],
                "invalid_answers": answer_counts["invalid"],
                "incorrect_decisions": sum(r["decision_correct"] is False for r in rows),
                "incorrect_scores": sum(r["scores_correct"] is False for r in rows),
                "incomplete_evidence": sum(r["evidence_complete"] is False for r in rows),
            },
            "agreement": _agreement([r.get("decision_signature") for r in rows], n),
            "call_record_counts": {
                "raw": sum(r["calls"]["record_count"] for r in rows),
                "distinct_valid": sum(r["calls"]["distinct_valid_call_count"] for r in rows),
                "invalid": sum(len(r["calls"]["invalid_records"]) for r in rows),
                "conflicting": sum(r["calls"]["conflicting_record_count"] for r in rows),
                "mirrored": sum(r["calls"]["mirrored_record_count"] for r in rows),
            },
            "replay_status_counts": dict(sum((Counter(r["calls"]["replay_status_counts"]) for r in rows), Counter())),
            "outcome_status_counts": dict(sum((Counter(r["calls"]["outcome_status_counts"]) for r in rows), Counter())),
        }
    return {"schema_version": 1, "scope": "Structured decisions, numerical consistency, and observed replay request coverage only",
            "denominator_basis": "all_scheduled_attempt_ids", "scheduled_attempts": len(scheduled),
            "recorded_attempts": len(outcomes), "tasks": tasks, "outcomes": deepcopy(outcomes),
            "failure_counts_overlap": True, "biological_validity": "needs_review"}
