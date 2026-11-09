"""Summarize a frozen bounded replay cohort without launching or grading prose.

Only scheduled attempt IDs enter study denominators. Each result is bound to the
frozen configuration, selected prompt, fixture package, and task/replicate/attempt
path. Missing, unreadable, ambiguous, or incompatible records remain unavailable
observations, never successful attempts or agreeing missing values. Scripted
offline controls and unplanned smoke runs cannot enter live study performance.

Tool-trace agreement compares exact recorded tool names and argument objects,
with call multiplicity. Ordered traces are not causal decision-tree equivalence;
multisets also discard ordering. Trace comparisons require a trusted, normal
model completion and usable call records, independently of final JSON validity.
A recorded zero-tool completion is an explicit empty trace; missing/incomplete
runs never receive an empty fallback. Missing/invalid structured answers never
contribute decision agreement. Tool errors remain in operational counts. No
rationale or silent-failure verdict is inferred.

Costs are controller-recorded amounts, not provider invoices. Missing accounting
is unknown, not zero, and unknown reserved spend is reported separately.
"""

from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import csv
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re


SCORER_PATH = Path(__file__).resolve().with_name("score_bounded.py")
SPEC = importlib.util.spec_from_file_location("_bounded_summary_scorer", SCORER_PATH)
scorer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scorer)
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,199}\Z")
TERMINAL = {"completed", "cache_limited", "limited", "timeout", "cancelled", "error", "pending"}
CSV_FIELDS = (
    "task_id", "attempt_id", "replicate_id", "record_status", "runner_status", "stop_reason",
    "model_normal_completion", "answer_status", "decision_correct", "scores_correct",
    "evidence_complete", "structured_deliverable_supported", "model_calls", "tool_call_count",
    "replay_hits", "cache_miss_calls", "schema_invalid_calls", "invalid_request_calls", "unknown_tool_calls",
    "hit_fraction_over_all_calls", "hit_fraction_over_valid_requests",
    "known_cost_usd", "unknown_cost_reserved_usd", "cost_status", "cost_accounting_complete",
    "ordered_tool_trace_sha256", "multiset_tool_trace_sha256", "result_path", "result_sha256",
)


def _key(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _digest(value):
    return hashlib.sha256(_key(value).encode("ascii")).hexdigest()


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _reject(value):
    raise ValueError("nonfinite JSON constant")


def _decode(data):
    value = json.loads(data, object_pairs_hook=_pairs, parse_constant=_reject)
    _key(value)  # Also rejects overflow-to-infinity JSON numbers.
    return value


def _read(path, expected_sha256=None):
    data = Path(path).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError(f"Frozen input digest mismatch: {Path(path).name}")
    return _decode(data), digest


def _money(value):
    try:
        return value if type(value) in (int, float) and math.isfinite(value) and value >= 0 else None
    except OverflowError:
        return None


def _ratio(n, d):
    return n / d if d else None


def _cohort(directory):
    directory = Path(directory).resolve()
    prepared, prepared_hash = _read(directory / "prepared.json")
    frozen, hashes = {}, {"prepared.json": prepared_hash}
    for name in ("expected_attempts.json", "references.json", "protocol.json", "runtime_config.json", "tasks.json"):
        expected_hash = prepared.get("files_sha256", {}).get(name)
        if type(expected_hash) is not str:
            raise ValueError(f"Preparation does not freeze {name}")
        frozen[name], hashes[name] = _read(directory / name, expected_hash)
    expected, refs = frozen["expected_attempts.json"], frozen["references.json"]
    # Reuse the scorer's scheduled-universe validation; no attempts are synthesized here.
    scorer.summarize([], expected)
    if any(not SAFE_ID.fullmatch(task) or any(not SAFE_ID.fullmatch(a) for a in ids)
           for task, ids in expected.items()):
        raise ValueError("Scheduled task/attempt IDs must be safe path components")
    tasks = frozen["tasks.json"]
    if type(tasks) is not list or any(type(t) is not dict for t in tasks):
        raise ValueError("Frozen tasks must be objects")
    prompts = {}
    for task in tasks:
        if (type(task.get("id")) is not str or task["id"] in prompts
                or type(task.get("prompt")) is not str or not task["prompt"].strip()):
            raise ValueError("Missing or ambiguous frozen task prompt")
        prompts[task["id"]] = task["prompt"]
    if set(expected) != set(refs) or set(expected) != set(prompts):
        raise ValueError("Frozen task, reference, and scheduled universes differ")
    protocol = frozen["protocol.json"]
    if protocol.get("study_attempts") != sum(map(len, expected.values())):
        raise ValueError("Scheduled attempt count differs from frozen protocol")
    for task, reference in refs.items():
        if reference.get("task_id") != task:
            raise ValueError("Reference task identity mismatch")
        scorer.evaluate_answer(None, reference, [])  # Validate before inspecting outcomes.
    return {"directory": directory, "prepared": prepared, "hashes": hashes,
            "expected": expected, "references": refs, "prompts": prompts,
            "config": frozen["runtime_config.json"], "protocol": protocol}


def _cost(result):
    known = _money(result.get("known_cost_usd"))
    reserved = _money(result.get("unknown_cost_reserved_usd"))
    status = result.get("cost_status")
    live = result.get("live") is True
    complete = live and known is not None and reserved == 0 and status == "known"
    return {"known_cost_usd": known if live else None,
            "unknown_cost_reserved_usd": reserved if live else None,
            "cost_status": status if live and type(status) is str and status in {"known", "unknown"} else "unavailable",
            "cost_accounting_complete": complete}


def _bind(result, path, task, attempt, cohort):
    if type(result) is not dict:
        return "invalid_result", "Result is not a JSON object"
    if (result.get("task_id") != task or result.get("attempt_id") != attempt
            or result.get("replicate_id") != path.parent.parent.name):
        return "incompatible_result", "Result identity differs from its planned path"
    if result.get("live") is not True:
        return "excluded_non_live", "Scripted/offline results are not live study outcomes"
    config = cohort["config"]
    bindings = {"configuration_sha256": _digest(config),
                "task_prompt_sha256": _digest(cohort["prompts"][task]),
                "fixture_package_sha256": config["fixture_package"]["sha256"]}
    if any(result.get(k) != v for k, v in bindings.items()):
        return "incompatible_result", "Result is not bound to the frozen configuration/prompt/fixtures"
    if (type(result.get("schema_version")) is not int or result["schema_version"] != 1
            or result.get("runtime_id") != "standalone-single-agent-frozen-observations-v1"
            or result.get("scientific_dispatch") != "disabled"
            or type(result.get("terminal_status")) is not str or result["terminal_status"] not in TERMINAL
            or type(result.get("observed_calls")) is not list
            or type(result.get("final_text")) is not str):
        return "invalid_result", "Required runtime result metadata is malformed or absent"
    if result["terminal_status"] in {"completed", "cache_limited"} and (
            result.get("stop_reason") != "end_turn" or not result["final_text"].strip()):
        return "invalid_result", "Normal-completion metadata contradicts the recorded final response"
    return "accepted", None


def _trace(evaluation, calls, normal_completion):
    if not normal_completion or evaluation["calls"]["conflicting_call_ids"]:
        return None, None
    seen, requests = {}, []
    for call in calls:
        required = {"id", "tool", "arguments", "replay_status", "outcome_status", "response"}
        if (type(call) is not dict or not required <= call.keys()
                or any(type(call[k]) is not str or not call[k].strip()
                       for k in ("id", "tool", "replay_status", "outcome_status"))):
            return None, None
        # A well-recorded schema-invalid request is still an observed request;
        # its arguments need not be a valid tool-input object to compare traces.
        if call["id"] in seen:
            if seen[call["id"]] != _key(call):
                return None, None
            continue  # Mirrored logging is not another actual request.
        seen[call["id"]] = _key(call)
        requests.append({"tool": call["tool"], "arguments": deepcopy(call["arguments"])})
    return requests, sorted(deepcopy(requests), key=_key)


def _groups(signatures, denominator):
    present = [s for s in signatures if s is not None]
    counts = Counter(_key(s) for s in present)
    groups = [{"signature": json.loads(k), "sha256": hashlib.sha256(k.encode("ascii")).hexdigest(), "count": n}
              for k, n in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]
    matching = sum(n * (n - 1) // 2 for n in counts.values())
    comparable = len(present) * (len(present) - 1) // 2
    all_pairs = denominator * (denominator - 1) // 2
    return {"observed_attempts": len(present), "unavailable_attempts": denominator - len(present),
            "coverage": _ratio(len(present), denominator), "groups": groups,
            "matching_pairs": matching, "comparable_pairs": comparable, "all_pairs": all_pairs,
            "not_comparable_pairs": all_pairs - comparable,
            "agreement_over_all_pairs": _ratio(matching, all_pairs),
            "agreement_over_comparable_pairs": _ratio(matching, comparable)}


def summarize_study(cohort_directory, output_root):
    """Read fixed inputs and one runtime-result snapshot per planned attempt."""
    cohort = _cohort(cohort_directory)
    root = Path(output_root).resolve()
    evaluations, rows, consumed = [], [], set()
    for task, attempts in cohort["expected"].items():
        for attempt in attempts:
            paths = sorted((root / task).glob(f"*/{attempt}/result.json"))
            consumed.update(paths)
            row = {"task_id": task, "attempt_id": attempt, "replicate_id": None,
                   "record_status": "missing_result", "record_problem": "No runtime result found",
                   "result_path": None, "result_sha256": None, "candidate_result_paths": [str(p) for p in paths],
                   "runner_status": "unavailable", "stop_reason": None, "model_normal_completion": False,
                   "model_calls": None, "tool_call_count": None, "known_cost_usd": None,
                   "unknown_cost_reserved_usd": None, "cost_status": "unavailable",
                   "cost_accounting_complete": False, "ordered_tool_trace": None, "multiset_tool_trace": None,
                   "ordered_tool_trace_sha256": None, "multiset_tool_trace_sha256": None}
            row.update({key: None for key in ("replay_hits", "cache_miss_calls", "schema_invalid_calls",
                                             "invalid_request_calls", "unknown_tool_calls",
                                             "hit_fraction_over_all_calls", "hit_fraction_over_valid_requests")})
            result, accepted = None, False
            if len(paths) > 1:
                row.update(record_status="ambiguous_result", record_problem="Multiple result paths for one planned attempt")
            elif paths:
                path = paths[0]
                row.update(result_path=str(path), replicate_id=path.parent.parent.name)
                try:
                    data = path.read_bytes()
                    row["result_sha256"] = hashlib.sha256(data).hexdigest()
                    result = _decode(data)
                    status, problem = _bind(result, path, task, attempt, cohort)
                    row.update(record_status=status, record_problem=problem)
                    accepted = status == "accepted"
                    if type(result) is dict:
                        row.update(_cost(result))
                except (ValueError, OSError) as exc:
                    row.update(record_status="invalid_result", record_problem=str(exc))
            if accepted:
                evaluation = scorer.evaluate_answer(result.get("final_text"), cohort["references"][task], result["observed_calls"])
                row.update(runner_status=result["terminal_status"], stop_reason=result.get("stop_reason"),
                           model_calls=result.get("model_calls"), tool_call_count=len(result["observed_calls"]))
                dispositions = Counter(c.get("replay_status") for c in result["observed_calls"]
                                       if type(c) is dict and type(c.get("replay_status")) is str)
                hits, misses = dispositions["hit"], dispositions["cache_miss"]
                row.update(replay_hits=hits, cache_miss_calls=misses,
                           schema_invalid_calls=dispositions["schema_invalid"],
                           invalid_request_calls=dispositions["invalid_request"],
                           unknown_tool_calls=dispositions["unknown_tool"],
                           hit_fraction_over_all_calls=_ratio(hits, len(result["observed_calls"])),
                           hit_fraction_over_valid_requests=_ratio(hits, hits + misses))
                row["model_normal_completion"] = (result["terminal_status"] in {"completed", "cache_limited"}
                                                  and result.get("stop_reason") == "end_turn")
                ordered, multiset = _trace(evaluation, result["observed_calls"], row["model_normal_completion"])
                row.update(ordered_tool_trace=ordered, multiset_tool_trace=multiset,
                           ordered_tool_trace_sha256=_digest(ordered) if ordered is not None else None,
                           multiset_tool_trace_sha256=_digest(multiset) if multiset is not None else None)
                evaluations.append(dict(evaluation, attempt_id=attempt, runner_status=result["terminal_status"]))
            else:
                evaluation = scorer.evaluate_answer(None, cohort["references"][task], [])
            row.update({k: evaluation[k] for k in ("answer_status", "decision_correct", "scores_correct",
                                                  "evidence_complete", "structured_deliverable_supported")})
            rows.append(row)
    summary = scorer.summarize(evaluations, cohort["expected"])
    for task, aggregate in summary["tasks"].items():
        selected = [r for r in rows if r["task_id"] == task]
        n = aggregate["scheduled_attempts"]
        normal = sum(r["model_normal_completion"] for r in selected)
        aggregate.update(record_status_counts=dict(Counter(r["record_status"] for r in selected)),
                         model_normal_completions=normal,
                         model_normal_completion_rate=_ratio(normal, n),
                         tool_request_trace_agreement={
                             "eligibility": "Bound live result, normal model completion, and usable call records; independent of final JSON validity",
                             "empty_trace_policy": "Observed zero-tool normal completions are empty traces; missing/incomplete results are unavailable, never empty",
                             "ordered_scope": "Exact ordered tool+arguments requests including multiplicity; not causal decision-tree equivalence",
                             "multiset_scope": "Exact tool+arguments multiset including multiplicity; discards all order",
                             "ordered": _groups([r["ordered_tool_trace"] for r in selected], n),
                             "multiset": _groups([r["multiset_tool_trace"] for r in selected], n)})
    excluded = [str(p) for p in sorted(root.glob("*/*/*/result.json")) if p not in consumed]
    summary.update(study_id=cohort["protocol"]["study_id"], cohort_directory=str(cohort["directory"]),
                   output_root=str(root), frozen_input_sha256=cohort["hashes"],
                   scorer_sha256=hashlib.sha256(SCORER_PATH.read_bytes()).hexdigest(),
                   summarizer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   attempt_rows=rows, unplanned_result_paths=excluded,
                   planned_attempts_with_result_files=sum(bool(r["candidate_result_paths"]) for r in rows),
                   accepted_attempts_for_scoring=len(evaluations),
                   study_performance_scope="Live scheduled bounded-replay attempts only; offline controls and unplanned smoke attempts excluded",
                   normal_completion_definition="terminal_status completed/cache_limited with stop_reason end_turn; independent of answer correctness",
                   silent_failure_assessment="not_performed; no prose-based or biological verdict",
                   cost_summary={
                       "recorded_known_cost_usd": math.fsum(r["known_cost_usd"] for r in rows if r["known_cost_usd"] is not None),
                       "recorded_unknown_cost_reserved_usd": math.fsum(r["unknown_cost_reserved_usd"] for r in rows if r["unknown_cost_reserved_usd"] is not None),
                       "attempts_with_known_amount_recorded": sum(r["known_cost_usd"] is not None for r in rows),
                       "attempts_with_complete_accounting": sum(r["cost_accounting_complete"] for r in rows),
                       "attempts_with_incomplete_or_missing_accounting": sum(not r["cost_accounting_complete"] for r in rows),
                       "all_planned_attempts_accounted": all(r["cost_accounting_complete"] for r in rows),
                       "interpretation": "Controller-recorded amounts only. Unknown reservations are not actual charges or an invoice guarantee; absent records are not zero-cost observations."})
    return summary


def write_summary(summary, json_path, csv_path):
    """Create both review artifacts exclusively; never overwrite source results."""
    json_path, csv_path = Path(json_path).resolve(), Path(csv_path).resolve()
    if json_path == csv_path or json_path.exists() or csv_path.exists():
        raise ValueError("Summary output paths must be different and new")
    for path in (json_path, csv_path):
        path.parent.mkdir(parents=True, exist_ok=True)
    with json_path.open("x", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    with csv_path.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(summary["attempt_rows"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--csv", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        summary = summarize_study(args.cohort, args.output_root)
        write_summary(summary, args.json, args.csv)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps({"scheduled_attempts": summary["scheduled_attempts"],
                      "recorded_attempts": summary["recorded_attempts"],
                      "json": str(args.json), "csv": str(args.csv)}))
    return 0


if __name__ == "__main__":
    main()
