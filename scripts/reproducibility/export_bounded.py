"""Export bounded-study plot inputs without paths, prompts, or raw traces.

This projects already-scored summaries; it never reads attempt directories,
rescoring inputs, or scientific observations. The input-summary digest binds
the public projection to its complete controller summary.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re


TOKEN = re.compile(r"[A-Za-z0-9_.:-]+\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
TOP_FIELDS = (
    "study_id", "schema_version", "scheduled_attempts", "recorded_attempts",
    "accepted_attempts_for_scoring", "planned_attempts_with_result_files",
    "failure_counts_overlap", "answer_extraction_policy",
)
ROW_FIELDS = (
    "task_id", "attempt_id", "replicate_id", "record_status", "result_sha256",
    "runner_status", "stop_reason", "model_normal_completion", "model_calls",
    "answer_status", "answer_extraction_status", "strict_raw_json_compliance",
    "decision_correct", "scores_correct", "evidence_complete",
    "structured_deliverable_supported", "tool_call_count", "replay_hits",
    "cache_miss_calls", "invalid_request_calls", "schema_invalid_calls",
    "unknown_tool_calls", "hit_fraction_over_all_calls",
    "hit_fraction_over_valid_requests", "cost_status", "known_cost_usd",
    "unknown_cost_reserved_usd", "cost_accounting_complete",
)
TASK_FIELDS = (
    "scheduled_attempts", "recorded_attempts", "record_coverage",
    "model_normal_completions", "model_normal_completion_rate",
    "strict_raw_json_compliant_answers",
    "strict_raw_json_compliance_rate_over_scheduled",
)
TASK_MAPS = (
    "answer_status_counts", "call_record_counts", "counts", "failure_counts",
    "outcome_status_counts", "rates_over_scheduled_attempts", "record_status_counts",
    "replay_status_counts", "runner_status_counts",
)
AGREEMENT_FIELDS = (
    "all_pairs", "comparable_pairs", "not_comparable_pairs", "matching_pairs",
    "disagreeing_pairs", "agreement_over_all_pairs", "agreement_over_comparable_pairs",
    "coverage", "missing_signatures", "observed_signatures", "observed_attempts",
    "unavailable_attempts", "modal_fraction_over_all_attempts", "mode_tied",
)
COST_FIELDS = (
    "all_planned_attempts_accounted", "attempts_with_complete_accounting",
    "attempts_with_incomplete_or_missing_accounting", "attempts_with_known_amount_recorded",
    "recorded_known_cost_usd", "recorded_unknown_cost_reserved_usd",
)


def scalar(value, *, text=False):
    """Only finite numbers, booleans, null, and compact identifiers are public."""
    if value is None or type(value) in (bool, int):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    if text and isinstance(value, str) and TOKEN.fullmatch(value):
        return value
    raise ValueError("Unsupported public scalar; expected a finite number or compact identifier")


def selected(source, keys, *, text=False):
    return {key: scalar(source[key], text=text) for key in keys if key in source}


def identifier(value):
    if not isinstance(value, str) or not TOKEN.fullmatch(value):
        raise ValueError("Expected a compact identifier without paths or prose")
    return value


def digest(value):
    if not isinstance(value, str) or not DIGEST.fullmatch(value):
        raise ValueError("Expected a SHA-256 digest")
    return value


def project_summary(summary, input_summary_sha256):
    """Keep plot-ready values using explicit field lists, never arbitrary subtrees."""
    public = selected(summary, TOP_FIELDS, text=True)
    public.update(export_schema_version=1, input_summary_sha256=digest(input_summary_sha256))
    public["cost_summary"] = selected(summary["cost_summary"], COST_FIELDS)
    public["frozen_input_sha256"] = {
        identifier(name): digest(value) for name, value in summary["frozen_input_sha256"].items()
    }
    for key in ("scorer_sha256", "summarizer_sha256"):
        public[key] = digest(summary[key])
    public["attempt_rows"] = [selected(row, ROW_FIELDS, text=True) for row in summary["attempt_rows"]]
    rows = public["attempt_rows"]
    if (len(rows) != public["scheduled_attempts"]
            or len({row["attempt_id"] for row in rows}) != len(rows)):
        raise ValueError("Expected one distinct row for every scheduled attempt")
    public["tasks"] = {}
    for task_id, task in summary["tasks"].items():
        identifier(task_id)
        item = selected(task, TASK_FIELDS)
        for key in TASK_MAPS:
            if key in task:
                item[key] = {identifier(name): scalar(value) for name, value in task[key].items()}
        item["agreement"] = selected(task["agreement"], AGREEMENT_FIELDS)
        if "tool_request_trace_agreement" in task:
            item["tool_request_trace_agreement"] = {
                kind: selected(task["tool_request_trace_agreement"][kind], AGREEMENT_FIELDS)
                for kind in ("ordered", "multiset")
            }
        if sum(row["task_id"] == task_id for row in rows) != item["scheduled_attempts"]:
            raise ValueError("Per-task rows do not match the scheduled denominator")
        public["tasks"][task_id] = item
    if set(row["task_id"] for row in rows) != set(public["tasks"]):
        raise ValueError("Attempt rows and aggregate task IDs disagree")
    public["outcomes"] = [
        {"task_id": identifier(outcome["task_id"]), "attempt_id": identifier(outcome["attempt_id"]),
         "evidence": {"observed_candidate_ids": [identifier(value) for value in
                      outcome["evidence"]["observed_candidate_ids"]]}}
        for outcome in summary["outcomes"]
    ]
    return public


def export_summary(summary_path, output_prefix):
    """Write an exclusive JSON/CSV pair; CSV null values are empty cells."""
    raw = Path(summary_path).read_bytes()
    public = project_summary(json.loads(raw), hashlib.sha256(raw).hexdigest())
    public["exporter_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    json_text = json.dumps(public, indent=2, allow_nan=False) + "\n"
    rows = public["attempt_rows"]
    fields = [field for field in ROW_FIELDS if any(field in row for row in rows)]
    csv_buffer = io.StringIO(newline="")
    writer = csv.DictWriter(csv_buffer, fieldnames=["input_summary_sha256"] + fields)
    writer.writeheader()
    writer.writerows({"input_summary_sha256": public["input_summary_sha256"], **row} for row in rows)
    prefix = Path(output_prefix)
    paths = [prefix.with_suffix(suffix) for suffix in (".json", ".csv")]
    if any(path.exists() for path in paths):
        raise FileExistsError("Public export output already exists")
    prefix.parent.mkdir(parents=True, exist_ok=True)
    created = []
    try:
        for path, content in zip(paths, (json_text, csv_buffer.getvalue())):
            with path.open("x", encoding="utf-8", newline="") as handle:
                created.append(path)
                handle.write(content)
    except BaseException:
        for path in created:
            path.unlink()
        raise
    return {"input_summary_sha256": public["input_summary_sha256"],
            "files_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--output-prefix", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(export_summary(args.summary, args.output_prefix), sort_keys=True))
