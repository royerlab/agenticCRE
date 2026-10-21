#!/usr/bin/env python3
"""Offline aggregation of repeated harness cells; reads artifacts only and never launches work.

Manifest example::

    {
      "expected": {"tasks": ["P1"], "arms": ["on", "off"], "replicates": [0, 1, 2], "attempt": 1, "automatic_retries": false},
      "plannedcells": [{"task_id":"P1", "arm":"off", "rep":0, "attempt":1,
        "run_dir":"/study/P1/off/rep0/attempt0001",
        "assessment_path":"/review/P1-off-rep0.json",
        "evaluation_path":"/study/P1/off/rep0/attempt0001/evaluation.json",
        "eligible":true, "exclusion_reason":null}]
    }

Assessment decisions and outcome labels are assessor-supplied. Missing decisions are
reported as missing. Agreement is categorical repeat consistency, not correctness.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path
from typing import Any

DECISION_PATHS = (
    "intended.targets", "intended.stage", "intended.objective",
    "implemented.targets", "implemented.stage", "implemented.objective",
)
PROTOCOL_META_KEYS = (
    "task_prompt_sha256", "common_contract_sha256", "model", "effort",
    "max_turns", "timeout_seconds", "max_budget_usd", "execution_profile",
)
ENV_KEYS = (
    "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT", "MCP_TOOL_TIMEOUT", "MAX_MCP_OUTPUT_TOKENS",
    "AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS",
)


def _read_json(path: Path | None):
    if path is None:
        return None
    try:
        value = json.loads(path.read_text())
    except (OSError, UnicodeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _path(value, base: Path) -> Path | None:
    if not value:
        return None
    path = Path(value)
    return path if path.is_absolute() else base / path


def _value_at(obj: Any, dotted: str):
    value = obj
    for part in dotted.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def _normalized_decision_value(field, value):
    if field.endswith(".targets") and isinstance(value, list):
        return sorted(value, key=_canonical)
    return value


def _canonical(value):
    if value is None:
        return None
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _decision_records(cells):
    rows = [cell for cell in cells if cell.get("decisions")]
    result = {}
    for field in DECISION_PATHS:
        values = [_normalized_decision_value(field, _value_at(cell["decisions"], field)) for cell in rows]
        present = [v for v in values if v is not None]
        counts = Counter(_canonical(v) for v in present)
        pairs = len(present) * (len(present) - 1) // 2
        agreeing_pairs = sum(n * (n - 1) // 2 for n in counts.values())
        result[field] = {
            "observed": len(present),
            "missing": len(cells) - len(present),
            "modal_value": None if not counts else json.loads(max(counts, key=lambda k: (counts[k], k))),
            "modal_count": max(counts.values(), default=0),
            "pairwise_agreement": None if pairs == 0 else agreeing_pairs / pairs,
            "pairwise_comparisons": pairs,
        }
    signatures = []
    for cell in rows:
        decisions = cell["decisions"]
        if all(_value_at(decisions, path) is not None for path in DECISION_PATHS):
            signatures.append(_canonical({key: _normalized_decision_value(key, _value_at(decisions, key))
                                          for key in DECISION_PATHS}))
    counts = Counter(signatures)
    pair_total = len(signatures) * (len(signatures) - 1) // 2
    pair_agree = sum(n * (n - 1) // 2 for n in counts.values())
    result["complete_decision_bundle"] = {
        "observed": len(signatures), "missing": len(cells) - len(signatures),
        "modal_count": max(counts.values(), default=0),
        "pairwise_agreement": None if pair_total == 0 else pair_agree / pair_total,
        "pairwise_comparisons": pair_total,
    }
    sequence_hashes = [_value_at(cell["decisions"], "selected_sequence_sha256") for cell in rows]
    present_hashes = [value for value in sequence_hashes if value is not None]
    hash_counts = Counter(_canonical(value) for value in present_hashes)
    hash_pairs = len(present_hashes) * (len(present_hashes) - 1) // 2
    hash_agree = sum(n * (n - 1) // 2 for n in hash_counts.values())
    result["selected_sequence_sha256"] = {
        "observed": len(present_hashes), "missing": len(cells) - len(present_hashes),
        "modal_value": None if not hash_counts else json.loads(max(hash_counts, key=lambda k: (hash_counts[k], k))),
        "modal_count": max(hash_counts.values(), default=0),
        "pairwise_agreement": None if hash_pairs == 0 else hash_agree / hash_pairs,
        "pairwise_comparisons": hash_pairs,
    }
    return result


def _study_protocol_deviation(run_dir: Path | None, explicit_path: Path | None = None):
    candidates = []
    if explicit_path is not None:
        candidates.append(explicit_path)
    if run_dir is not None:
        candidates.extend(parent / "protocol_deviation.json" for parent in (run_dir, *run_dir.parents))
    seen = set()
    for path in candidates:
        path = path.resolve()
        if path in seen:
            continue
        seen.add(path)
        data = _read_json(path)
        if not data:
            continue
        # Exclude only explicit diagnostic/setup-confounded findings. Ordinary
        # deviation records remain visible for assessor review.
        text = " ".join(str(data.get(key, "")) for key in
                         ("decision", "reason", "analysis_scope", "analysis_eligibility", "status")).lower()
        ineligible = (data.get("protocol_eligible_for_repeat_aggregation") is False
                      or "exclude" in str(data.get("analysis_eligibility", "")).lower()
                      or ("diagnostic" in text and ("do not count" in text or "exclude" in text
                                                    or "diagnostic" in str(data.get("decision", "")).lower()))
                      or "setup-confounded" in text or "setup confounded" in text)
        if ineligible:
            return {"path": str(path), "record": data,
                    "reason": data.get("analysis_eligibility") or data.get("analysis_scope")
                             or data.get("reason") or data.get("decision")}
    return None


def _read_cell(row, base: Path):
    run_dir = _path(row.get("run_dir"), base)
    assessment_path = _path(row.get("assessment_path"), base)
    evaluation_path = _path(row.get("evaluation_path"), base)
    deviation_path = _path(row.get("protocol_deviation_path"), base)
    protocol_deviation = _study_protocol_deviation(run_dir, deviation_path)
    eligible = bool(row.get("eligible", False)) and protocol_deviation is None
    exclusion_reason = row.get("exclusion_reason")
    if protocol_deviation is not None:
        exclusion_reason = exclusion_reason or str(protocol_deviation["reason"])
    meta = _read_json((run_dir / "run_meta.json") if run_dir else None)
    evaluation_candidates = [evaluation_path, (run_dir / "evaluation.json") if run_dir else None]
    evaluation = None
    seen_evaluations = set()
    for candidate in evaluation_candidates:
        if candidate is None or candidate.resolve() in seen_evaluations:
            continue
        seen_evaluations.add(candidate.resolve())
        evaluation = _read_json(candidate)
        if evaluation is not None:
            break
    assessment = _read_json(assessment_path)
    exists_started = meta is not None
    process_state = str((meta or {}).get("status", "unknown")).lower()
    if not exists_started:
        cell_state = "not_started"
    elif process_state in {"running", "submitted", "queued", "planned", "unknown"}:
        cell_state = "pending"
    else:
        cell_state = process_state
    task_outcome = (evaluation or {}).get("task_outcome") or {}
    adequate = task_outcome.get("status")
    if adequate not in {"pass", "fail"}:
        adequate = "pending"
    decisions = assessment.get("decisions") if isinstance(assessment, dict) else None
    outcome_kind = assessment.get("outcome_kind") if isinstance(assessment, dict) else None
    design_completed = assessment.get("requested_design_completed") if isinstance(assessment, dict) else None
    if type(design_completed) is not bool:
        design_completed = None
    cost = (meta or {}).get("total_cost_usd")
    cost_known = isinstance(cost, (int, float)) and not isinstance(cost, bool) and math.isfinite(cost)
    provenance = _read_json((run_dir / "provenance.json") if run_dir else None)
    effective = _read_json((run_dir / "effective_options.json") if run_dir else None)
    signature = None
    if meta is not None and provenance is not None:
        env = meta.get("selected_environment") or {}
        cli = (effective or {}).get("cli_executable") or {}
        signature = {
            "source_sha256": provenance.get("source_sha256"),
            "tasks_sha256": provenance.get("tasks_sha256"),
            **{key: meta.get(key) for key in PROTOCOL_META_KEYS},
            "cli_sha256": cli.get("sha256"),
            "selected_environment": {key: env.get(key) for key in ENV_KEYS},
        }
        if not signature["source_sha256"] or not signature["tasks_sha256"] or not signature["task_prompt_sha256"]:
            signature = None
    return {
        "task_id": row["task_id"], "arm": row["arm"], "rep": row["rep"],
        "attempt": row["attempt"], "eligible": eligible, "excluded": not eligible,
        "exclusion_reason": exclusion_reason, "protocol_deviation": protocol_deviation, "cell_state": cell_state,
        "run_dir": str(run_dir) if run_dir else None,
        "assessment_path": str(assessment_path) if assessment_path else None,
        "evaluation_path": str(evaluation_path) if evaluation_path else None,
        "adequate_response": adequate, "outcome_kind": outcome_kind,
        "requested_design_completed": design_completed,
        "decisions": decisions if isinstance(decisions, dict) else None,
        "cost_known": cost_known, "total_cost_usd": float(cost) if cost_known else None,
        "started": exists_started, "evaluation_tool_summary": (evaluation or {}).get("tool_summary"),
        "compute_summary": row.get("compute_summary"),
        "frozen_protocol_signature": signature,
    }


def _readiness(cells, expected_attempt, automatic_retries):
    started = [cell for cell in cells if cell["started"]]
    observed = [cell["frozen_protocol_signature"] for cell in started]
    complete = [signature for signature in observed if signature is not None]
    if len(complete) > 1 and any(signature != complete[0] for signature in complete[1:]):
        state = "fail"
    elif len(complete) >= 2 and len(complete) == len(observed):
        state = "pass"
    else:
        state = "pending"
    retry_attempts_match = expected_attempt == 1 and all(cell["attempt"] == 1 for cell in cells)
    if automatic_retries is False and retry_attempts_match:
        retry_state = "pass"
    elif automatic_retries is True or not retry_attempts_match:
        retry_state = "fail"
    else:
        retry_state = "pending"
    return {
        "same_frozen_source_and_protocol": {"status": state, "started_cells": len(observed),
                                             "complete_signatures": len(complete)},
        "automatic_retries_disabled": {"status": retry_state, "manifest_setting": automatic_retries,
                                        "expected_attempt": expected_attempt,
                                        "observed_attempts": sorted({c["attempt"] for c in cells})},
    }


def _group_summary(cells, expected_attempt, automatic_retries):
    adequate = Counter(cell["adequate_response"] for cell in cells)
    outcome_kinds = Counter(cell["outcome_kind"] or "missing" for cell in cells)
    design_counts = Counter("missing" if cell["requested_design_completed"] is None else str(cell["requested_design_completed"]).lower()
                            for cell in cells)
    state_counts = Counter(cell["cell_state"] for cell in cells)
    tool_totals = Counter()
    accepted = collected = unresolved = 0
    for cell in cells:
        summary = cell.get("evaluation_tool_summary") or {}
        for category in ("all", "science", "infrastructure", "unknown"):
            for key in ("total", "success", "failure", "pending"):
                tool_totals[f"{category}.{key}"] += int((summary.get(category) or {}).get(key, 0) or 0)
        all_calls = summary.get("all") or {}
        accepted += int(all_calls.get("accepted_async", 0) or 0)
        collected += int(all_calls.get("collected_async", 0) or 0)
        unresolved += int(all_calls.get("uncollected_async", 0) or 0)
    known_cost = sum(cell["total_cost_usd"] for cell in cells if cell["cost_known"])
    started_unknown = sum(cell["started"] and not cell["cost_known"] for cell in cells)
    not_started = sum(not cell["started"] for cell in cells)
    rounds = [c["compute_summary"].get("completed_rounds") for c in cells
              if isinstance(c.get("compute_summary"), dict)
              and isinstance(c["compute_summary"].get("completed_rounds"), (int, float))]
    wall = [c["compute_summary"].get("allocated_wall_seconds") for c in cells
            if isinstance(c.get("compute_summary"), dict)
            and isinstance(c["compute_summary"].get("allocated_wall_seconds"), (int, float))]
    pass_count, fail_count = adequate.get("pass", 0), adequate.get("fail", 0)
    reviewed = pass_count + fail_count
    not_started = state_counts.get("not_started", 0)
    return {
        "cell_count": len(cells), "cell_states": dict(sorted(state_counts.items())),
        "adequate_response": {"pass": pass_count, "fail": fail_count,
                              "pending_review": adequate.get("pending", 0) - not_started,
                              "not_started": not_started,
                              "reviewed_denominator": reviewed,
                              "normalized_pass_rate": None if reviewed == 0 else pass_count / reviewed},
        "outcome_kind_counts": dict(sorted(outcome_kinds.items())),
        "requested_design_completed": {key: design_counts.get(key, 0) for key in ("true", "false", "missing")},
        "tool_calls_from_evaluation": dict(sorted(tool_totals.items())),
        "async_collection": {"accepted": accepted, "collected": collected,
                             "unresolved": unresolved},
        "cost_usd": {"known_sum": known_cost, "started_unknown_count": started_unknown,
                     "not_started_count": not_started},
        "compute": {"completed_rounds_sum": sum(rounds) if rounds else None,
                    "completed_rounds_cells": len(rounds),
                    "allocated_wall_seconds_sum": sum(wall) if wall else None,
                    "allocated_wall_seconds_cells": len(wall),
                    "gpu_active_time_inferred": False},
        "decision_agreement": _decision_records(cells),
        "readiness": _readiness(cells, expected_attempt, automatic_retries),
        "cells": cells,
    }


def summarize(manifest: dict, base: Path = Path(".")) -> dict:
    expected = manifest.get("expected") or {}
    tasks, arms, reps = expected.get("tasks"), expected.get("arms"), expected.get("replicates")
    attempt = expected.get("attempt", 1)
    automatic_retries = expected.get("automatic_retries")
    if not all(isinstance(items, list) and items for items in (tasks, arms, reps)):
        raise ValueError("expected.tasks, expected.arms, and expected.replicates must be nonempty lists")
    if type(attempt) is not int or attempt < 1:
        raise ValueError("expected.attempt must be a positive integer")
    rows = manifest.get("plannedcells")
    if not isinstance(rows, list):
        raise ValueError("plannedcells must be a list")
    expected_keys = {(task, arm, rep, attempt) for task in tasks for arm in arms for rep in reps}
    eligible_by_key, excluded = {}, []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("each plannedcells entry must be an object")
        for key in ("task_id", "arm", "rep", "attempt", "eligible"):
            if key not in row:
                raise ValueError(f"planned cell missing {key}")
        key = (row["task_id"], row["arm"], row["rep"], row["attempt"])
        cell = _read_cell(row, base)
        if not cell["eligible"]:
            excluded.append(cell)
            continue
        if key not in expected_keys:
            raise ValueError(f"eligible cell outside expected design: {key}")
        if key in eligible_by_key:
            raise ValueError(f"duplicate eligible cell: {key}")
        eligible_by_key[key] = cell
    groups = {}
    for task in tasks:
        for arm in arms:
            key = f"{task}/{arm}"
            group_cells = []
            for rep in reps:
                cell_key = (task, arm, rep, attempt)
                if cell_key in eligible_by_key:
                    group_cells.append(eligible_by_key[cell_key])
                else:
                    group_cells.append({
                        "task_id": task, "arm": arm, "rep": rep, "attempt": attempt,
                        "eligible": True, "excluded": False, "exclusion_reason": None,
                        "cell_state": "not_started", "run_dir": None, "assessment_path": None,
                        "evaluation_path": None, "adequate_response": "pending", "outcome_kind": None,
                        "requested_design_completed": None, "decisions": None, "cost_known": False,
                        "total_cost_usd": None, "started": False, "evaluation_tool_summary": None,
                        "compute_summary": None, "frozen_protocol_signature": None,
                    })
            groups[key] = _group_summary(group_cells, attempt, automatic_retries)
    return {
        "schema_version": "1.0", "mode": "offline_read_only_repeat_summary",
        "expected": {"tasks": tasks, "arms": arms, "replicates": reps, "attempt": attempt, "automatic_retries": automatic_retries},
        "groups": groups, "excluded_cells": excluded,
        "readiness_policy": {
            "source_and_protocol": "Compared only from persisted provenance and run metadata; missing signatures remain pending.",
            "no_automatic_retries": "The manifest must record automatic_retries=false and every cell must use attempt 1.",
            "diagnostics": "Explicit ineligibility and diagnostic/setup-confounded study protocol_deviation records are excluded; path names are not used.",
            "agreement": "Intended and implemented categorical decisions are compared separately from selected sequence hash; provenance is evidence only. Agreement is not biological adequacy or correctness.",
            "scope": "Repeats are grouped within task and arm; no independent-task claims are made.",
            "launches_work": False,
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    manifest_path = args.manifest.resolve()
    manifest = json.loads(manifest_path.read_text())
    summary = summarize(manifest, manifest_path.parent)
    output = args.out or manifest_path.with_name("repeat_summary.json")
    output.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    print(output)


if __name__ == "__main__":
    main()
