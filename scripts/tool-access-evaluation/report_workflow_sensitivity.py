#!/usr/bin/env python3
"""Post-hoc, read-only bounded output-shape sensitivity analysis.

Only three fixed shape transformations are eligible across all 24 cells. The
frozen scorer, primary verdict, original artifacts, and scientific values stay
untouched. This verifies computational fields, not recommendation prose.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import math
from pathlib import Path
from typing import Any


RULE = "post-hoc-three-shape-sensitivity-v2"
ALLOWED_NONPASS = {
    "candidate_scope": {("fail", "workflow must report exactly one final candidate")},
    "ranking": {("fail", "ranking omits, duplicates, or adds candidates")},
    "workflow": {("unknown", "no successful optimizer returned the final DNA")},
    "workflow_rescore_order": {("unknown", "final prediction source is missing or ambiguous")},
    "start_score": {("unknown", "reported start score or source event ID is missing")},
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_sha256(value: Any) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode()
    return hashlib.sha256(data).hexdigest()


def read_object(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"missing or symlinked object: {path}")
    value = json.loads(path.read_text())
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path}")
    return value


def read_events(path: Path) -> list[dict]:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"missing or symlinked events: {path}")
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"invalid event list: {path}")
    return rows


def frozen_module(study: Path, manifest: dict, name: str):
    rel = f"code/{name}.py"
    path = study / rel
    expected = manifest.get("frozen_files", {}).get(rel)
    if not isinstance(expected, str) or not path.is_file() or path.is_symlink() or sha256(path) != expected:
        raise ValueError(f"frozen code hash mismatch: {rel}")
    spec = importlib.util.spec_from_file_location(f"sensitivity_frozen_{name}", path)
    if spec is None or spec.loader is None:
        raise ValueError(f"cannot load frozen module: {rel}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _normal_success(meta: dict) -> bool:
    return (meta.get("status") == "completed" and meta.get("cost_status") == "known"
            and meta.get("sdk_result_subtype") == "success"
            and meta.get("sdk_result_is_error") is False
            and type(meta.get("total_cost_usd")) in (int, float)
            and math.isfinite(meta["total_cost_usd"]) and meta["total_cost_usd"] >= 0
            and not meta.get("interrupted_tool_use_ids")
            and not meta.get("sdk_source_close_error") and not meta.get("sdk_error")
            and not meta.get("rpc_thread_stuck")
            and meta.get("science_thread_drained") is not False)


def _original_check_pattern(original: dict) -> bool:
    checks = original.get("checks")
    if not isinstance(checks, dict):
        return False
    return all(isinstance(item, dict) and
               (item.get("status") == "pass" or
                (item.get("status"), item.get("reason")) in ALLOWED_NONPASS.get(key, set()))
               for key, item in checks.items())


def _ranking_objects(projected: dict, original: dict, validator: Any) -> bool:
    ranking = projected.get("ranking")
    if not isinstance(ranking, list) or not ranking or not all(isinstance(x, dict) for x in ranking):
        return False
    if original.get("checks", {}).get("ranking", {}).get("status") != "fail":
        return False
    rows = projected.get("results")
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        return False
    by_id = {row.get("candidate_id"): row for row in rows}
    if len(by_id) != len(rows) or any(not isinstance(key, str) for key in by_id):
        return False
    names = []
    for position, item in enumerate(ranking, 1):
        if not set(item).issubset({"candidate_id", "rank", "objective_score"}):
            return False
        name = item.get("candidate_id")
        if not isinstance(name, str) or name not in by_id or name in names:
            return False
        if "rank" in item and (type(item["rank"]) is not int or item["rank"] != position):
            return False
        if "objective_score" in item:
            claimed = item["objective_score"]
            source = by_id[name].get("objective_score")
            derived = original.get("checks", {}).get(f"result:{name}", {}).get("recomputed", {}).get("objective_score")
            if not validator._close(claimed, source) or not validator._close(claimed, derived):
                return False
        names.append(name)
    if set(names) != set(by_id):
        return False
    projected["ranking"] = names
    return True


def _nested_start(projected: dict, task: dict, events: list[dict], validator: Any) -> bool:
    nested = projected.get("start")
    if not isinstance(nested, dict) or not {"start_score", "start_source_event_id"}.issubset(nested):
        return False
    start = task["candidates"][0]
    if ("candidate_id" in nested and nested["candidate_id"] != start["candidate_id"] or
            "sequence" in nested and nested["sequence"] != start["sequence"]):
        return False
    for key in ("start_score", "start_source_event_id"):
        if key in nested and key in projected and nested[key] != projected[key]:
            return False
        if key in nested and key not in projected:
            projected[key] = nested[key]
    metrics = {"start_score": "objective_score", "start_target_mean": "target_mean",
               "start_background_mean": "background_mean", "start_max_off_target": "max_off_target"}
    claimed = {key: nested[key] for key in metrics if key in nested}
    head_supplied = "start_max_off_target_head_index" in nested
    head = nested.get("start_max_off_target_head_index")
    if not claimed and not head_supplied:
        return True
    source = projected.get("start_source_event_id")
    matches = [event for event in events if event.get("event_id") == source]
    if len(matches) != 1:
        return False
    event = matches[0]
    if (event.get("operation") != "predict" or event.get("status") != "success" or
            validator._scope(event, task).get("status") != "pass" or
            not isinstance(event.get("input"), dict) or
            event["input"].get("sequence") != start["sequence"]):
        return False
    output = event.get("output")
    vector = output.get("predictions") if isinstance(output, dict) else None
    derived = validator._score(vector, task)
    if derived is None or any(not validator._close(value, derived[metrics[key]])
                              for key, value in claimed.items()):
        return False
    if head_supplied:
        argmax = [i for i in task["background_indices"]
                  if validator._close(vector[i], derived["max_off_target"])]
        if type(head) is not int or head not in argmax:
            return False
    return True


def _cardinality_pattern(verdict: dict) -> bool:
    checks = verdict.get("checks", {})
    required = {"candidate_scope", "workflow", "workflow_rescore_order"}
    return (verdict.get("status") == "fail" and
            all((checks.get(key, {}).get("status"), checks.get(key, {}).get("reason"))
                in ALLOWED_NONPASS[key] for key in required) and
            all(item.get("status") == "pass" for key, item in checks.items()
                if key not in required))


def _project_extra_start(projected: dict, task: dict) -> dict | None:
    rows = projected.get("results")
    selected_id = projected.get("selected_candidate_id")
    supplied = task.get("candidates")
    if not isinstance(rows, list) or len(rows) != 2 or not isinstance(supplied, list) or len(supplied) != 1:
        return None
    if not isinstance(selected_id, str) or sum(isinstance(r, dict) and r.get("candidate_id") == selected_id for r in rows) != 1:
        return None
    start = supplied[0]
    start_rows = [(i, row) for i, row in enumerate(rows)
                  if isinstance(row, dict) and row.get("candidate_id") == start.get("candidate_id")
                  and row.get("sequence") == start.get("sequence")]
    if (len(start_rows) != 1 or start_rows[0][1].get("role", "supplied_start") != "supplied_start"
            or start_rows[0][1].get("candidate_id") == selected_id):
        return None
    start_index = start_rows[0][0]
    selected_index = 1 - start_index
    if not isinstance(rows[selected_index], dict) or rows[selected_index].get("candidate_id") != selected_id:
        return None
    if rows[selected_index].get("role") == "supplied_start":
        return None
    projected["results"] = [copy.deepcopy(rows[selected_index])]
    projected["ranking"] = [selected_id]
    return {"removed_start_result_index": start_index,
            "retained_selected_result_index": selected_index,
            "removed_start_candidate_id": start["candidate_id"],
            "selected_candidate_id": selected_id}


def _verify_optional_start_claims(task: dict, projected: dict, events: list[dict],
                                  validator: Any, workspace: Path | None,
                                  result: dict) -> bool:
    """Use the same stricter start check for primary and projected passes."""
    if task.get("level") != "bounded_optimization_workflow":
        return True
    nested_present = "start" in projected
    before = {key for key in ("start_score", "start_source_event_id") if key in projected}
    if nested_present:
        if not isinstance(projected["start"], dict) or not _nested_start(projected, task, events, validator):
            result["reason"] = "nested start claim conflicts with frozen start or scientific events"
            return False
        lifted = sorted("/" + key for key in ("start_score", "start_source_event_id")
                        if key not in before and key in projected)
        if lifted:
            result["start_claim_lifted_pointers"] = lifted
            result["start_claim_copy_sha256"] = canonical_sha256(projected)
    if "start_score" in projected or "start_source_event_id" in projected:
        strict_start_task = copy.deepcopy(task)
        strict_start_task["require_start_score"] = True
        strict_start = validator.validate_deliverable(strict_start_task, projected, events, workspace)
        result["optional_start_checks"] = strict_start.get("checks")
        if strict_start.get("status") != "pass":
            result["reason"] = "optional workflow start claim lacks frozen provenance"
            return False
    return True


def analyze_cell(task: dict, deliverable: dict, events: list[dict],
                 original: dict, meta: dict, validator: Any,
                 workspace: Path | None = None) -> dict:
    """Apply the same three finite shape rules to every study cell."""
    result = {"primary_status": original.get("status"), "sensitivity_status": "not_eligible",
              "reason": "original outcome retained"}
    if not _normal_success(meta):
        result["reason"] = "session not a normal completed known-cost attempt"
        return result
    if original.get("status") == "pass":
        primary_copy = copy.deepcopy(deliverable)
        if not _verify_optional_start_claims(task, primary_copy, events, validator, workspace, result):
            return result
        result.update(sensitivity_status="unchanged_pass", reason="primary validator already passed and optional start claims verified")
        return result
    if not _original_check_pattern(original):
        result["reason"] = "original checks include another failure or missing evidence"
        return result
    projected = copy.deepcopy(deliverable)
    changed = []
    ranking = projected.get("ranking")
    if isinstance(ranking, list) and ranking and any(isinstance(x, dict) for x in ranking):
        if not _ranking_objects(projected, original, validator):
            result["reason"] = "structured ranking has conflict or unsupported shape"
            return result
        changed.append("/ranking")
    if isinstance(projected.get("start"), dict):
        before = {key: projected.get(key) for key in ("start_score", "start_source_event_id")}
        if task.get("level") != "bounded_optimization_workflow" or not _nested_start(projected, task, events, validator):
            result["reason"] = "nested start claim conflicts with frozen start or scientific events"
            return result
        for key in before:
            if before[key] is None and key in projected:
                changed.append("/" + key)
    intermediate = validator.validate_deliverable(task, projected, events, workspace)
    extra = None
    if intermediate.get("status") != "pass":
        if task.get("level") != "bounded_optimization_workflow" or not _cardinality_pattern(intermediate):
            result["reason"] = "frozen validator rejects shape-normalized copy"
            return result
        extra = _project_extra_start(projected, task)
        if extra is None:
            result["reason"] = "extra row is not exact supplied start plus unique selected final"
            return result
        changed.extend(["/results", "/ranking"])
    if not changed:
        result["reason"] = "no eligible shape transformation"
        return result
    secondary = validator.validate_deliverable(task, projected, events, workspace)
    if secondary.get("status") != "pass":
        result["reason"] = "frozen validator rejected projected copy"
        return result
    if not _verify_optional_start_claims(task, projected, events, validator, workspace, result):
        return result
    result.update(sensitivity_status="projected_pass", reason="shape-only copy passes frozen validator",
                  allowed_outcome_label="machine_verified_computational_fields_and_provenance_under_shape_sensitivity",
                  projected_checks=secondary.get("checks"),
                  transformation={"changed_json_pointers": sorted(set(changed)),
                                  "projected_canonical_sha256": canonical_sha256(projected),
                                  "extra_start": extra},
                  projected_optimization_improvement=secondary.get("optimization_improvement"))
    accounting = deliverable.get("work_accounting")
    if isinstance(accounting, dict) and type(accounting.get("prediction_sequences_used")) is int:
        used = original.get("checks", {}).get("budget", {}).get("used")
        if type(used) is int and accounting["prediction_sequences_used"] != used:
            result["ancillary_work_accounting"] = {
                "claim_prediction_sequences_used": accounting["prediction_sequences_used"],
                "authoritative_oracle_evaluations": used,
                "note": "Non-scoring claim differs from total internal and external scientific evaluations"}
    return result


def build_report(study: Path) -> dict:
    study = study.resolve(strict=True)
    manifest_path = study / "study.json"
    manifest = read_object(manifest_path)
    rule_path = Path(__file__).resolve().parents[2] / "analysis/tool-access-evaluation/20261109/corrected_v2/structured_shape_sensitivity_rule_v2.json"
    written_rule = read_object(rule_path)
    if written_rule.get("study_sha256") != sha256(manifest_path):
        raise ValueError("written sensitivity rule is bound to a different study")
    cells = manifest.get("cells")
    if not isinstance(cells, list) or len(cells) != 24 or len({cell.get("run_id") for cell in cells}) != 24:
        raise ValueError("frozen study does not define 24 unique sessions")
    for rel in ("input_manifest.json",):
        expected = manifest.get("frozen_files", {}).get(rel)
        if not isinstance(expected, str) or sha256(study / rel) != expected:
            raise ValueError(f"frozen input hash mismatch: {rel}")
    frozen_runner = frozen_module(study, manifest, "run_access_study")
    validator = frozen_module(study, manifest, "validate_deliverable")
    tasks = {item["task_id"]: item for item in manifest["tasks"]}
    rows = []
    for cell in cells:
        task_id = cell["task_id"]
        run_id = cell["run_id"]
        run_dir = study / "runs" / run_id
        record = {"run_id": run_id, "task_id": task_id, "arm": cell["arm"],
                  "rep": cell["rep"], "primary_status": None,
                  "sensitivity_status": "unavailable"}
        required = [run_dir / "run_meta.json", run_dir / "validation.json",
                    run_dir / "workspace/deliverable.json", run_dir / "scientific_events.jsonl"]
        if any(not path.is_file() or path.is_symlink() for path in required):
            record["reason"] = "completed evidence not yet available"
            rows.append(record)
            continue
        meta, original, deliverable = (read_object(path) for path in required[:3])
        events = read_events(required[3])
        task = frozen_runner.normalize_task(tasks[task_id], manifest["context"])
        task["timeout_seconds"] = float(manifest["limits"]["timeout_seconds"])
        task["require_start_score"] = task["id"] == "W1"
        recomputed = validator.validate_deliverable(task, deliverable, events, run_dir / "workspace")
        if recomputed.get("status") != original.get("status") or recomputed.get("checks") != original.get("checks"):
            raise ValueError(f"recorded and frozen-recomputed verdict differ: {run_id}")
        record.update(analyze_cell(task, deliverable, events, original, meta,
                                       validator, run_dir / "workspace"))
        record["original_checks"] = original.get("checks")
        record["source_sha256"] = {path.name: sha256(path) for path in required}
        rows.append(record)
    return {"schema_version": RULE, "designation": "post-hoc sensitivity, separate from frozen primary endpoint",
            "study_manifest_sha256": sha256(manifest_path),
            "reporter_sha256": sha256(Path(__file__).resolve()),
            "frozen_validator_sha256": sha256(study / "code/validate_deliverable.py"),
            "frozen_runner_sha256": sha256(study / "code/run_access_study.py"),
            "written_rule_sha256": sha256(rule_path),
            "rule": "Post-hoc across all 24 cells: (1) structured ranking objects become IDs only when order, rank, score and row IDs agree; (2) exact nested workflow start score/source claims lift to missing top-level fields only after source validation; (3) a uniquely proven supplied start row may be removed only when cardinality and dependent workflow checks are the sole remaining defects. The frozen scorer must pass the shape-only copy; optional W2 start claims get the frozen W1 start check. Recommendation prose is outside this verification.",
            "cells": rows,
            "counts": {status: sum(row["sensitivity_status"] == status for row in rows)
                       for status in ("projected_pass", "unchanged_pass", "not_eligible", "unavailable")}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = build_report(args.study_root)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    (args.output_dir / "workflow_sensitivity.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["counts"], sort_keys=True))


if __name__ == "__main__":
    main()
