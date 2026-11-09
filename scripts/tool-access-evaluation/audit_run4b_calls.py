#!/usr/bin/env python3
"""Audit only the 34 human-cohort run4b portal-matched session event logs.

Session tool events generally omit result bodies. A non-error terminal event is
therefore pending/indeterminate, not evidence of successful tool execution.
This is an operational trace audit, not a scientific-quality assessment.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import importlib.util
import json
from pathlib import Path


SCORER_PATH = Path(__file__).resolve().parents[1] / "harness-comparison" / "score_run.py"
spec = importlib.util.spec_from_file_location("harness_comparison_score_run", SCORER_PATH)
if spec is None or spec.loader is None:
    raise RuntimeError(f"Cannot load scorer: {SCORER_PATH}")
scorer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scorer)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _stable_id(event: dict) -> str | None:
    value = event.get("tool_use_id") or event.get("tool_call_id") or event.get("id")
    return str(value) if isinstance(value, (str, int)) and not isinstance(value, bool) else None


def _session_digest_from_inventory(task: dict, session: Path) -> str | None:
    for entry in task.get("current_sessions") or []:
        if entry.get("path") == str(session):
            return ((entry.get("files") or {}).get("tool_calls.jsonl") or {}).get("sha256")
    return None


def _empty_task(task: dict) -> dict:
    return {
        "task_id": task["task_id"],
        "posthoc_recovered_status_present": bool(task.get("posthoc_recovered_status_present")),
        "portal_matching_sessions": task.get("portal_matching_sessions") or [],
        "portal_unique_exact_timeline_match": bool(
            (task.get("portal_identity_checks") or {}).get("unique_exact_timeline_match")
        ),
        "availability": "unavailable",
        "session_tool_events": None,
        "operational_call_outcomes": None,
        "by_tool": None,
        "warnings": [],
    }


def audit_task(task: dict, run_root: Path) -> dict:
    """Read exactly one inventory-selected session; never glob other sessions."""
    result = _empty_task(task)
    sessions = result["portal_matching_sessions"]
    if len(sessions) != 1 or not result["portal_unique_exact_timeline_match"]:
        result["warnings"].append("Expected one uniquely portal-matched session")
        return result
    session = Path(sessions[0]).resolve()
    if run_root.resolve() not in session.parents:
        result["warnings"].append("Matched session lies outside inventory run root")
        return result
    path = session / "tool_calls.jsonl"
    try:
        data = path.read_bytes()
    except OSError as exc:
        result["warnings"].append(f"Cannot read matched session events: {exc}")
        return result
    observed_sha = _sha256(data)
    expected_sha = _session_digest_from_inventory(task, session)
    result["source"] = {
        "path": str(path), "sha256": observed_sha,
        "inventory_sha256": expected_sha,
        "inventory_hash_matches": observed_sha == expected_sha if expected_sha else None,
    }
    if expected_sha is None:
        result["warnings"].append("Inventory lacks a digest for the matched session")
    elif expected_sha != observed_sha:
        result["warnings"].append("Matched session digest differs from inventory")

    records = []
    event_counts = Counter()
    start_ids, terminal_ids = set(), set()
    missing_ids = 0
    invalid_lines = 0
    body_records = 0
    for lineno, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError:
            invalid_lines += 1
            result["warnings"].append(f"Invalid event JSON at line {lineno}")
            continue
        if not isinstance(event, dict):
            invalid_lines += 1
            result["warnings"].append(f"Non-object event at line {lineno}")
            continue
        records.append((event, f"tool_calls.jsonl:{lineno}"))
        kind = str(event.get("event") or "unknown")
        event_counts[kind] += 1
        stable = _stable_id(event)
        if stable is None:
            missing_ids += 1
        elif kind == "tool_start":
            start_ids.add(stable)
        elif kind in {"tool_end", "tool_failure"}:
            terminal_ids.add(stable)
        if any(event.get(key) is not None for key in ("tool_output", "output", "full_return")):
            body_records += 1
    calls, call_warnings = scorer.normalize_calls(records)
    result["warnings"].extend(call_warnings)
    result["session_tool_events"] = {
        "raw_records": len(records),
        "event_counts": dict(sorted(event_counts.items())),
        "invalid_lines": invalid_lines,
        "events_missing_stable_id": missing_ids,
        "unique_calls": len(calls),
        "calls_missing_stable_id": sum(not call["stable_id"] for call in calls),
        "start_ids_without_terminal": len(start_ids - terminal_ids),
        "terminal_ids_without_start": len(terminal_ids - start_ids),
        "result_body_records": body_records,
        "calls_with_result_body": sum(call["result_observed"] for call in calls),
    }
    result["operational_call_outcomes"] = scorer.call_summary(calls)
    by_tool = {}
    for call in calls:
        name = call["tool_name"]
        row = by_tool.setdefault(name, {"category": call["category"], "outcomes": Counter()})
        row["outcomes"][call["outcome"]] += 1
    result["by_tool"] = {
        name: {"category": row["category"], "outcomes": dict(sorted(row["outcomes"].items()))}
        for name, row in sorted(by_tool.items())
    }
    result["availability"] = "partial" if invalid_lines or expected_sha != observed_sha else "available"
    return result


def audit_inventory(inventory_path: Path) -> dict:
    path = Path(inventory_path)
    raw = path.read_bytes()
    inventory = json.loads(raw)
    cohort = inventory["human_cohort"]["task_ids"]
    if len(cohort) != 34 or len(set(cohort)) != 34:
        raise ValueError("Inventory does not define 34 unique human-cohort tasks")
    task_map = {task["task_id"]: task for task in inventory["tasks"]}
    if any(task not in task_map for task in cohort):
        raise ValueError("Inventory is missing a human-cohort task")
    run_root = Path(inventory["sources"]["run_root"])
    tasks = [audit_task(task_map[task], run_root) for task in cohort]
    aggregate = {}
    for category in ("science", "infrastructure", "unknown", "all"):
        counts = Counter()
        for task in tasks:
            summary = (task["operational_call_outcomes"] or {}).get(category)
            if summary:
                counts.update({key: summary[key] for key in ("total", "success", "failure", "pending")})
        aggregate[category] = dict(counts)
    return {
        "schema_version": "run4b-session-call-audit-v1",
        "scope": "Exactly the 34 human-cohort tasks and each unique portal-matched session in the inventory",
        "inventory": {"path": str(path.resolve()), "sha256": _sha256(raw)},
        "scorer_sha256": _sha256(SCORER_PATH.read_bytes()),
        "scientific_quality": "not_assessed",
        "billing": "not_aggregated; session event logs do not establish independent billable attempts",
        "interpretation": "No result bodies means a non-error terminal event is pending/indeterminate, not successful.",
        "summary": {
            "task_count": len(tasks),
            "available": sum(task["availability"] == "available" for task in tasks),
            "partial": sum(task["availability"] == "partial" for task in tasks),
            "unavailable": sum(task["availability"] == "unavailable" for task in tasks),
            "posthoc_recovered_tasks": [task["task_id"] for task in tasks if task["posthoc_recovered_status_present"]],
            "raw_event_records": sum((task["session_tool_events"] or {}).get("raw_records", 0) for task in tasks),
            "unique_calls": sum((task["session_tool_events"] or {}).get("unique_calls", 0) for task in tasks),
            "result_body_records": sum((task["session_tool_events"] or {}).get("result_body_records", 0) for task in tasks),
            "events_missing_stable_id": sum((task["session_tool_events"] or {}).get("events_missing_stable_id", 0) for task in tasks),
            "start_ids_without_terminal": sum((task["session_tool_events"] or {}).get("start_ids_without_terminal", 0) for task in tasks),
            "terminal_ids_without_start": sum((task["session_tool_events"] or {}).get("terminal_ids_without_start", 0) for task in tasks),
            "operational_call_outcomes": aggregate,
        },
        "tasks": tasks,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    output = args.output.resolve()
    inventory = args.inventory.resolve()
    report = audit_inventory(inventory)
    run_root = Path(json.loads(inventory.read_text())["sources"]["run_root"]).resolve()
    if output == run_root or run_root in output.parents:
        parser.error("--output must be outside the read-only run archive")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"output": str(output), **{k: report["summary"][k] for k in ("task_count", "available", "partial", "unavailable")}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
