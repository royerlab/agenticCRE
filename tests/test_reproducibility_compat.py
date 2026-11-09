"""Synthetic compatibility controls; frozen evidence is never regenerated here."""

from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "scripts/reproducibility"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


score = load("compat_test_score", HERE / "score_bounded_v2_compat.py")
frozen = load("compat_test_frozen_score", HERE / "score_bounded_v2.py")
summary = load("compat_test_summary", HERE / "summarize_bounded_v2_compat.py")
sensitivity = load("compat_test_sensitivity", HERE / "sensitivity_bounded_v2_compat.py")
controls = load("compat_score_controls", ROOT / "tests/test_reproducibility_bounded_v2.py")
summary_controls = load("compat_summary_controls", ROOT / "tests/test_reproducibility_summary_v2.py")


def nested_text(depth):
    return '{"x":' + '[' * (depth - 1) + '0' + ']' * (depth - 1) + '}'


def test_archived_sources_remain_exact_and_private_injection_does_not_replace_them():
    pinned = {
        "score_bounded.py": "57ac5b9bb4db5898015896b7df1b54b0b935e3e6ec8e6852d4bbf7e79ae3c60f",
        "score_bounded_v2.py": "34d8acec3050ff4f2649df37397bef40eb54447bbd94df9ce0c4eed648b0838e",
        "summarize_bounded_v2.py": "894e52f44e2e46d779c80474d64e95fc64a0461413a234544fd3b714ad4a6a1f",
        "sensitivity_bounded_v2.py": "a80357bff091a5b1b37fd8f4dc8990287824613ef219a6a02400d31f7d64e6d9",
        "package_evidence.py": "0b4e5ac09ee59e76a4298cc6fe4b4f20ce3d8d849fb839e150af91248df19781",
    }
    assert {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in pinned} == pinned
    assert frozen.extract_answer.__code__.co_filename == str(HERE / "score_bounded_v2.py")
    assert score.extract_answer.__code__.co_filename == str(HERE / "score_bounded_v2_compat.py")


@pytest.mark.parametrize("depth", [1, 63, 64, 65, 1101])
@pytest.mark.parametrize("fenced", [False, True])
def test_explicit_boundary_has_same_semantics_independent_of_decoder_limit(depth, fenced):
    text = nested_text(depth)
    if fenced:
        text = "Prose.\n```json\n" + text + "\n```"
    ref, calls = controls.setup()
    outcome = score.evaluate_answer(text, ref, calls)
    extraction = outcome["v2_answer_extraction"]
    assert extraction["status"] == ("invalid" if depth > 64 else "fenced_json" if fenced else "raw_json")
    assert outcome["answer_status"] == "invalid"  # Deliberately wrong field schema.
    assert outcome["raw_final_answer"] == text
    if depth > 64:
        assert extraction["answer"] is None
    report = score.summarize([dict(outcome, attempt_id="a0")], {"R1": ["a0", "a1"]})
    assert report["scheduled_attempts"] == 2
    assert report["tasks"]["R1"]["agreement"]["comparable_pairs"] == 0
    json.dumps(report, allow_nan=False)


def test_delimiters_and_escaped_quotes_in_json_strings_do_not_count_as_nesting():
    ref, calls = controls.setup()
    answer = controls.helpers.answer(ref)
    answer["rationale"] = 'literal " escaped quote, \\ and ' + ('[{' * 2000)
    raw = json.dumps(answer)
    result = score.evaluate_answer(raw, ref, calls)
    assert result["structured_deliverable_supported"] is True
    assert result["raw_final_answer"] == raw
    assert sensitivity.extract_answer("An unmatched prose quote \"\n" + raw)["status"] == "extracted"


def test_unmatched_prose_quote_cannot_hide_deep_candidate():
    text = 'An unmatched prose quote "\n```json\n' + nested_text(1101) + '\n```'
    assert score.extract_answer(text)["answer"] is None
    assert sensitivity.extract_answer(text)["answer"] is None


@pytest.mark.parametrize("kind", ["deep", "cyclic", "deep_list"])
def test_direct_unsafe_controller_objects_are_rejected_without_deepcopy_or_retention(kind):
    answer = {}
    if kind == "cyclic":
        answer["x"] = answer
    elif kind == "deep_list":
        answer = []
        for _ in range(1100):
            answer = [answer]
    else:
        current = answer
        for _ in range(1100):
            current["x"] = {}
            current = current["x"]
    ref, calls = controls.setup()
    outcome = score.evaluate_answer(answer, ref, calls)
    assert outcome["answer_status"] == "invalid"
    assert outcome["raw_final_answer"] is None
    assert outcome["v2_answer_extraction"]["answer"] is None
    assert "no original final text" in outcome["controller_object_retention"]
    report = score.summarize([dict(outcome, attempt_id="a0")], {"R1": ["a0", "a1"]})
    assert report["tasks"]["R1"]["agreement"]["comparable_pairs"] == 0
    json.dumps(report, allow_nan=False)


def test_shared_containers_are_not_mistaken_for_cycles():
    shared = {"x": [1, 2]}
    value = {"a": shared, "b": shared}
    score.check_object_depth(value)
    assert score.extract_answer(value)["answer"] == value


@pytest.mark.parametrize("kind", ["raw", "fenced", "object", "missing", "wrong", "invalid"])
def test_within_boundary_frozen_decisions_numbers_evidence_and_metadata_are_unchanged(kind):
    ref, calls = controls.setup()
    for call in calls[1:]:
        call["arguments"]["legacy_scaffold"] = False
    answer = controls.helpers.answer(ref)
    if kind == "wrong":
        answer["scores"]["a"]["target_mean"] += 1
    supplied = {"raw": json.dumps(answer), "fenced": "```json\n" + json.dumps(answer) + "\n```",
                "object": answer, "missing": None, "wrong": answer, "invalid": '{"duplicate":1,"duplicate":2}'}[kind]
    observed = score.evaluate_answer(supplied, ref, calls)
    assert observed.pop("compatibility_boundary")["policy"] == score.COMPATIBILITY_POLICY
    assert observed == frozen.evaluate_answer(supplied, ref, calls)


def make_primary(tmp_path, maintained=True, deep=False):
    bundle = summary_controls.cohort(tmp_path)
    answer = summary_controls.old.helpers.answer(bundle[2]["R1"])
    text = nested_text(1101) if deep else "Explanation.\n" + json.dumps(answer)
    summary_controls.old.result(bundle, "a0", final_text=text)
    analysis = summary if maintained else summary_controls.frozen_summary
    report = analysis.summarize_study(bundle[0], bundle[1])
    path = tmp_path / "primary.json"
    path.write_text(json.dumps(report))
    return path, bundle


@pytest.mark.parametrize("maintained", [False, True])
def test_sensitivity_accepts_only_explicit_original_or_maintained_provenance(tmp_path, maintained):
    path, _ = make_primary(tmp_path, maintained)
    before = path.read_bytes()
    report, compact, manifest = sensitivity.sensitivity(path)
    assert report["primary_analysis_kind"] == ("maintained_v2_compatibility_summary" if maintained else "frozen_original_v2_primary")
    assert report["scheduled_attempts"] == 3
    assert report["tasks"]["R1"]["answer_status_counts"]["valid"] == 1
    assert report["primary_summary_sha256"] == hashlib.sha256(before).hexdigest()
    assert manifest["primary_summary"] == {"path": str(path), "sha256": hashlib.sha256(before).hexdigest()}
    assert compact["compatibility_boundary"]["policy"] == score.COMPATIBILITY_POLICY
    assert path.read_bytes() == before


@pytest.mark.parametrize("field", ["adapter_sha256", "summary_adapter_sha256", "frozen_summary_sha256", "max_answer_container_depth"])
def test_maintained_provenance_cannot_be_relabelled_or_weakened(tmp_path, field):
    path, _ = make_primary(tmp_path)
    primary = json.loads(path.read_text())
    primary["compatibility_boundary"][field] = "wrong"
    path.write_text(json.dumps(primary))
    with pytest.raises(ValueError, match="compatibility provenance"):
        sensitivity.sensitivity(path)


def test_compatibility_metadata_does_not_bypass_frozen_source_hash_validation(tmp_path):
    path, _ = make_primary(tmp_path)
    primary = json.loads(path.read_text())
    primary["scorer_sha256"] = "wrong"
    path.write_text(json.dumps(primary))
    with pytest.raises(ValueError, match="Frozen analysis source hash"):
        sensitivity.sensitivity(path)


def test_maintained_primary_to_sensitivity_retains_deep_invalid_attempt_and_missing_ids(tmp_path):
    path, _ = make_primary(tmp_path, deep=True)
    report, _, _ = sensitivity.sensitivity(path)
    assert report["scheduled_attempts"] == 3
    assert report["recorded_attempts"] == 1
    assert report["attempt_rows"][0]["answer_status"] == "invalid"
    assert report["outcomes"][0]["posthoc_extraction"]["answer"] is None
    assert report["outcomes"][0]["raw_final_answer"] == nested_text(1101)
    assert len(report["tasks"]["R1"]["missing_attempt_ids"]) == 2
    assert report["tasks"]["R1"]["agreement"]["comparable_pairs"] == 0


def test_two_maintained_clis_form_an_exclusive_hash_bound_offline_pipeline(tmp_path):
    _, bundle = make_primary(tmp_path, deep=True)
    summary_path = tmp_path / "maintained.json"
    subprocess.run([sys.executable, str(HERE / "summarize_bounded_v2_compat.py"),
                    "--cohort", str(bundle[0]), "--output-root", str(bundle[1]),
                    "--json", str(summary_path), "--csv", str(tmp_path / "maintained.csv")], check=True, capture_output=True, text=True)
    output = tmp_path / "posthoc"
    subprocess.run([sys.executable, str(HERE / "sensitivity_bounded_v2_compat.py"),
                    "--primary-summary", str(summary_path), "--output", str(output)], check=True, capture_output=True, text=True)
    report = json.loads((output / "summary.json").read_text())
    assert report["primary_summary_sha256"] == hashlib.sha256(summary_path.read_bytes()).hexdigest()
    assert report["scheduled_attempts"] == 3
    assert report["tasks"]["R1"]["answer_status_counts"]["invalid"] == 1


def test_ordinary_summary_scientific_trace_and_cost_fields_equal_frozen(tmp_path):
    bundle = summary_controls.cohort(tmp_path)
    answer = summary_controls.old.helpers.answer(bundle[2]["R1"])
    summary_controls.old.result(bundle, "a0", final_text=json.dumps(answer))
    expected = summary_controls.frozen_summary.summarize_study(bundle[0], bundle[1])
    actual = deepcopy(summary.summarize_study(bundle[0], bundle[1]))
    actual.pop("compatibility_boundary")
    actual.pop("analysis_entrypoint")
    for outcome in actual["outcomes"]:
        outcome.pop("compatibility_boundary")
    assert actual == expected
