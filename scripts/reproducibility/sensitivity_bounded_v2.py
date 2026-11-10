"""POST-HOC parsing sensitivity; never changes the frozen primary v2 analysis.

Accept exactly one complete JSON object embedded in text, without repair or
coercion. All bracket/brace candidates must be balanced. Balanced bracketed
prose containing no object candidate (e.g. index/value lists) is skipped and
ungraded. Objects inside array wrappers and unmatched delimiters are rejected.
A second object is ambiguous even when identical. Delimiters inside JSON strings are ignored. Duplicate
keys, nonfinite values, deep-parser failures, malformed objects, and incomplete
objects fail closed. Frozen v2 field, arithmetic and evidence rules then apply
unchanged. Prose is retained but never endorsed.
"""

from __future__ import annotations

from copy import deepcopy
import argparse
import csv
import hashlib
import importlib.util
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
PARSER_REVISION = "posthoc-single-balanced-json-object-v2"
LABEL = "POST-HOC PARSING SENSITIVITY; primary v2 unchanged"


def _module(name):
    spec = importlib.util.spec_from_file_location("_posthoc_" + name, HERE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


analysis = _module("summarize_bounded_v2")
scorer, base = analysis.scorer, analysis.base


def extract_answer(text):
    result = {"revision": PARSER_REVISION, "status": "invalid", "answer": None,
              "span": None, "errors": [], "surrounding_prose": None, "prose_review": "needs_review"}
    if text is None or (type(text) is str and not text.strip()):
        return dict(result, status="missing")
    if type(text) is not str:
        return dict(result, errors=["Expected original final-answer text"])
    try:
        whole = json.loads(text, object_pairs_hook=scorer._unique_object, parse_constant=scorer._reject_constant)
    except (ValueError, TypeError, RecursionError, OverflowError):
        pass
    else:
        if type(whole) is not dict:
            return dict(result, errors=["A complete non-object JSON value is not an answer object"])
    objects, position = [], 0
    while True:
        start = next((index for index in range(position, len(text)) if text[index] in "{}[]"), None)
        if start is None:
            break
        if text[start] in "}]":
            return dict(result, errors=["Unmatched delimiter outside an object candidate"])
        stack, quoted, escaped, end, contains_object = [], False, False, None, False
        for index in range(start, len(text)):
            char = text[index]
            if quoted:
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == '"':
                    quoted = False
            elif char == '"':
                quoted = True
            elif char in "{[":
                stack.append(char)
                contains_object = contains_object or char == "{"
            elif char in "}]":
                if not stack or stack.pop() != {"}": "{", "]": "["}[char]:
                    return dict(result, errors=["Mismatched container delimiters; no repair performed"])
                if not stack:
                    end = index + 1
                    break
        if end is None:
            return dict(result, errors=["Unbalanced object candidate; no repair performed"])
        if text[start] == "[":
            if contains_object:
                return dict(result, errors=["Object inside array wrapper is not a standalone answer"])
            position = end
            continue  # Ungraded numerical/index-list prose is not an answer object.
        try:
            candidate = scorer._parse_object(text[start:end])
        except (ValueError, TypeError, RecursionError, OverflowError):
            return dict(result, errors=["Invalid object candidate: duplicate keys, nonfinite values, nesting, or syntax"])
        objects.append((candidate, start, end))
        if len(objects) > 1:
            return dict(result, errors=["Multiple complete objects are ambiguous"])
        position = end
    if len(objects) != 1:
        return dict(result, errors=["No complete JSON object found"])
    answer, start, end = objects[0]
    return dict(result, status="extracted", answer=answer, span=[start, end],
                surrounding_prose=(text[:start] + text[end:]).strip())


def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sensitivity(primary_summary_path):
    primary_path = Path(primary_summary_path).resolve()
    primary, primary_hash = base._read(primary_path)
    if primary.get("answer_extraction_policy") != scorer.EXTRACTION_POLICY:
        raise ValueError("Sensitivity requires the unchanged primary v2 summary")
    paths = {"score_bounded_v2.py": "scorer_sha256", "summarize_bounded_v2.py": "summarizer_sha256",
             "score_bounded.py": "v1_scorer_sha256", "summarize_bounded.py": "v1_summarizer_sha256"}
    for name, field in paths.items():
        if _sha(HERE / name) != primary[field]:
            raise ValueError("Frozen analysis source hash mismatch: " + name)
    cohort = base._cohort(primary["cohort_directory"])
    if cohort["hashes"] != primary["frozen_input_sha256"]:
        raise ValueError("Frozen cohort differs from the primary summary")
    expected = cohort["expected"]
    planned = {(task, attempt) for task, ids in expected.items() for attempt in ids}
    original_rows = primary["attempt_rows"]
    if (len(original_rows) != len(planned) or primary["scheduled_attempts"] != len(planned)
            or {(r["task_id"], r["attempt_id"]) for r in original_rows} != planned):
        raise ValueError("Primary rows must uniquely preserve every scheduled identity")
    outcomes, rows, inputs = [], [], []
    fields = ("answer_status", "decision_correct", "scores_correct", "evidence_complete", "structured_deliverable_supported")
    for original in original_rows:
        task, attempt = original["task_id"], original["attempt_id"]
        row = {"task_id": task, "attempt_id": attempt, "record_status": original["record_status"],
               "model_normal_completion": original["model_normal_completion"],
               "primary_strict_raw_json_compliance": original["strict_raw_json_compliance"],
               "posthoc_eligible": False, "extraction_status": "unavailable"}
        row.update({"primary_" + field: original[field] for field in fields})
        row.update({field: None for field in fields})
        if original["record_status"] == "accepted":
            result_path = Path(original["result_path"]).resolve()
            result, digest = base._read(result_path, original["result_sha256"])
            if not result_path.is_relative_to(Path(primary["output_root"]).resolve()):
                raise ValueError("Result path is outside the primary run root")
            status, problem = base._bind(result, result_path, task, attempt, cohort)
            if status != "accepted":
                raise ValueError("Primary accepted result no longer binds: " + str(problem))
            inputs.append({"task_id": task, "attempt_id": attempt, "path": str(result_path), "sha256": digest})
            normal = result["terminal_status"] in {"completed", "cache_limited"} and result.get("stop_reason") == "end_turn"
            if normal is not original["model_normal_completion"]:
                raise ValueError("Primary completion metadata mismatch")
            if normal:
                extraction = extract_answer(result["final_text"])
                supplied = (extraction["answer"] if extraction["status"] == "extracted"
                            else None if extraction["status"] == "missing" else "INVALID_POSTHOC_FINAL")
                outcome = scorer.evaluate_answer(supplied, cohort["references"][task], result["observed_calls"])
                outcome.update(attempt_id=attempt, runner_status=result["terminal_status"],
                               raw_final_answer=result["final_text"], posthoc_extraction=extraction,
                               original_primary_answer_status=original["answer_status"],
                               primary_result_sha256=digest, analysis_label=LABEL)
                row.update(posthoc_eligible=True, extraction_status=extraction["status"])
                row.update({field: outcome[field] for field in fields})
                outcomes.append(outcome)
        rows.append(row)
    report = scorer.v1.summarize(outcomes, expected)
    report.update(analysis_label=LABEL, parser_revision=PARSER_REVISION,
                  study_id=primary["study_id"], primary_summary_sha256=primary_hash,
                  primary_summary_path=str(primary_path), primary_unchanged=True,
                  selection_policy="All scheduled IDs retained; only primary-accepted normal end_turn records are parsed. Missing/incomplete records remain unavailable.",
                  parser_policy=__doc__, strict_format_policy="Original primary raw-format flags retained; extraction never makes them compliant.",
                  scientific_scope="Structured answer sensitivity only; no prose, biological, or causal-tree validation",
                  new_api_calls=0, new_scientific_calls=0, gpu_jobs=0, attempt_rows=rows)
    for task, aggregate in report["tasks"].items():
        source = primary["tasks"][task]
        aggregate["primary_counts"] = {**source["counts"], "valid_answers": source["answer_status_counts"].get("valid", 0)}
        aggregate["primary_agreement"] = deepcopy(source["agreement"])
        aggregate["strict_raw_json_compliant_answers_unchanged"] = source["strict_raw_json_compliant_answers"]
    manifest = {"analysis_label": LABEL, "parser_revision": PARSER_REVISION,
                "primary_summary": {"path": str(primary_path), "sha256": primary_hash},
                "result_inputs": inputs, "frozen_cohort_inputs": deepcopy(cohort["hashes"]),
                "source_sha256": {name: _sha(HERE / name) for name in (*paths, Path(__file__).name)}}
    compact = {key: report[key] for key in ("analysis_label", "parser_revision", "study_id", "scheduled_attempts", "recorded_attempts", "denominator_basis", "primary_summary_sha256", "primary_unchanged", "selection_policy", "strict_format_policy", "scientific_scope", "new_api_calls")}
    compact["source_sha256"] = manifest["source_sha256"]
    compact["tasks"] = {}
    for task, aggregate in report["tasks"].items():
        compact["tasks"][task] = {key: aggregate[key] for key in ("scheduled_attempts", "answer_status_counts", "counts", "rates_over_scheduled_attempts", "primary_counts", "strict_raw_json_compliant_answers_unchanged")}
        for label in ("agreement", "primary_agreement"):
            compact["tasks"][task][label] = {key: aggregate[label][key] for key in ("all_pairs", "comparable_pairs", "matching_pairs", "not_comparable_pairs", "agreement_over_comparable_pairs", "agreement_over_all_pairs")}
    return report, compact, manifest


def write(report, compact, manifest, directory):
    output = Path(directory).resolve()
    output.mkdir(parents=True, exist_ok=False)
    for name, value in (("summary.json", report), ("compact_summary.json", compact), ("source_manifest.json", manifest)):
        with (output / name).open("x") as handle:
            json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
            handle.write("\n")
    with (output / "attempts.csv").open("x", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(report["attempt_rows"][0]))
        writer.writeheader()
        writer.writerows(report["attempt_rows"])
    return str(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--primary-summary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report, compact, manifest = sensitivity(args.primary_summary)
    print(json.dumps({"output": write(report, compact, manifest, args.output), "analysis_label": LABEL,
                      "scheduled_attempts": report["scheduled_attempts"], "counts": compact["tasks"]}, indent=2))
