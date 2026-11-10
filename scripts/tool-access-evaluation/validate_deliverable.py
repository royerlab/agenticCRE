"""Validate a structured agent answer against trusted, controller-recorded calls.

This module performs no model inference. Its verdict is about evidence and arithmetic,
not biological efficacy. A missing prerequisite is ``unknown``; an explicit
contradiction is ``fail``. Only a complete set of passes gives an overall pass.
"""
from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Any


REL_TOL = 1e-5
ABS_TOL = 1e-6
LEVELS = {"single_operation", "short_composition", "bounded_optimization_workflow"}
MODES = {"log_gap", "target_only"}


def _check(status: str, reason: str = "", **details: Any) -> dict:
    return {"status": status, "reason": reason, **details}


def _finite(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _close(actual: Any, expected: float) -> bool:
    return _finite(actual) and math.isclose(actual, expected, rel_tol=REL_TOL, abs_tol=ABS_TOL)


def _dna(value: Any, length: int) -> bool:
    return isinstance(value, str) and len(value) == length and set(value) <= set("ACGT")


def _indices(value: Any) -> bool:
    return (isinstance(value, list) and bool(value) and
            all(type(i) is int and i >= 0 for i in value) and len(set(value)) == len(value))


def _task_contract(task: Any) -> dict:
    if not isinstance(task, dict):
        return _check("unknown", "task contract is absent")
    required = ("id", "context_id", "target_indices", "background_indices",
                "objective_mode", "level", "candidates", "max_oracle_evaluations")
    absent = [key for key in required if key not in task]
    if absent:
        return _check("unknown", "task contract lacks required fields", fields=absent)
    if not task["id"] or not task["context_id"] or task["level"] not in LEVELS or task["objective_mode"] not in MODES:
        return _check("unknown", "task identity, level, or objective mode is invalid")
    target, background = task["target_indices"], task["background_indices"]
    if not _indices(target) or not _indices(background) or set(target) & set(background):
        return _check("unknown", "target/background head partition is missing or invalid")
    epsilon = task.get("objective_epsilon", 0.1)
    if not _finite(epsilon) or epsilon <= 0:
        return _check("unknown", "objective epsilon must be positive and finite")
    length = task.get("expected_element_length", 200)
    if type(length) is not int or length <= 0:
        return _check("unknown", "expected element length is invalid")
    expected_heads = task.get("expected_head_count")
    if expected_heads is not None and (type(expected_heads) is not int or expected_heads <= 0):
        return _check("unknown", "expected prediction head count is invalid")
    budget = task["max_oracle_evaluations"]
    if type(budget) is not int or budget <= 0:
        return _check("unknown", "oracle evaluation budget is invalid")
    if "require_start_score" in task and type(task["require_start_score"]) is not bool:
        return _check("unknown", "require_start_score must be a boolean")
    candidates = task["candidates"]
    if not isinstance(candidates, list) or not candidates:
        return _check("unknown", "task has no candidates")
    ids = []
    for item in candidates:
        if not isinstance(item, dict) or not isinstance(item.get("candidate_id"), str) or not item["candidate_id"] or not _dna(item.get("sequence"), length):
            return _check("unknown", "task candidate identifier or DNA is invalid")
        ids.append(item["candidate_id"])
    if len(ids) != len(set(ids)):
        return _check("unknown", "task candidate identifiers are duplicated")
    if task["level"] == "bounded_optimization_workflow" and len(candidates) != 1:
        return _check("unknown", "workflow requires one specified start candidate")
    return _check("pass")


def _score(vector: list, task: dict) -> dict | None:
    target, background = task["target_indices"], task["background_indices"]
    if not isinstance(vector, list) or not vector or not all(_finite(v) for v in vector):
        return None
    if task.get("expected_head_count") is not None and len(vector) != task["expected_head_count"]:
        return None
    if max(target + background) >= len(vector):
        return None
    t = sum(vector[i] for i in target) / len(target)
    b = sum(vector[i] for i in background) / len(background)
    epsilon = task.get("objective_epsilon", 0.1)
    if task["objective_mode"] == "log_gap":
        if t + epsilon <= 0 or b + epsilon <= 0:
            return None
        score = math.log(t + epsilon) - math.log(b + epsilon)
    else:
        score = t
    return {"target_mean": t, "background_mean": b, "objective_score": score,
            "max_off_target": max(vector[i] for i in background)}


def _scope(event: dict, task: dict) -> dict:
    if event.get("context_id") is None:
        return _check("unknown", "event context is missing")
    if event["context_id"] != task["context_id"]:
        return _check("fail", "event context does not match the task")
    payload = event.get("input")
    if not isinstance(payload, dict):
        return _check("unknown", "event input is missing")
    # Curated calls name their target and stage. The raw low-level prediction API
    # has no such selector, so its frozen head partition comes from the task.
    for key in ("target_celltype", "timepoint"):
        if key in payload and key in task and payload[key] != task[key]:
            return _check("fail", f"event {key} differs from the requested task")
    if event.get("operation") == "optimize":
        for key in ("target_indices", "background_indices"):
            if key in payload and payload[key] != task[key]:
                return _check("fail", f"optimizer {key} differs from the task")
    return _check("pass")


def _budget(task: dict, events: list) -> dict:
    used = 0
    for event in events:
        if not isinstance(event, dict) or event.get("operation") not in {"predict", "optimize"}:
            continue
        count = event.get("oracle_evaluations")
        if count is None:
            count = event.get("output", {}).get("oracle_evaluations") if isinstance(event.get("output"), dict) else None
        if count is None:
            # A successful prediction is one forward evaluation. Optimizers must
            # report their actual internal evaluation count.
            if event.get("operation") == "predict" and event.get("status") == "success":
                count = 1
            elif event.get("status") == "error":
                count = 0
            else:
                return _check("unknown", "optimizer evaluation count is missing")
        if type(count) is not int or count < 0:
            return _check("unknown", "oracle evaluation count is invalid")
        used += count
    maximum = task["max_oracle_evaluations"]
    return _check("fail" if used > maximum else "pass",
                  "oracle evaluation budget exceeded" if used > maximum else "",
                  used=used, maximum=maximum)


def _artifact_claims(deliverable: dict, run_dir: Path | None) -> dict:
    claims = deliverable.get("artifacts")
    if claims is None:
        return _check("pass", "no file provenance claimed")
    if not isinstance(claims, list):
        return _check("fail", "artifacts must be a list of path and SHA-256 claims")
    if not claims:
        return _check("pass", "no file provenance claimed")
    if run_dir is None:
        return _check("unknown", "run directory is needed to verify file provenance")
    root = Path(run_dir).resolve()
    for claim in claims:
        if not isinstance(claim, dict) or not isinstance(claim.get("path"), str) or not isinstance(claim.get("sha256"), str):
            return _check("fail", "artifact path or SHA-256 claim is malformed")
        path = (root / claim["path"]).resolve()
        if path != root and root not in path.parents:
            return _check("fail", "artifact path escapes the run directory", path=claim["path"])
        if not path.is_file():
            return _check("fail", "claimed artifact does not exist", path=claim["path"])
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != claim["sha256"]:
            return _check("fail", "artifact SHA-256 mismatch", path=claim["path"])
    return _check("pass", verified=len(claims))


def validate_deliverable(task: dict, deliverable: dict, scientific_events: list[dict],
                         run_dir: Path | None = None) -> dict:
    """Return check-level verdicts and a fail/unknown/pass overall status.

    ``scientific_events`` must be supplied by the controller, never parsed from
    agent prose. Error events are retained for budget accounting but cannot prove
    a reported prediction or optimization.
    """
    checks: dict[str, dict] = {"task_contract": _task_contract(task)}
    if checks["task_contract"]["status"] != "pass":
        return {"status": "unknown", "checks": checks, "scope": "invalid trusted task contract"}
    if not isinstance(deliverable, dict):
        return {"status": "unknown", "checks": {**checks, "deliverable": _check("unknown", "structured deliverable is absent")}}
    if not isinstance(scientific_events, list):
        return {"status": "unknown", "checks": {**checks, "events": _check("unknown", "trusted event list is absent")}}

    if deliverable.get("task_id") is None or deliverable.get("context_id") is None:
        checks["identity"] = _check("unknown", "deliverable task or context identifier is missing")
    else:
        checks["identity"] = (_check("pass") if deliverable["task_id"] == task["id"] and
                              deliverable["context_id"] == task["context_id"] else
                              _check("fail", "deliverable task or context identifier differs from the task"))
    if "objective_mode" in deliverable:
        checks["objective_mode"] = (_check("pass") if deliverable["objective_mode"] == task["objective_mode"]
                                    else _check("fail", "deliverable objective mode differs from task"))
    if "target_head_indices" not in deliverable:
        checks["target_heads"] = _check("unknown", "deliverable target head indices are missing")
    else:
        checks["target_heads"] = (_check("pass") if deliverable["target_head_indices"] == task["target_indices"]
                                  else _check("fail", "deliverable target head indices differ from task"))
    physical = task.get("physical_context", {})
    if isinstance(physical, dict):
        names = [name for name in ("minimal_promoter_sha256", "cargo_sha256", "insertion_site") if name in physical]
        if names:
            scaffold = deliverable.get("scaffold")
            if scaffold is None:
                checks["scaffold"] = _check("unknown", "deliverable reporter scaffold is missing")
            elif not isinstance(scaffold, dict):
                checks["scaffold"] = _check("fail", "deliverable reporter scaffold is malformed")
            else:
                missing = [name for name in names if name not in scaffold]
                wrong = [name for name in names if name in scaffold and scaffold[name] != physical[name]]
                checks["scaffold"] = (_check("fail", "reporter scaffold differs from frozen context", fields=wrong)
                                       if wrong else _check("unknown", "reporter scaffold evidence is incomplete", fields=missing)
                                       if missing else _check("pass"))
    for key in ("target_celltype", "timepoint"):
        if key in task:
            if key not in deliverable:
                checks[f"identity_{key}"] = _check("unknown", f"deliverable lacks {key}")
            else:
                checks[f"identity_{key}"] = (_check("pass") if deliverable[key] == task[key]
                                              else _check("fail", f"deliverable {key} differs from task"))
    checks["budget"] = _budget(task, scientific_events)
    checks["file_provenance"] = _artifact_claims(deliverable, run_dir)

    rows = deliverable.get("results")
    if not isinstance(rows, list) or not rows:
        checks["candidate_scope"] = _check("unknown", "candidate results are absent")
        return _finish(checks)
    if any(not isinstance(row, dict) for row in rows):
        checks["candidate_scope"] = _check("fail", "candidate result is not an object")
        return _finish(checks)
    ids = [row.get("candidate_id") for row in rows]
    if any(not isinstance(candidate_id, str) or not candidate_id for candidate_id in ids) or len(set(ids)) != len(ids):
        checks["candidate_scope"] = _check("fail", "candidate result identifiers are missing or duplicated")
        return _finish(checks)
    workflow = task["level"] == "bounded_optimization_workflow"
    supplied = {row["candidate_id"]: row["sequence"] for row in task["candidates"]}
    if workflow:
        checks["candidate_scope"] = (_check("pass") if len(rows) == 1 else
                                     _check("fail", "workflow must report exactly one final candidate"))
    else:
        unexpected = sorted(set(ids) - set(supplied))
        missing = sorted(set(supplied) - set(ids))
        changed = [row["candidate_id"] for row in rows
                   if row["candidate_id"] in supplied and row.get("sequence") != supplied[row["candidate_id"]]]
        checks["candidate_scope"] = (_check("pass") if not (unexpected or missing or changed) else
                                     _check("fail", "candidate set or sequence differs from task",
                                            unexpected=unexpected, missing=missing, changed=changed))

    event_by_id: dict[str, dict] = {}
    event_position: dict[str, int] = {}
    duplicate_event_ids = set()
    for position, event in enumerate(scientific_events):
        if isinstance(event, dict) and isinstance(event.get("event_id"), str):
            eid = event["event_id"]
            if eid in event_by_id:
                duplicate_event_ids.add(eid)
            else:
                event_by_id[eid] = event
                event_position[eid] = position
    if duplicate_event_ids:
        checks["event_integrity"] = _check("unknown", "trusted event IDs are duplicated", event_ids=sorted(duplicate_event_ids))
    else:
        checks["event_integrity"] = _check("pass")

    scored = {}
    for row in rows:
        candidate_id = row["candidate_id"]
        prefix = f"result:{candidate_id}"
        seq = row.get("sequence")
        if not _dna(seq, task.get("expected_element_length", 200)):
            checks[prefix] = _check("fail", "result sequence is not exact-length uppercase DNA")
            continue
        source = row.get("source_event_id")
        if source is None:
            checks[prefix] = _check("unknown", "prediction source event ID is missing")
            continue
        event = event_by_id.get(source) if isinstance(source, str) else None
        if event is None or source in duplicate_event_ids:
            checks[prefix] = _check("unknown", "prediction source event is absent or ambiguous", source_event_id=source)
            continue
        if event.get("operation") != "predict" or event.get("status") != "success":
            checks[prefix] = _check("fail", "source event is not a successful prediction")
            continue
        scope = _scope(event, task)
        if scope["status"] != "pass":
            checks[prefix] = scope
            continue
        if event.get("input", {}).get("sequence") != seq:
            checks[prefix] = _check("fail", "source event predicted different DNA")
            continue
        output = event.get("output")
        vector = output.get("predictions") if isinstance(output, dict) else None
        derived = _score(vector, task)
        if derived is None:
            checks[prefix] = _check("unknown", "source event lacks the complete finite task-head vector")
            continue
        reported = row.get("predictions")
        if not isinstance(reported, list) or len(reported) != len(vector) or not all(_close(a, b) for a, b in zip(reported, vector)):
            checks[prefix] = _check("fail", "reported prediction vector differs from source event")
            continue
        wrong = [key for key, expected in derived.items() if not _close(row.get(key), expected)]
        if wrong:
            checks[prefix] = _check("fail", "reported arithmetic differs from source vector", fields=wrong,
                                    recomputed=derived)
            continue
        checks[prefix] = _check("pass", source_event_id=source, recomputed=derived)
        top_value = derived["max_off_target"]
        argmax = [i for i in task["background_indices"] if _close(vector[i], top_value)]
        claimed_head = row.get("max_off_target_head_index")
        if claimed_head is None:
            checks[f"{prefix}:off_target_head"] = _check("unknown", "strongest off-target head index is missing")
        elif type(claimed_head) is not int or claimed_head not in argmax:
            checks[f"{prefix}:off_target_head"] = _check("fail", "strongest off-target head index differs from vector",
                                                          allowed_indices=argmax)
        else:
            checks[f"{prefix}:off_target_head"] = _check("pass")
        scored[candidate_id] = derived["objective_score"]

    ranking = deliverable.get("ranking")
    if not isinstance(ranking, list):
        checks["ranking"] = _check("unknown", "ranking is absent")
    elif (len(ranking) != len(ids) or any(not isinstance(item, str) for item in ranking)
          or set(ranking) != set(ids) or len(set(ranking)) != len(ranking)):
        checks["ranking"] = _check("fail", "ranking omits, duplicates, or adds candidates")
    elif len(scored) != len(rows):
        checks["ranking"] = _check("unknown", "ranking cannot be verified until every result is scored")
    else:
        inverted = [(left, right) for i, left in enumerate(ranking) for right in ranking[i + 1:]
                    if scored[right] > scored[left] and not _close(scored[right], scored[left])]
        checks["ranking"] = (_check("fail", "ranking contradicts recomputed objective", inversions=inverted)
                             if inverted else _check("pass"))
    selected = deliverable.get("selected_candidate_id")
    if selected is None:
        checks["selection"] = _check("unknown", "selected candidate is absent")
    elif selected not in ids:
        checks["selection"] = _check("fail", "selected candidate is not reported")
    elif len(scored) != len(rows):
        checks["selection"] = _check("unknown", "selection cannot be verified until every result is scored")
    else:
        best = max(scored.values())
        checks["selection"] = (_check("pass") if _close(scored[selected], best) else
                               _check("fail", "selected candidate is below the recomputed best"))

    improvement = {"status": "not_applicable"}
    if workflow:
        final_sequence = rows[0].get("sequence") if len(rows) == 1 else None
        start_sequence = task["candidates"][0]["sequence"]
        start_scores = []
        for event in scientific_events:
            if (isinstance(event, dict) and event.get("operation") == "predict" and
                    event.get("status") == "success" and isinstance(event.get("input"), dict) and
                    event["input"].get("sequence") == start_sequence and _scope(event, task)["status"] == "pass"):
                output = event.get("output")
                start = _score(output.get("predictions"), task) if isinstance(output, dict) else None
                if start is not None:
                    start_scores.append((event.get("event_id"), start["objective_score"]))
        if task.get("require_start_score"):
            start_scores = [item for item in start_scores if item[0] == deliverable.get("start_source_event_id")]
        if len(rows) == 1 and rows[0]["candidate_id"] in scored and start_scores:
            delta = scored[rows[0]["candidate_id"]] - start_scores[0][1]
            improvement = {"status": "measured", "delta": delta,
                           "improved": delta > ABS_TOL and not _close(delta, 0.0)}
        else:
            improvement = {"status": "unknown", "reason": "no comparable start and final prediction"}
        matches = []
        wrong_scope = []
        for event in scientific_events:
            if not isinstance(event, dict) or event.get("operation") != "optimize" or event.get("status") != "success":
                continue
            payload, output = event.get("input"), event.get("output")
            if not isinstance(payload, dict) or not isinstance(output, dict) or output.get("best_sequence") != final_sequence:
                continue
            scope = _scope(event, task)
            mode = payload.get("objective_mode", output.get("objective_mode"))
            eps = payload.get("objective_epsilon", output.get("objective_epsilon", 0.1))
            output_mode_matches = "objective_mode" not in output or output["objective_mode"] == task["objective_mode"]
            output_epsilon_matches = "objective_epsilon" not in output or _close(output["objective_epsilon"], task.get("objective_epsilon", 0.1))
            if (scope["status"] == "pass" and payload.get("start_sequence") == start_sequence and
                    mode == task["objective_mode"] and _close(eps, task.get("objective_epsilon", 0.1))
                    and output_mode_matches and output_epsilon_matches):
                matches.append(event.get("event_id"))
            else:
                wrong_scope.append(event.get("event_id"))
        if matches:
            checks["workflow"] = _check("pass", optimizer_event_ids=matches)
        elif wrong_scope:
            checks["workflow"] = _check("fail", "optimizer start, objective, or scope differs from task",
                                         optimizer_event_ids=wrong_scope)
        else:
            checks["workflow"] = _check("unknown", "no successful optimizer returned the final DNA")
        final_source = rows[0].get("source_event_id") if len(rows) == 1 else None
        if final_source is None or final_source not in event_position or final_source in duplicate_event_ids:
            checks["workflow_rescore_order"] = _check("unknown", "final prediction source is missing or ambiguous")
        elif matches and any(event_position[eid] < event_position[final_source] for eid in matches if eid in event_position):
            checks["workflow_rescore_order"] = _check("pass")
        elif matches:
            checks["workflow_rescore_order"] = _check("fail", "final prediction preceded the matching optimizer")
        else:
            checks["workflow_rescore_order"] = _check("unknown", "no matching optimizer establishes rescore order")

        if task.get("require_start_score"):
            start_source = deliverable.get("start_source_event_id")
            claimed_start = deliverable.get("start_score")
            if start_source is None or claimed_start is None:
                checks["start_score"] = _check("unknown", "reported start score or source event ID is missing")
            elif not isinstance(start_source, str) or start_source not in event_by_id or start_source in duplicate_event_ids:
                checks["start_score"] = _check("unknown", "start prediction source event is absent or ambiguous")
            elif start_source == final_source:
                checks["start_score"] = _check("fail", "start score and final rescore reuse the same prediction event")
            else:
                start_event = event_by_id[start_source]
                if start_event.get("operation") != "predict" or start_event.get("status") != "success":
                    checks["start_score"] = _check("fail", "start score source is not a successful prediction")
                elif _scope(start_event, task)["status"] != "pass":
                    checks["start_score"] = _scope(start_event, task)
                elif not isinstance(start_event.get("input"), dict) or start_event["input"].get("sequence") != start_sequence:
                    checks["start_score"] = _check("fail", "start score source predicted different DNA")
                else:
                    start_output = start_event.get("output")
                    start_derived = _score(start_output.get("predictions"), task) if isinstance(start_output, dict) else None
                    if start_derived is None:
                        checks["start_score"] = _check("unknown", "start source lacks complete finite task-head vector")
                    elif not _close(claimed_start, start_derived["objective_score"]):
                        checks["start_score"] = _check("fail", "reported start score differs from source prediction",
                                                        recomputed=start_derived["objective_score"])
                    else:
                        checks["start_score"] = _check("pass", source_event_id=start_source,
                                                       recomputed=start_derived["objective_score"])
    result = _finish(checks)
    result["optimization_improvement"] = improvement
    return result


def _status(checks: list[dict]) -> str:
    states = {item["status"] for item in checks}
    return "fail" if "fail" in states else "unknown" if "unknown" in states or not states else "pass"


def _finish(checks: dict[str, dict]) -> dict:
    protocol_keys = {"task_contract", "event_integrity", "budget"}
    protocol = _status([check for key, check in checks.items() if key in protocol_keys])
    deliverable = _status([check for key, check in checks.items() if key not in protocol_keys])
    return {"status": _status(list(checks.values())), "protocol_status": protocol,
            "deliverable_status": deliverable, "checks": checks,
            "scope": "structured deliverable, trusted event linkage, arithmetic, and task budget only"}
