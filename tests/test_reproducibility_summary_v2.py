"""V2-only analysis controls; synthetic recorded files, no provider calls."""

import csv
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


old = load("v2_summary_controls", ROOT / "tests/test_reproducibility_summary.py")
# Maintain the same behavior assertions on the versioned robustness entrypoint.
summary = load("bounded_v2_summary", ROOT / "scripts/reproducibility/summarize_bounded_v2_compat.py")
frozen_summary = load("bounded_v2_frozen_summary", ROOT / "scripts/reproducibility/summarize_bounded_v2.py")


def cohort(tmp_path, expected=None):
    bundle = old.cohort(tmp_path, expected)
    directory, _, refs, _, _ = bundle
    for reference in refs.values():
        reference["full_vector_evidence_aliases"] = []
    protocol = json.loads((directory / "protocol.json").read_text())
    protocol["answer_extraction_policy"] = summary.scorer.EXTRACTION_POLICY
    prepared = json.loads((directory / "prepared.json").read_text())
    for name, data in (("references.json", refs), ("protocol.json", protocol)):
        path = old.save(directory / name, data)
        prepared["files_sha256"][name] = hashlib.sha256(path.read_bytes()).hexdigest()
    old.save(directory / "prepared.json", prepared)
    return bundle


def test_fenced_answers_score_separately_from_strict_format_and_raw_traces(tmp_path):
    bundle = cohort(tmp_path)
    answer = json.dumps(old.helpers.answer(bundle[2]["R1"]))
    old.result(bundle, "a0", final_text="Control prose.\n```json\n" + answer + "\n```")
    old.result(bundle, "a1", final_text=answer)
    report = summary.summarize_study(bundle[0], bundle[1])
    assert report["tasks"]["R1"]["counts"]["structured_deliverable_supported"] == 2
    assert report["tasks"]["R1"]["strict_raw_json_compliant_answers"] == 1
    assert report["tasks"]["R1"]["strict_raw_json_compliance_rate_over_scheduled"] == 1 / 3
    assert report["tasks"]["R1"]["tool_request_trace_agreement"]["ordered"]["matching_pairs"] == 1
    assert report["attempt_rows"][2]["answer_extraction_status"] == "unavailable"
    assert report["v1_scorer_sha256"] == hashlib.sha256((ROOT / "scripts/reproducibility/score_bounded.py").read_bytes()).hexdigest()
    json_path, csv_path = tmp_path / "summary.json", tmp_path / "attempts.csv"
    summary.write_summary(report, json_path, csv_path)
    rows = list(csv.DictReader(csv_path.open()))
    assert [r["strict_raw_json_compliance"] for r in rows] == ["False", "True", ""]


def test_deep_invalid_final_retained_without_erasing_trace_or_planned_missingness(tmp_path):
    bundle = cohort(tmp_path)
    old.result(bundle, "a0", final_text='{"x":' + '[' * 1100 + '0' + ']' * 1100 + '}')
    report = summary.summarize_study(bundle[0], bundle[1])
    assert report["recorded_attempts"] == 1
    assert report["attempt_rows"][0]["answer_extraction_status"] == "invalid"
    task = report["tasks"]["R1"]
    assert task["agreement"]["observed_signatures"] == 0
    assert task["tool_request_trace_agreement"]["ordered"]["observed_attempts"] == 1
    assert len(task["missing_attempt_ids"]) == 2


def test_all_thirty_planned_missing_attempts_never_agree(tmp_path):
    expected = {task: [task + str(i) for i in range(10)] for task in ("R1", "R2", "R3")}
    bundle = cohort(tmp_path, expected)
    report = summary.summarize_study(bundle[0], bundle[1])
    assert report["scheduled_attempts"] == len(report["attempt_rows"]) == 30
    assert report["recorded_attempts"] == 0
    for task in report["tasks"].values():
        assert len(task["missing_attempt_ids"]) == 10
        assert task["agreement"]["comparable_pairs"] == 0
        assert task["tool_request_trace_agreement"]["ordered"]["matching_pairs"] == 0
    assert report["cost_summary"]["all_planned_attempts_accounted"] is False


def test_v1_protocol_cannot_be_silently_rescored(tmp_path):
    bundle = old.cohort(tmp_path)
    with pytest.raises(ValueError, match="v2 extraction policy"):
        summary.summarize_study(bundle[0], bundle[1])
