#!/usr/bin/env python3
"""Inventory archived run4b sources without publishing private reviewer content.

The portal is a derived view, not an immutable run identifier. Match its timeline
against every current session, and separately check trace prompt/count/verdict.
Superseded directories are archival containers, not asserted independent attempts.
"""
import argparse
import ast
from collections import Counter, OrderedDict
import csv
import hashlib
import json
from pathlib import Path
import re


def read_json(path):
    return json.loads(path.read_text()) if path.is_file() else {}


def read_jsonl(path):
    if not path.is_file():
        return []
    # Malformed evidence must fail visibly, never disappear from the inventory.
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def identity(path):
    if not path.is_file():
        return {"path": str(path), "exists": False}
    return {"path": str(path), "exists": True, "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def timeline_builder(path):
    """Load only pure timeline helpers, without running the portal build/import."""
    names = {"spans", "parse_ts", "union_seconds", "fmt_dur", "short", "timeline_data"}
    tree = ast.parse(path.read_text())
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    if {node.name for node in nodes} != names:
        raise ValueError("Portal timeline helper set has changed")
    env = {"Counter": Counter, "OrderedDict": OrderedDict, "re": re,
           "ROLE_LABEL": {"": "Main agent (orchestrator)", "biologist": "Biologist",
                          "ai-ml-scientist": "ML scientist", "comp-biologist": "Computational biologist"},
           "ROLE_CLASS": {"": "orc", "biologist": "bio", "ai-ml-scientist": "mls", "comp-biologist": "cmp"}}
    module = ast.Module(body=nodes, type_ignores=[])
    exec(compile(module, str(path), "exec"), env)
    return env["timeline_data"]


def sequence_count(schema):
    designs = (schema or {}).get("designs") or []
    return sum(isinstance(d, dict) and bool(d.get("sequence")) for d in designs)


def session_inventory(path):
    records = read_jsonl(path / "tool_calls.jsonl")
    md = read_json(path / "metadata.json")
    counts = Counter(r.get("event", "missing_event") for r in records)
    starts = {r.get("tool_use_id") for r in records if r.get("event") == "tool_start"}
    ends = {r.get("tool_use_id") for r in records if r.get("event") == "tool_end"}
    return {"path": str(path), "session_id": md.get("session_id"),
            "metadata_status": md.get("status"), "start_time": md.get("start_time"),
            "end_time": md.get("end_time"), "tool_record_count": len(records),
            "tool_event_counts": dict(counts), "unmatched_start_id_count": len(starts - ends),
            "files": {name: identity(path / name) for name in
                      ["metadata.json", "tool_calls.jsonl", "observation_log.jsonl", "final_text.md"]}}


def inventory(source, portal_path, marks_path, builder_path):
    portal = read_json(portal_path)
    with marks_path.open(newline="") as handle:
        marks = list(csv.DictReader(handle))
    human_ids = sorted({row["run"] for row in marks})
    rubric_ids = sorted({row["item"] for row in marks})
    reviewer_count = len({row["reviewer"] for row in marks})
    # Only cohort membership and completeness leave the private source.
    cells = [(row["reviewer"], row["run"], row["item"]) for row in marks]
    portal_runs = {row["id"]: row for row in portal["runs"]}
    if len(portal_runs) != len(portal["runs"]):
        raise ValueError("Duplicate portal task IDs")
    build_timeline = timeline_builder(builder_path)
    logs = read_jsonl(source / "runs.jsonl")
    task_dirs = {p.name: p for p in source.iterdir() if p.is_dir() and re.fullmatch(r"[A-Z]\d+", p.name)}
    archived_ids = {p.name for p in (source / "_superseded").glob("*")
                    if p.is_dir() and re.fullmatch(r"[A-Z]\d+", p.name)}
    all_ids = sorted(set(task_dirs) | archived_ids | {row["item_id"] for row in logs} | set(human_ids))
    tasks = []
    for task in all_ids:
        rows = [r for r in logs if r["item_id"] == task]
        trace_path = source / "traces" / f"armA_{task}_rep00.json"
        trace = read_json(trace_path)
        sessions = sorted((source / task).glob("rep*/session_*"))
        current = [session_inventory(p) for p in sessions]
        pr = portal_runs.get(task)
        matched = []
        if pr:
            matched = [str(p) for p in sessions
                       if build_timeline(read_jsonl(p / "tool_calls.jsonl")) == pr["timeline"]]
        checks = None
        if pr:
            checks = {
                "trace_item_id": trace.get("item_id") == task,
                "prompt_exact": trace.get("prompt_verbatim") == pr.get("task"),
                "tool_count": len(trace.get("tool_calls") or []) == pr.get("meta", {}).get("tool_calls"),
                "verdict": (trace.get("schema_output") or {}).get("feasibility_verdict") == (pr.get("conclusion") or {}).get("verdict"),
                "sequence_count": sequence_count(trace.get("schema_output")) == (pr.get("conclusion") or {}).get("sequences"),
                "unique_exact_timeline_match": len(matched) == 1,
            }
        reps = []
        for rep in sorted((source / task).glob("rep*")):
            if not rep.is_dir():
                continue
            design = read_json(rep / "design_result.json")
            rm = read_json(rep / "run_meta.json")
            reps.append({"path": str(rep), "run_meta_status": rm.get("status"),
                         "done_sentinel": (rep / "DONE").exists(),
                         "design_envelope_sequence_present": bool(design.get("designed_sequence")),
                         "files": {n: identity(rep / n) for n in
                                   ["run_meta.json", "design_result.json", "trace.json", "final_text.txt", "DONE"]}})
        superseded = sorted((source / "_superseded" / task).glob("rep*/*"))
        tasks.append({"task_id": task, "human_cohort": task in human_ids,
                      "portal_member": pr is not None, "runlog_record_count": len(rows),
                      "runlog_statuses": [r.get("status") for r in rows],
                      "runlog_records": [{k: r.get(k) for k in
                         ["run_id", "replicate", "status", "appended_at", "n_tool_calls", "schema_valid", "recovered"]} for r in rows],
                      "posthoc_recovered_status_present": any(r.get("recovered") or r.get("status") == "ok_recovered" for r in rows),
                      "canonical_trace": identity(trace_path), "trace_status": trace.get("status"),
                      "trace_schema_present": bool(trace.get("schema_output")),
                      "trace_sequence_count": sequence_count(trace.get("schema_output")),
                      "trace_tool_call_count": len(trace.get("tool_calls") or []),
                      "trace_full_args_count": sum("full_args" in c for c in trace.get("tool_calls") or []),
                      "trace_full_return_count": sum("full_return" in c for c in trace.get("tool_calls") or []),
                      "trace_run_config": {k: trace.get("run_metadata", {}).get(k) for k in
                                           ["model", "harness_commit", "build_path", "max_opt_iters", "max_opt_inits"]},
                      "portal_identity_checks": checks,
                      "portal_matching_sessions": matched,
                      "portal_trace_fully_matched": all(checks.values()) if checks else None,
                      "current_sessions": current, "replica_artifacts": reps,
                      "superseded_containers": [{"path": str(p), "sessions": [session_inventory(s) for s in sorted(p.glob("session_*"))],
                                                 "run_meta": identity(p / "run_meta.json"), "trace": identity(p / "trace.json")}
                                                for p in superseded]})
    human_tasks = [t for t in tasks if t["human_cohort"]]
    return {"schema_version": 1, "scope": "Retrospective availability and derived-portal identity audit; not scientific correctness or first-attempt success",
            "sources": {"run_root": str(source), "runlog": identity(source / "runs.jsonl"),
                        "portal": identity(portal_path), "portal_builder": identity(builder_path),
                        "private_marks_source": identity(marks_path)},
            "human_cohort": {"task_ids": human_ids, "task_count": len(human_ids),
                             "rubric_item_ids": rubric_ids, "rubric_item_count": len(rubric_ids),
                             "reviewer_count": reviewer_count, "cell_count": len(marks),
                             "unique_cell_count": len(set(cells)),
                             "complete_rectangular_panel": len(cells) == len(set(cells)) == len(human_ids) * len(rubric_ids) * reviewer_count,
                             "portal_membership_exact": set(human_ids) == set(portal_runs)},
            "summary": {"attempted_task_count": len(tasks), "runlog_rows": len(logs),
                        "tasks_missing_runlog": [t["task_id"] for t in tasks if not t["runlog_record_count"]],
                        "tasks_outside_human_cohort": [t["task_id"] for t in tasks if not t["human_cohort"]],
                        "canonical_traces_available": sum(t["canonical_trace"]["exists"] for t in tasks),
                        "human_tasks_full_portal_trace_match": sum(t["portal_trace_fully_matched"] for t in human_tasks),
                        "human_tasks_unique_portal_timeline_match": sum(len(t["portal_matching_sessions"]) == 1 for t in human_tasks),
                        "human_tasks_native_schema_present": sum(t["trace_schema_present"] for t in human_tasks),
                        "human_tasks_trace_sequences_available": sum(t["trace_sequence_count"] > 0 for t in human_tasks),
                        "human_tasks_tool_records_available": sum(any(s["tool_record_count"] for s in t["current_sessions"]) for t in human_tasks),
                        "current_session_count": sum(len(t["current_sessions"]) for t in tasks),
                        "superseded_container_count": sum(len(t["superseded_containers"]) for t in tasks),
                        "posthoc_recovered_tasks": [t["task_id"] for t in tasks if t["posthoc_recovered_status_present"]]},
            "limitations": ["Availability of a sequence is not correctness, biological validity, or task success.",
                            "Current files can represent later attempts; superseded containers and runlog rows must not be treated as independent replicates without reconciliation.",
                            "Portal matching checks exact derived timelines plus prompt, tool count, verdict and sequence count; it does not prove byte identity of all displayed text or original human browser contents.",
                            "A reconstructed verdict cannot count as an autonomous native deliverable.",
                            "Tool event records count start/end events; trace tool calls count operations. These denominators differ.",
                            "No reviewer identities, marks or comments are included; only cohort membership and completeness are exported."],
            "tasks": tasks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--portal", type=Path, required=True)
    parser.add_argument("--marks", type=Path, required=True)
    parser.add_argument("--portal-builder", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output == args.source.resolve() or args.source.resolve() in output.parents:
        parser.error("Output must be outside the read-only archive")
    if output in {p.resolve() for p in [args.portal, args.marks, args.portal_builder]}:
        parser.error("Output cannot overwrite an input source")
    result = inventory(args.source, args.portal, args.marks, args.portal_builder)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
