#!/usr/bin/env python3
"""Derive descriptive resource diagnostics from recorded terminal evidence only."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import statistics


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def distribution(values):
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in values):
        raise ValueError("Invalid nonnegative finite resource measurement")
    return {"n": len(values), "total": sum(values),
            "median": statistics.median(values) if values else None,
            "min": min(values) if values else None,
            "max": max(values) if values else None}


def build(summary_path):
    summary = json.loads(summary_path.read_text())
    if (summary.get("planned_sessions") != 24 or summary.get("attempted_sessions") != 24
            or summary.get("unplanned_attempts")
            or summary["cost"]["unknown_cost_run_ids_all_attempts"]):
        raise ValueError("Expected exactly 24 terminal, known-cost planned sessions")
    rows = summary["runs"]
    if len(rows) != 24 or any(row["final_elapsed_seconds"] is None for row in rows):
        raise ValueError("Missing terminal timing evidence")
    hashes = {str(summary_path): digest(summary_path), str(Path(__file__)): digest(Path(__file__))}
    by_arm = {}
    for arm in ("B", "C"):
        subset = [row for row in rows if row["arm"] == arm]
        if len(subset) != 12:
            raise ValueError("Expected twelve sessions per arm")
        scientific_durations, statuses = [], Counter()
        for row in subset:
            path = Path(row["run_dir"]) / "scientific_events.jsonl"
            hashes[str(path)] = digest(path)
            events = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
            if len(events) != row["scientific_event_count"]:
                raise ValueError("Scientific event count changed")
            for event in events:
                if event["operation"] in {"predict", "optimize"}:
                    scientific_durations.append(event["duration_seconds"])
                    statuses[event["status"]] += 1
        passed = [row for row in subset if row["validation_status"] == "pass"]
        costs = distribution([row["total_cost_usd"] for row in subset])
        by_arm[arm] = {
            "sessions": 12, "strict_verified_deliverables": len(passed),
            "sdk_cost_usd": costs,
            "usd_per_strict_verified_deliverable_including_all_arm_spend":
                costs["total"] / len(passed) if passed else None,
            "final_session_seconds_all_outcomes": distribution([row["final_elapsed_seconds"] for row in subset]),
            "first_correct_seconds_strict_passes_only": distribution([
                row["first_correct_seconds"] for row in passed if row["first_correct_seconds"] is not None]),
            "predict_optimize_call_wall_seconds_including_errors": distribution(scientific_durations),
            "predict_optimize_call_statuses": dict(statuses),
            "oracle_evaluations": sum(row["oracle_evaluations"] for row in subset),
            "repeated_scientific_calls": sum(row["repeated_scientific_call_count"] for row in subset),
            "submitted_python_bytes": sum(row["inline_python_bytes"] for row in subset),
            "sdk_tool_uses": sum(row["sdk_tool_use_count"] for row in subset),
            "backend_scientific_errors_all_operations": sum(row["scientific_error_count"] for row in subset),
        }
    return {"schema_version": "tool-access-resource-diagnostics-v1", "by_arm": by_arm,
            "source_sha256": hashes,
            "interpretation": [
                "All twelve sessions per arm remain in cost and final-time denominators.",
                "First-correct time is conditional on strict pass and an independently validated timestamped snapshot; report its n.",
                "Predict/optimize duration is controller-recorded call wall time, including errors, not GPU busy time.",
                "A shared SLURM allocation cannot be apportioned into per-arm GPU utilization from these logs.",
                "Submitted Python bytes include copied numerical payloads and do not measure human effort.",
                "Six selected tasks and two repetitions per arm support a descriptive comparison only."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    report = build(args.summary)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    (args.output_dir / "resource_diagnostics.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report["by_arm"], indent=2))


if __name__ == "__main__":
    main()
