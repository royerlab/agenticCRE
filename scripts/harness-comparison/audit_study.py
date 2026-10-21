#!/usr/bin/env python3
"""Read-only acceptance evidence for matched runs; never grades biological quality.

A captured failure under the declared budget is an observed outcome. Missing
artifacts, changed controls, and infrastructure defects are separate concerns.
This report supports the orchestrator's judgment; it does not replace it.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

CONTROL_KEYS = (
    "model", "effort", "max_turns", "max_budget_usd", "timeout_seconds",
    "task_prompt_sha256", "common_contract_sha256", "prompt_sha256",
    "optimizer_limits", "execution_profile",
)
SCIENCE_SERVERS = ("prediction", "optimization", "analysis", "discovery", "mammalian")
TIMEOUT_KEYS = ("CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT", "MCP_TOOL_TIMEOUT")
OUTPUT_LIMIT_KEY = "MAX_MCP_OUTPUT_TOKENS"
RESULT_SIZE_KEY = "AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS"
RESULT_SIZE_META = "anthropic/maxResultSizeChars"
REQUIRED = (
    "run_meta.json", "effective_options.json", "provenance.json",
    "task_prompt.txt", "common_contract.txt", "prompt.txt", "raw_messages.jsonl",
    "raw_tool_calls.json", "design_result.json", "final_text.txt", "evaluation.json",
)


def read_json(path):
    return json.loads(path.read_text()) if path.is_file() else None


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scientific_inventory(options):
    return sorted(t for t in options.get("allowed_tools", [])
                  if any(t.startswith(f"mcp__{server}__") for server in SCIENCE_SERVERS))


def issue(code, evidence, detail):
    return {"code": code, "evidence": evidence, "detail": detail}


def native_output_spill(value):
    """Recognize CLI delivery errors in text envelopes, not arbitrary data."""
    if isinstance(value, str):
        text = value.lstrip().lower()
        if text.startswith(("<persisted-output>", "<truncated-output>")):
            return True
        if (text.startswith("error: result (")
                and "exceeds maximum allowed tokens" in text
                and "output has been saved to" in text):
            return True
        try:
            return native_output_spill(json.loads(value))
        except (TypeError, ValueError):
            return False
    if isinstance(value, list):
        return any(native_output_spill(item) for item in value)
    if isinstance(value, dict):
        if value.get("type") == "text":
            return native_output_spill(value.get("text"))
        return native_output_spill(value.get("content"))
    return False


def audit_cell(root, task, arm, rep, attempt):
    relative = Path(task) / arm / f"rep{rep}" / f"attempt{attempt:04d}"
    directory = root / relative
    row = {"task_id": task, "arm": arm, "rep": rep, "attempt": attempt,
           "path": str(relative), "process_status": "not_started", "capture_status": "pending",
           "issues": [], "controls": {}, "scientific_inventory": None,
           "scientific_outcome": "pending_review", "total_cost_usd": None}
    meta = read_json(directory / "run_meta.json")
    if meta is None:
        return row
    row["process_status"] = meta.get("status", "unknown")
    row["controls"] = {key: meta.get(key) for key in CONTROL_KEYS}
    row["timeout_environment"] = {key: meta.get("selected_environment", {}).get(key) for key in TIMEOUT_KEYS}
    row["output_limit_environment"] = {
        "process": meta.get("selected_environment", {}).get(OUTPUT_LIMIT_KEY), "sdk": None,
    }
    row["result_size_environment"] = {
        "process": meta.get("selected_environment", {}).get(RESULT_SIZE_KEY), "sdk": None,
    }
    row["declared_mcp_tool_metadata"] = None
    row["total_cost_usd"] = meta.get("total_cost_usd")
    terminal = row["process_status"] not in {"running", "planned", "submitted", "queued"}
    row["capture_status"] = "recorded" if terminal else "pending"
    problems = row["issues"]
    for key, expected in (("task_id", task), ("arm", arm), ("rep", rep), ("attempt", attempt)):
        if meta.get(key) != expected:
            problems.append(issue("identity_mismatch", "run_meta.json", f"{key}: expected {expected!r}"))
    if terminal:
        missing = [name for name in REQUIRED if not (directory / name).is_file()]
        if missing:
            problems.append(issue("missing_terminal_artifacts", str(relative), ", ".join(missing)))
            row["capture_status"] = "incomplete"
    for name, key in (("task_prompt.txt", "task_prompt_sha256"),
                      ("common_contract.txt", "common_contract_sha256"), ("prompt.txt", "prompt_sha256"),
                      ("provenance.json", "provenance_sha256")):
        path = directory / name
        if path.is_file() and meta.get(key) != digest(path):
            problems.append(issue("artifact_hash_mismatch", name, key))
    options = read_json(directory / "effective_options.json")
    if options:
        row["output_limit_environment"]["sdk"] = options.get("selected_environment", {}).get(OUTPUT_LIMIT_KEY)
        row["result_size_environment"]["sdk"] = options.get("selected_environment", {}).get(RESULT_SIZE_KEY)
        row["declared_mcp_tool_metadata"] = options.get("declared_mcp_tool_metadata")
        row["cli_executable"] = options.get("cli_executable")
        row["cli_version"] = options.get("cli_version")
        row["scientific_inventory"] = scientific_inventory(options)
        for key in ("model", "effort", "max_turns", "max_budget_usd"):
            if options.get(key) != meta.get(key):
                problems.append(issue("effective_option_mismatch", "effective_options.json", key))
        if options.get("setting_sources") != [] or options.get("plugins") != [] or options.get("add_dirs") != []:
            problems.append(issue("ambient_instruction_exposure", "effective_options.json", "Expected isolated settings/plugins/add_dirs"))
        if arm == "off":
            if options.get("roles") or any(t in {"Task", "Agent", "AskUserQuestion"} or t.startswith("mcp__synthesis__") for t in options.get("allowed_tools", [])):
                problems.append(issue("off_harness_leak", "effective_options.json", "Role/report tools or specialist roles enabled"))
        elif arm == "on" and not options.get("roles"):
            problems.append(issue("on_harness_absent", "effective_options.json", "No specialist roles recorded"))
    result = read_json(directory / "design_result.json") or {}
    provenance = read_json(directory / "provenance.json") or {}
    row["source_sha256"] = provenance.get("source_sha256")
    row["tasks_sha256"] = provenance.get("tasks_sha256")
    evaluation = read_json(directory / "evaluation.json") or {}
    row["scientific_outcome"] = evaluation.get("task_outcome", {}).get("status", "pending_review")
    row["data_preflight"] = result.get("metadata", {}).get("data_preflight")
    sdk = meta.get("sdk_result") or result.get("metadata", {}).get("sdk_result")
    if terminal and row["process_status"] == "completed" and (not sdk or sdk.get("is_error") is not False):
        problems.append(issue("unverified_sdk_completion", "run_meta.json#/sdk_result", "Completed process needs a non-error SDK terminal result"))
    if meta.get("finalization_incomplete") or meta.get("analysis_eligibility") == "infrastructure_pilot_only":
        problems.append(issue("infrastructure_exclusion", "run_meta.json", "Incomplete finalization or explicitly excluded pilot"))
    calls = read_json(directory / "raw_tool_calls.json") or []
    if not isinstance(calls, list):
        problems.append(issue("malformed_calls", "raw_tool_calls.json", "Expected an array"))
        calls = []
    row["tool_call_count"] = len(calls)
    for index, call in enumerate(calls):
        if native_output_spill(call.get("tool_output", call.get("output"))):
            problems.append(issue("tool_result_delivery_failure", f"raw_tool_calls.json#/{index}",
                                  "Native CLI returned a spill/preview/truncation instead of the full payload; a later recovery does not erase this event"))
        output = json.dumps(call.get("tool_output", call.get("output")), ensure_ascii=False).lower()
        if "minimal_promoters.fa" in output and "no such file or directory" in output:
            problems.append(issue("missing_runtime_reference", f"raw_tool_calls.json#/{index}", "Required promoter asset missing"))
        if "sent no response or progress" in output or "cuda out of memory" in output:
            problems.append(issue("runtime_failure_requires_review", f"raw_tool_calls.json#/{index}", "Actual returned timeout or GPU memory error"))
    return row


def audit_study(study_root):
    root = Path(study_root).resolve()
    study = read_json(root / "study.json")
    if not study:
        raise ValueError("Missing study.json")
    arms = study.get("arms", [study.get("arm", "off")])
    reps = study.get("replicates", [0])
    attempt = study.get("attempt", 1)
    cells = [audit_cell(root, task, arm, rep, attempt)
             for task in study["tasks"] for rep in reps for arm in arms]
    issues = []
    execution = study.get("execution", {})
    output_limit = execution.get("max_mcp_output_tokens")
    result_size = execution.get("mcp_max_result_size_chars")
    if result_size is not None and (type(result_size) is not int or result_size <= 0):
        issues.append(issue("invalid_result_size_limit", "study.json#/execution/mcp_max_result_size_chars", "Expected a positive integer"))
    if output_limit is not None:
        if type(output_limit) is not int or output_limit <= 0:
            issues.append(issue("invalid_output_limit", "study.json#/execution/max_mcp_output_tokens", "Expected a positive integer"))
        if OUTPUT_LIMIT_KEY in execution and execution[OUTPUT_LIMIT_KEY] != output_limit:
            issues.append(issue("conflicting_output_limit", "study.json#/execution", "Output-limit aliases disagree"))
    deviations = read_json(root / "protocol_deviation.json")
    if deviations:
        issues.append(issue("study_protocol_deviation", "protocol_deviation.json", deviations.get("reason", "Review recorded deviation")))
    manifest = root / "snapshot_manifest.json"
    if not manifest.is_file() or digest(manifest) != study.get("snapshot_manifest_sha256"):
        issues.append(issue("snapshot_manifest_mismatch", "snapshot_manifest.json", "Frozen inventory manifest hash differs or is absent"))
    for row in cells:
        for field, expected, env_key in (("output_limit_environment", output_limit, OUTPUT_LIMIT_KEY),
                                         ("result_size_environment", result_size, RESULT_SIZE_KEY)):
            if expected is not None and row["controls"]:
                for scope, actual in row.get(field, {}).items():
                    if str(actual) != str(expected):
                        row["issues"].append(issue("declared_output_limit_mismatch" if field == "output_limit_environment" else "declared_result_size_mismatch",
                                                  "run_meta.json" if scope == "process" else "effective_options.json",
                                                  f"{scope} {env_key}: expected {expected}, observed {actual!r}"))
        if result_size is not None and row["controls"]:
            metadata = row.get("declared_mcp_tool_metadata") or {}
            if metadata.get(RESULT_SIZE_META) != result_size:
                row["issues"].append(issue("declared_tool_metadata_mismatch", "effective_options.json#/declared_mcp_tool_metadata",
                                          f"Expected {RESULT_SIZE_META}={result_size}"))
        for key in ("model", "effort", "max_turns", "max_budget_usd", "timeout_seconds"):
            if row["controls"] and row["controls"].get(key) != study.get(key):
                row["issues"].append(issue("declared_control_mismatch", "run_meta.json", key))
        expected_cli = study.get("cli_executable")
        actual_cli = row.get("cli_executable")
        if expected_cli and row["capture_status"] == "recorded":
            for key in ("path", "sha256", "size_bytes"):
                if not actual_cli or actual_cli.get(key) != expected_cli.get(key):
                    row["issues"].append(issue("pinned_cli_mismatch", "effective_options.json#/cli_executable", key))
        if row.get("tasks_sha256") and study.get("frozen_tasks_sha256") != row["tasks_sha256"]:
            row["issues"].append(issue("frozen_tasks_mismatch", "provenance.json#/tasks_sha256", "Run used a different task file"))
    pairs = []
    if set(arms) == {"on", "off"}:
        for task in study["tasks"]:
            for rep in reps:
                pair = [r for r in cells if r["task_id"] == task and r["rep"] == rep]
                mismatches = []
                available = all(r["controls"] for r in pair)
                if available:
                    for key, expected in (("output_limit_environment", output_limit),
                                          ("result_size_environment", result_size),
                                          ("declared_mcp_tool_metadata", result_size)):
                        if expected is not None:
                            values = [r.get(key) for r in pair]
                            if values[0] != values[1]:
                                mismatches.append(key)
                    for key in CONTROL_KEYS:
                        values = [r["controls"].get(key) for r in pair]
                        if any(v is None for v in values) or values[0] != values[1]:
                            mismatches.append(key)
                    for key in ("scientific_inventory", "data_preflight", "source_sha256", "tasks_sha256"):
                        values = [r.get(key) for r in pair]
                        if all(v is not None for v in values) and values[0] != values[1]:
                            mismatches.append(key)
                    if study.get("cli_executable"):
                        for key in ("cli_version", "cli_executable", "timeout_environment"):
                            values = [r.get(key) for r in pair]
                            if any(v is None for v in values) or values[0] != values[1]:
                                mismatches.append(key)
                        expected_timeout = str(study.get("execution", {}).get("mcp_timeout_ms"))
                        if any(any(str(r["timeout_environment"].get(k)) != expected_timeout for k in TIMEOUT_KEYS) for r in pair):
                            mismatches.append("declared_timeout_environment")
                pairs.append({"task_id": task, "rep": rep, "controls_available": available,
                              "mismatched_controls": mismatches})
    any_issues = bool(issues or any(c["issues"] for c in cells) or any(p["mismatched_controls"] for p in pairs))
    all_recorded = all(c["capture_status"] == "recorded" for c in cells)
    status = "needs_review" if any_issues else "ready_for_orchestrator_review" if all_recorded else "pending"
    return {"schema_version": "1.0", "checked_at": datetime.now(timezone.utc).isoformat(),
            "study_root": str(root), "status": status, "issues": issues,
            "expected_cells": len(cells), "terminal_cells": sum(c["capture_status"] != "pending" for c in cells),
            "matched_pairs": pairs, "cells": cells,
            "scientific_validation": "Not established by execution acceptance. Independent evidence review is required.",
            "known_cost_usd": sum(c["total_cost_usd"] for c in cells if isinstance(c["total_cost_usd"], (int, float))),
            "cells_with_unknown_cost": sum(c["total_cost_usd"] is None for c in cells)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study_root", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    result = audit_study(args.study_root)
    content = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.out:
        args.out.write_text(content)
    else:
        print(content, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
