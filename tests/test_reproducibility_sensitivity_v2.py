"""Synthetic post-hoc parser controls; no model, API, or scientific calls."""

from copy import deepcopy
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


m = load("bounded_sensitivity_control", ROOT / "scripts/reproducibility/sensitivity_bounded_v2_compat.py")
helpers = load("bounded_sensitivity_summary_control", ROOT / "tests/test_reproducibility_summary_v2.py")


@pytest.mark.parametrize("prefix,suffix", [("", ""), ("Reasoning first.\n", "\nMore prose."), ("```json\n", "\n```"), ("Here it is: ", "")])
def test_single_nested_object_with_json_escapes_is_extracted_without_repair(prefix, suffix):
    answer = {"text": 'quoted " brace } and {, literal ```', "nested": {"x": [1, 2, 3]}}
    extraction = m.extract_answer(prefix + json.dumps(answer) + suffix)
    assert extraction["status"] == "extracted"
    assert extraction["answer"] == answer
    assert extraction["surrounding_prose"] == (prefix + suffix).strip()


@pytest.mark.parametrize("prose", [
    "Indices [35,36,37] and values [0.4, 0.5]. ",
    "Index ranges [35-47, 49-59]. ",
    'A quoted-list string ["literal { brace }", "text"]. ',
])
def test_nonobject_bracketed_prose_is_retained_but_not_graded(prose):
    extraction = m.extract_answer(prose + '{"answer":1}')
    assert extraction["status"] == "extracted"
    assert extraction["answer"] == {"answer": 1}
    assert extraction["surrounding_prose"] == prose.strip()


@pytest.mark.parametrize("text", [
    '{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}', '{"x":1e9999}',
    '{"x":1} followed by {"x":1}', '{"x":1} followed by {"x":2}',
    '{"x":1} followed by {"x":NaN}', '{"x":1} followed by {"broken":',
    'before {not json} then {"x":1}', '{"x":', 'nothing to parse',
    '[{"x":1}]', 'Prose before [{"x":1}] and after.',
    'Prose ["prefix", {"x":1}, "suffix"] after.',
    'Unclosed [before {"x":1}', '{"x":1} followed by ]',
    'before } {"x":1}', 'before ] {"x":1}',
    '"escaped object: {\\"x\\":1}"',
    '{"x":' + '[' * 1100 + '0' + ']' * 1100 + '}',
])
def test_ambiguity_bad_json_nonfinite_and_deep_nesting_fail_closed(text):
    extraction = m.extract_answer(text)
    assert extraction["status"] == "invalid" and extraction["answer"] is None


def primary(tmp_path, mutate=None):
    bundle = helpers.cohort(tmp_path)
    answer = helpers.old.helpers.answer(bundle[2]["R1"])
    answer["scores"]["a"]["target_mean"] += 1  # Extraction must not repair arithmetic.
    calls = helpers.old.helpers.calls(bundle[2]["R1"])
    if mutate:
        mutate(answer, calls)
    path, _ = helpers.old.result(bundle, "a0", final_text="Explanation.\n" + json.dumps(answer), observed_calls=calls)
    helpers.old.result(bundle, "a1", final_text='Bad output {"x":1,"x":2}')
    # Primary provenance controls still bind the untouched frozen implementation.
    report = helpers.frozen_summary.summarize_study(bundle[0], bundle[1])
    summary_path = tmp_path / "primary.json"
    summary_path.write_text(json.dumps(report))
    return summary_path, path


def test_posthoc_extraction_retains_denominators_and_unchanged_numeric_evidence_rules(tmp_path):
    summary_path, result_path = primary(tmp_path)
    before = {p: p.read_bytes() for p in (summary_path, result_path)}
    report, compact, manifest = m.sensitivity(summary_path)
    assert report["scheduled_attempts"] == len(report["attempt_rows"]) == 3
    assert report["tasks"]["R1"]["primary_counts"]["valid_answers"] == 0
    assert report["tasks"]["R1"]["answer_status_counts"]["valid"] == 1
    assert report["attempt_rows"][0]["decision_correct"] is True
    assert report["attempt_rows"][0]["scores_correct"] is False
    assert report["attempt_rows"][0]["evidence_complete"] is True
    assert report["attempt_rows"][0]["structured_deliverable_supported"] is False
    assert report["attempt_rows"][0]["primary_strict_raw_json_compliance"] is False
    assert report["attempt_rows"][2]["posthoc_eligible"] is False
    assert report["tasks"]["R1"]["agreement"]["matching_pairs"] == 0
    assert len(manifest["result_inputs"]) == 2
    assert before == {p: p.read_bytes() for p in before}
    assert "POST-HOC" in compact["analysis_label"]
    m.write(report, compact, manifest, tmp_path / "sensitivity")
    with pytest.raises(FileExistsError):
        m.write(report, compact, manifest, tmp_path / "sensitivity")


def test_conflicting_call_id_is_not_promoted_to_supported_answer(tmp_path):
    def conflict(answer, calls):
        duplicate = deepcopy(calls[-1])
        duplicate["arguments"]["sequence"] = "conflicting"
        calls.append(duplicate)
    summary_path, _ = primary(tmp_path, conflict)
    report, _, _ = m.sensitivity(summary_path)
    assert report["outcomes"][0]["raw_conflicting_call_ids"]
    assert report["outcomes"][0]["evidence_complete"] is False
    assert report["outcomes"][0]["structured_deliverable_supported"] is False


def test_changed_result_bytes_fail_before_sensitivity_can_select_favorable_answers(tmp_path):
    summary_path, result_path = primary(tmp_path)
    with result_path.open("a") as handle:
        handle.write(" ")
    with pytest.raises(ValueError, match="hash|digest"):
        m.sensitivity(summary_path)


def test_repeated_primary_identity_cannot_replace_missing_attempt(tmp_path):
    summary_path, _ = primary(tmp_path)
    data = json.loads(summary_path.read_text())
    data["attempt_rows"][2] = deepcopy(data["attempt_rows"][0])
    summary_path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="scheduled identity"):
        m.sensitivity(summary_path)
