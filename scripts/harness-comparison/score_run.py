#!/usr/bin/env python3
"""Artifact-only harness comparison scoring; stdlib only, never launches a model.

Tool success means recorded operational success, not biological correctness.
A separate assessment file is required to resolve scientific review criteria.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
FAILURE = {"error", "failed", "failure", "cancelled", "canceled", "timeout", "timed_out", "aborted"}
PENDING = {"pending", "running", "submitted", "accepted", "queued", "in_progress"}
INFRA = {"agent", "task", "taskoutput", "taskstop", "bash", "read", "write", "edit", "glob", "grep", "toolsearch", "todowrite", "askuserquestion", "record_step", "report_subagent", "verification_subagent", "tasklist", "taskget", "taskupdate", "taskcreate"}
SCIENCE_PREFIXES = ("decima_", "mammalian_", "grelu_", "census_", "jaspar_", "fimo_", "polygraph_", "borzoi_", "ledidi_", "motif_", "atac_", "similarity_", "zebrahub_", "zfin_", "atlas_", "tfmodisco_")
SCIENCE_NAMES = {"predict_activity", "optimize_sequence", "de_genes", "de_analysis", "filter_celltypes", "filter_tasks", "list_celltypes", "list_available_celltypes", "get_known_markers", "get_tss_coordinates", "extract_promoters", "peaks_from_de_genes", "score_motif_windows", "classify_tfs", "compute_qc_score", "multi_init_optimize", "scan_motifs", "websearch", "webfetch", "get_jaspar_motif_info", "summarize_motif_hits", "interpret_tfmodisco_results", "validate_motifs", "compare_to_literature", "compare_naturalness", "quick_ood_score", "batch_ood_analysis", "pareto_rank", "list_available_species", "refine_promoter_boundaries", "extract_genomic_sequences", "get_similarity_weights", "compare_candidates", "rank_candidates"}
ASSESSMENT_STATES = {"pending_review", "pass", "fail", "not_applicable"}
NATIVE_OVERSIZED_RESULT = re.compile(
    r"^\s*Error: result \(\s*[0-9,]+\s+characters across\s+[0-9,]+\s+lines?\)\s+"
    r"exceeds maximum allowed tokens\.\s+(?:"
    r"Output has been saved to\b|Output could not be saved to\b|"
    r"Failed to save output(?: to)?\b|Could not save output(?: to)?\b)"
    r".*$",
    re.IGNORECASE | re.DOTALL,
)
NATIVE_PERSISTED_OUTPUT = re.compile(
    r"^\s*<persisted-output>\s*Output too large \([^)]*\)\.\s*"
    r"Full output saved to:\s*[^\r\n]+.*?Preview \(first [^)]+\):.*?"
    r"</persisted-output>\s*$",
    re.IGNORECASE | re.DOTALL,
)
NATIVE_TRUNCATED_OUTPUT = re.compile(
    r"^\s*<truncated-output>\s*Output too large \([^)]*\).*?"
    r"could not be saved.*?rest was dropped.*?</truncated-output>\s*$",
    re.IGNORECASE | re.DOTALL,
)


def record(status, reason, evidence=()):
    return {"status": status, "reason": reason, "evidence": list(evidence)}


def read_json(path, warnings):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except (OSError, UnicodeError, ValueError) as exc:
        warnings.append(f"Cannot read {path.name}: {exc}")
        return None


def payloads(raw):
    """Yield envelopes and decoded payloads, without treating arbitrary data as errors."""
    if isinstance(raw, str):
        try:
            yield from payloads(json.loads(raw))
        except (ValueError, TypeError):
            if any(pattern.fullmatch(raw) for pattern in (
                NATIVE_OVERSIZED_RESULT, NATIVE_PERSISTED_OUTPUT, NATIVE_TRUNCATED_OUTPUT
            )):
                yield {"error": raw, "native_result_delivery_loss": True}
            return
    elif isinstance(raw, list):
        for value in raw:
            # MCP content arrays, not arbitrary result lists.
            if isinstance(value, dict) and value.get("type") == "text":
                yield from payloads(value.get("text"))
    elif isinstance(raw, dict):
        yield raw
        for key in ("content", "structuredContent"):
            if key in raw:
                yield from payloads(raw[key])
        if raw.get("type") == "text":
            yield from payloads(raw.get("text"))


def bare_name(name):
    return str(name or "unknown").rsplit("__", 1)[-1].lower()


def tool_category(name):
    full = str(name or "")
    server = full.split("__")[1] if full.startswith("mcp__") and len(full.split("__")) >= 3 else None
    if server == "synthesis":
        return "infrastructure"
    if server in {"prediction", "optimization", "analysis", "discovery", "mammalian"}:
        return "science"
    bare = bare_name(name)
    if bare in INFRA:
        return "infrastructure"
    if bare in SCIENCE_NAMES or bare.startswith(SCIENCE_PREFIXES):
        return "science"
    return "unknown"


def error_in(payload):
    if payload.get("native_result_delivery_loss") is True:
        return f"Native CLI tool-result delivery failure: {payload.get('error', '')}"
    if payload.get("isError") is True or payload.get("is_error") is True or payload.get("success") is False:
        return str(payload.get("error") or payload.get("message") or "Explicit error flag")
    metadata = payload.get("metadata")
    if isinstance(metadata, dict):
        if metadata.get("isError") is True or metadata.get("is_error") is True or metadata.get("success") is False:
            return str(metadata.get("error") or metadata.get("message") or "Explicit metadata error flag")
        diagnostic_error = metadata.get("error")
        if diagnostic_error not in (None, "", False, {}, []):
            return str(diagnostic_error)
    error = payload.get("error")
    if error not in (None, "", False, {}, []):
        return str(error)
    if str(payload.get("status", "")).lower() in FAILURE:
        return str(payload.get("message") or payload["status"])
    exit_code = payload.get("exit_code")
    if type(exit_code) is int and exit_code != 0:
        return f"exit_code={exit_code}"
    return None


def collect_call_records(root, result, warnings):
    records = []
    for index, call in enumerate(result.get("tool_calls") or []):
        if isinstance(call, dict):
            records.append((call, f"design_result.json#/tool_calls/{index}"))
    raw = read_json(root / "raw_tool_calls.json", warnings)
    if isinstance(raw, dict):
        raw = raw.get("tool_calls")
    if isinstance(raw, list):
        records.extend((call, f"raw_tool_calls.json#/{i}") for i, call in enumerate(raw) if isinstance(call, dict))
    paths = sorted(set(root.glob("session_*/tool_calls.jsonl")) | set(root.glob("tool_calls.jsonl")))
    for path in paths:
        try:
            lines = path.read_text().splitlines()
        except (OSError, UnicodeError) as exc:
            warnings.append(f"Cannot read {path.relative_to(root)}: {exc}")
            continue
        for lineno, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                call = json.loads(line)
            except ValueError:
                warnings.append(f"Invalid call JSON at {path.relative_to(root)}:{lineno}")
                continue
            if isinstance(call, dict):
                records.append((call, f"{path.relative_to(root)}:{lineno}"))
    return records


def normalize_calls(records):
    """Merge mirrors and start/end events only by stable SDK tool-use ID.

    Job/run IDs are deliberately not deduplication IDs: polls are distinct calls.
    Missing-ID records are retained separately, with a warning about comparability.
    """
    groups, warnings = {}, []
    for index, (call, reference) in enumerate(records):
        stable = call.get("tool_use_id") or call.get("tool_call_id") or call.get("id")
        if not isinstance(stable, (str, int)) or isinstance(stable, bool):
            stable = None
        if stable is None and call.get("event") in {"tool_end", "tool_failure"}:
            warnings.append(f"Unpaired terminal event without stable ID: {reference}")
            continue
        key = str(stable) if stable is not None else f"unidentified:{index}"
        groups.setdefault(key, []).append((call, reference, stable is not None))
    calls = []
    for key, entries in groups.items():
        names = {str(r.get("tool_name") or r.get("name")) for r, _, _ in entries if r.get("tool_name") or r.get("name")}
        if len(names) > 1:
            warnings.append(f"Conflicting tool names for stable ID {key}: {sorted(names)}")
        name = sorted(names)[0] if names else "unknown"
        outputs, errors, args, terminal = [], [], {}, False
        for row, _, _ in entries:
            args = row.get("tool_input") or row.get("input") or row.get("args") or args
            if row.get("event") in {"tool_end", "tool_failure"}:
                terminal = True
            if row.get("event") == "tool_failure":
                errors.append(str(row.get("error") or "tool_failure event"))
            direct = error_in(row)
            if direct:
                errors.append(direct)
            for field in ("tool_output", "output", "full_return"):
                if field in row and row[field] is not None:
                    outputs.append(row[field])
                    break
        decoded = [part for value in outputs for part in payloads(value)]
        errors.extend(error for part in decoded if (error := error_in(part)))
        states = {str(part.get("status", "")).lower() for part in decoded}
        # The parallel optimizer reports per-seed states rather than a top-level
        # status. A returned wait body is not proof every seed finished correctly.
        seeds = [seed for part in decoded if isinstance(part.get("seeds"), list)
                 for seed in part["seeds"] if isinstance(seed, dict)]
        seed_errors = [error for seed in seeds
                       if str(seed.get("status", "")).lower() not in PENDING
                       and (error := error_in(seed))]
        if seed_errors:
            errors.append(f"Batch contains {len(seed_errors)} failed seed result(s)")
            errors.extend(seed_errors)
        seed_pending = any(str(seed.get("status", "")).lower() in PENDING for seed in seeds)
        pending = bool(states & PENDING) or seed_pending
        accepted = bool(states & {"submitted", "accepted", "queued"})
        is_wait = bare_name(name).endswith("_wait")
        job_ids = {str(part[k]) for part in decoded for k in ("run_id", "job_id", "task_id") if part.get(k) is not None}
        if isinstance(args, dict):
            job_ids.update(str(args[k]) for k in ("run_id", "job_id", "task_id") if args.get(k) is not None)
        if errors:
            outcome, rpc = "failure", "failure"
        elif pending:
            outcome, rpc = "pending", "success"
        elif outputs:
            outcome, rpc = "success", "success"
        else:
            # An is_error=False end event lacks the body needed to detect inner MCP errors.
            outcome, rpc = "pending", "success" if terminal else "pending"
        if accepted:
            async_state = "accepted"
        elif is_wait and seeds and not seed_pending:
            async_state = "result_collected"
        elif is_wait and outcome == "success":
            async_state = "result_collected"
        elif job_ids and outcome == "failure":
            async_state = "failed"
        elif pending:
            async_state = "pending"
        else:
            async_state = "not_async"
        if errors and (accepted or is_wait) and async_state != "result_collected":
            async_state = "failed"
        call = {
            "call_id": key, "stable_id": entries[0][2], "tool_name": name,
            "category": tool_category(name), "outcome": outcome, "rpc_status": rpc,
            "async_state": async_state, "job_ids": sorted(job_ids),
            "result_observed": bool(outputs), "terminal_event_observed": terminal,
            "source_record_count": len(entries), "evidence": [ref for _, ref, _ in entries],
            "errors": list(dict.fromkeys(errors)),
        }
        calls.append(call)
        if not call["stable_id"]:
            warnings.append(f"Call lacks stable ID; cross-file deduplication unavailable: {key}")
    # Evidence of collection is linked, while submission itself stays a pending-work call.
    collected = {job: call["call_id"] for call in calls if call["async_state"] == "result_collected" for job in call["job_ids"]}
    for call in calls:
        call["collected_by"] = sorted({collected[job] for job in call["job_ids"] if job in collected and collected[job] != call["call_id"]})
    return calls, warnings


def call_summary(calls):
    summary = {}
    for category in ("all", "science", "infrastructure", "unknown"):
        subset = [c for c in calls if category == "all" or c["category"] == category]
        counts = Counter(c["outcome"] for c in subset)
        resolved = counts["success"] + counts["failure"]
        summary[category] = {
            "total": len(subset), "success": counts["success"], "failure": counts["failure"], "pending": counts["pending"],
            "success_rate_resolved": counts["success"] / resolved if resolved else None,
            "pending_fraction": counts["pending"] / len(subset) if subset else None,
            "accepted_async": sum(c["async_state"] == "accepted" for c in subset),
            "collected_async": sum(c["async_state"] == "result_collected" for c in subset),
            "uncollected_async": sum(c["async_state"] == "accepted" and not c["collected_by"] for c in subset),
        }
    return summary


def process_record(meta):
    state = str(meta.get("status", "")).lower()
    if meta.get("timed_out") is True or state in {"time_limit", "timeout", "timed_out"}:
        status = "time_limit"
    elif state in {"failed", "error", "cancelled", "canceled", "aborted", "interrupted"} or meta.get("launch_error"):
        status = "failed"
    elif state in {"running", "submitted", "queued", "planned"}:
        status = "running"
    elif state in {"completed", "ok", "success"}:
        status = "completed"
    else:
        status = "unknown"
    return record(status, "Launcher status; neither model self-report nor a scientific outcome.", ["run_meta.json#/status"] if meta else [])


def reported_sequences(result, text):
    candidates = []
    for key in ("designed_sequence", "sequence"):
        if isinstance(result.get(key), str) and result[key].strip():
            candidates.append(result[key].strip())
    for row in result.get("designs") or []:
        if isinstance(row, dict) and isinstance(row.get("sequence"), str) and row["sequence"].strip():
            candidates.append(row["sequence"].strip())

    # Fenced sequence blocks often wrap one DNA string across multiple lines.
    # Join consecutive DNA lines, using FASTA headers/blank lines to separate
    # records, and exclude the whole block from the inline scan below.
    def fenced_dna(match):
        block = match.group(1)
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        has_dna = any(re.fullmatch(r"[ACGTacgt]+", line) for line in lines)
        if not has_dna or any(
            not (line.startswith(">") or re.fullmatch(r"[ACGTacgt]+", line))
            for line in lines
        ):
            # Preserve JSON, prose, or source-code fences for the inline scan.
            return match.group(0)

        current = []

        def flush():
            if current:
                sequence = "".join(current)
                if len(sequence) >= 20:
                    candidates.append(sequence)
                current.clear()

        for line in block.splitlines():
            line = line.strip()
            if line.startswith(">") or not line:
                flush()
            else:
                current.append(line)
        flush()
        return " "

    prose = re.sub(r"```[^\n]*\n(.*?)```", fenced_dna, text, flags=re.DOTALL)
    # Supplement structured and fenced exports with contiguous DNA in prose.
    candidates.extend(re.findall(r"(?<![A-Za-z])[ACGTacgt]{20,}(?![A-Za-z])", prose))
    unique = {}
    for sequence in candidates:
        unique.setdefault(sequence.upper(), sequence)
    return list(unique.values())


def returned_strings(value):
    if isinstance(value, str):
        yield value
        try:
            decoded = json.loads(value)
        except ValueError:
            return
        yield from returned_strings(decoded)
    elif isinstance(value, dict):
        for item in value.values():
            yield from returned_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from returned_strings(item)


def apply_assessment(path, evaluation, criteria):
    """Apply a separate evidence-backed review; never consume the agent's own verdict."""
    assessment = json.loads(Path(path).read_text())
    if not isinstance(assessment, dict) or assessment.get("task_id") != evaluation["task_id"]:
        raise ValueError("Assessment task_id must match the run")
    if not isinstance(assessment.get("assessor"), str) or not assessment["assessor"].strip():
        raise ValueError("Assessment requires an assessor identifier")
    valid = {c["id"] for c in criteria}
    updates = assessment.get("biological_checks", {})
    if not isinstance(updates, dict) or set(updates) - valid:
        raise ValueError("Assessment contains unknown biological criterion IDs")
    for check in evaluation["biological_checks"]:
        if check["id"] in updates:
            check.update(validate_review(updates[check["id"]]))
    if "task_outcome" in assessment:
        outcome = validate_review(assessment["task_outcome"])
        if outcome["status"] == "pass":
            if any(c["status"] not in {"pass", "not_applicable"} for c in evaluation["biological_checks"]):
                raise ValueError("Task pass requires all biological criteria to be reviewed")
            if any(c["status"] == "fail" for c in evaluation["machine_checks"]):
                raise ValueError("Task pass conflicts with failed artifact checks")
        evaluation["task_outcome"] = outcome
    evaluation["assessment"] = {"assessor": assessment["assessor"], "path": str(Path(path).resolve()), "sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest()}


def validate_review(value):
    if not isinstance(value, dict) or value.get("status") not in ASSESSMENT_STATES:
        raise ValueError("Invalid review status")
    refs = value.get("evidence")
    if not isinstance(refs, list) or not all(isinstance(r, str) and r.strip() for r in refs):
        raise ValueError("Review evidence must be a list of references")
    if value["status"] != "pending_review" and not refs:
        raise ValueError("Resolved review requires evidence references")
    if not isinstance(value.get("reason"), str) or not value["reason"].strip():
        raise ValueError("Review requires a reason")
    return record(value["status"], value["reason"], refs)


def json_finite(value):
    """Represent nonfinite source numbers as null; raw artifacts retain originals."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: json_finite(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_finite(item) for item in value]
    return value


def score_run(run_dir, assessment_path=None):
    root = Path(run_dir)
    warnings = []
    meta = read_json(root / "run_meta.json", warnings) or {}
    result = read_json(root / "design_result.json", warnings) or {}
    if not isinstance(meta, dict) or not isinstance(result, dict):
        raise ValueError("run_meta.json and design_result.json must contain objects")
    text_path = root / "final_text.txt"
    text = text_path.read_text() if text_path.exists() else ""
    process = process_record(meta)
    task_id = str(meta.get("task_id") or meta.get("item_id") or "unknown")
    criteria_data = json.loads((HERE / "criteria.json").read_text())
    criteria = criteria_data["tasks"].get(task_id, [])
    if not criteria:
        warnings.append(f"No biological criteria registered for task {task_id}")
    raw_records = collect_call_records(root, result, warnings)
    calls, call_warnings = normalize_calls(raw_records)
    warnings.extend(call_warnings)
    sequences = reported_sequences(result, text)
    refs = ["final_text.txt", "design_result.json"]
    checks = []
    result_metadata = result.get("metadata") if isinstance(result.get("metadata"), dict) else {}
    partial_output = any(bool(container.get(key)) for container in (meta, result, result_metadata)
                         for key in ("partial", "final_text_is_partial", "finalization_incomplete"))
    sdk_terminal = meta.get("sdk_result") or result_metadata.get("sdk_result") or {}
    sdk_terminal_error = isinstance(sdk_terminal, dict) and sdk_terminal.get("is_error") is True
    if process["status"] in {"running", "unknown"}:
        output_state = "pending_review"
    elif partial_output or not text.strip():
        output_state = "fail"
    elif sdk_terminal_error:
        output_state = "pending_review"
    else:
        output_state = "pass"
    checks.append({"id": "final_deliverable_present", **record(output_state, "A terminal, non-partial final prose artifact is required; interrupted progress text is not a final deliverable. Text preceding an SDK error or budget stop needs finality review.", ["final_text.txt", "run_meta.json", "design_result.json"])})
    checks.append({"id": "reported_dna_valid", **record("not_applicable" if not sequences else "pass" if all(re.fullmatch(r"[ACGTacgt]+", s) for s in sequences) else "fail", "Alphabet check only; no target-specific scientific claim or fixed length is assumed.", refs)})
    outputs = [row[k] for row, _ in raw_records for k in ("tool_output", "output", "full_return") if k in row and row[k] is not None]
    observed = set(s for output in outputs for s in returned_strings(output))
    matched = [s for s in sequences if s in observed]
    checks.append({"id": "reported_dna_observed_in_tool_output", **record("not_applicable" if not sequences else "pass" if len(matched) == len(sequences) else "pending_review", "Exact returned-string match establishes trace linkage only; it does not validate the target, objective, sequence quality, or production by an optimizer.", [ref for _, ref in raw_records])})
    checks.append({"id": "tool_trace_available", **record("pass" if raw_records else "pending_review", "Zero calls are retained and success rates remain null; a scientific limitation can be valid without design calls.", [ref for _, ref in raw_records])})
    scores = result.get("scores")
    scores_ok = isinstance(scores, dict) and all(type(v) in (int, float) and math.isfinite(v) for v in scores.values())
    checks.append({"id": "reported_scores_finite", **record("not_applicable" if not scores else "pass" if scores_ok else "fail", "Checks score representation only, without a performance threshold; nonfinite source numbers are represented as null in this evaluation.", ["design_result.json#/scores"])})
    condition = str(meta.get("condition") or meta.get("arm") or "unknown")
    run_id = str(meta.get("run_id") or f"{task_id}/{condition}/rep{meta.get('rep', 'unknown')}/attempt{meta.get('attempt', root.name)}")
    evaluation = {
        "schema_version": "1.0", "criteria_version": criteria_data["version"],
        "run_id": run_id, "task_id": task_id,
        "condition": condition,
        "process": process,
        "task_outcome": record("pending_review", "Independent assessment of the request and supporting evidence is required; agent self-reports and reported scores are not ground truth.", refs),
        "machine_checks": checks,
        "biological_checks": [{"id": c["id"], "question": c["question"], **record("pending_review", c["review_guidance"], refs)} for c in criteria],
        "tool_calls": calls, "tool_summary": call_summary(calls),
        "reported_artifacts": {"sequence_count": len(sequences), "sequence_lengths": [len(s) for s in sequences], "sequences_linked_to_returns": len(matched), "reported_scores": json_finite(result.get("scores")), "scientific_validation": "not_assessed"},
        "efficiency": {
            "wall_seconds": json_finite(meta.get("wall_seconds")),
            "total_cost_usd": json_finite(meta.get("total_cost_usd")),
            "num_turns": meta.get("num_turns"), "usage": json_finite(meta.get("usage")),
            "limits": {key: json_finite(meta.get(key)) for key in ("max_turns", "timeout_seconds", "max_budget_usd", "optimizer_limits")},
        },
        "provenance": {"run_config": meta.get("run_config"), "provenance_sha256": meta.get("provenance_sha256"),
                       "task_prompt_sha256": meta.get("task_prompt_sha256"), "prompt_sha256": meta.get("prompt_sha256"),
                       "common_contract_sha256": meta.get("common_contract_sha256")},
        "warnings": warnings, "assessment": None,
    }
    if assessment_path is not None:
        apply_assessment(assessment_path, evaluation, criteria)
    return evaluation


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--assessment", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    output = args.out or args.run_dir / "evaluation.json"
    evaluation = score_run(args.run_dir, args.assessment)
    output.write_text(json.dumps(evaluation, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"evaluation": str(output), "process": evaluation["process"]["status"], "task_outcome": evaluation["task_outcome"]["status"], "calls": evaluation["tool_summary"]["all"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
