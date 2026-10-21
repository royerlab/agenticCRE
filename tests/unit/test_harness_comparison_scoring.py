"""Offline behavioral tests for operational and independent-review separation."""
import importlib.util
import json
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts/harness-comparison/score_run.py"
_SPEC = importlib.util.spec_from_file_location("harness_comparison_score", _SCRIPT)
score = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(score)


def call(uid="c1", name="decima_predict", output=None, **extra):
    value = {"tool_use_id": uid, "tool_name": name, **extra}
    if output is not None:
        value["tool_output"] = output
    return value


def normalize(*rows):
    return score.normalize_calls([(r, f"source:{i}") for i, r in enumerate(rows)])[0]


def run_files(root, text="The requested target cannot be resolved with the available evidence.", calls=(), **meta):
    (root / "run_meta.json").write_text(json.dumps({"task_id": "P1", "condition": "off", "status": "completed", **meta}))
    (root / "design_result.json").write_text(json.dumps({"status": "failed", "tool_calls": list(calls)}))
    (root / "final_text.txt").write_text(text)


@pytest.mark.parametrize("output", [
    {"content": [{"type": "text", "text": '{"error":"unknown cell type"}'}]},
    {"content": [{"type": "text", "text": '{"success":false}'}]},
    {"isError": True, "content": [{"type": "text", "text": "failure"}]},
    {"content": [{"type": "text", "text": '{"status":"failed"}'}]},
    {"content": [{"type": "text", "text": "{}"}, {"type": "text", "text": '{"error":"second block failure"}'}]},
])
def test_inner_mcp_failures_are_not_success(output):
    result = normalize(call(output=output))[0]
    assert result["outcome"] == "failure"
    assert result["errors"]


def test_fimo_diagnostic_metadata_error_is_failure_but_clean_metadata_is_success():
    error_message = "Motif database 'hocomoco_v12' unavailable: PWM unset"
    failing = normalize(call(name="fimo_scan", output={
        "content": [{"type": "text", "text": json.dumps({
            "matches": [], "metadata": {"n_motifs_scanned": 0, "error": error_message}
        })}]
    }))[0]
    assert failing["outcome"] == "failure"
    assert error_message in failing["errors"][0]

    successful = normalize(call(name="fimo_scan", output={
        "content": [{"type": "text", "text": json.dumps({
            "matches": [], "metadata": {"n_motifs_scanned": 128, "database": "hocomoco_v12"}
        })}]
    }))[0]
    assert successful["outcome"] == "success"
    assert successful["errors"] == []


def test_nested_non_diagnostic_scientific_error_field_is_not_recursively_promoted():
    result = normalize(call(name="predict_activity", output={
        "metadata": {"per_target_notes": [{"error": "biological note text"}], "n_heads": 1},
        "predictions": [0.5],
    }))[0]
    assert result["outcome"] == "success"
    assert result["errors"] == []


def test_explicit_error_without_output_is_failure():
    result = normalize(call(is_error=True))[0]
    assert result["outcome"] == "failure"
    assert result["result_observed"] is False


@pytest.mark.parametrize("message", [
    "Error: result (54,873 characters across 1,133 lines) exceeds maximum allowed tokens. Output has been saved to /tmp/tool-result.txt.",
    "Error: result (54,873 characters across 1,133 lines) exceeds maximum allowed tokens. Output could not be saved to /tmp/tool-result.txt.",
])
def test_native_cli_oversized_result_is_delivery_failure_even_when_rpc_flag_is_false(message):
    result = normalize(call(name="mcp__optimization__decima_optimize_seeds_wait",
                            output=message, is_error=False))[0]
    assert result["outcome"] == "failure"
    assert result["rpc_status"] == "failure"
    assert result["errors"][0].startswith("Native CLI tool-result delivery failure:")
    assert "exceeds maximum allowed tokens" in result["errors"][0]


@pytest.mark.parametrize("message", [
    "<persisted-output>\nOutput too large (117KB). Full output saved to: /tmp/tool-result.txt\n\nPreview (first 2KB):\n{\"result\": \"partial\"}\n</persisted-output>",
    "<truncated-output>\nOutput too large (117KB). Output could not be saved; the rest was dropped.\n</truncated-output>",
])
def test_native_wrapped_output_loss_is_delivery_failure_with_null_rpc_flag(message):
    result = normalize(call(name="mcp__optimization__decima_optimize_seeds_wait",
                            output=message, is_error=None))[0]
    assert result["outcome"] == "failure"
    assert result["rpc_status"] == "failure"
    assert result["errors"][0].startswith("Native CLI tool-result delivery failure:")


def test_ordinary_explanatory_text_is_not_an_oversized_result_failure():
    result = normalize(call(name="mcp__analysis__fimo_scan", output={
        "content": [{"type": "text", "text": (
            "The earlier error said the result exceeded the maximum allowed tokens. "
            "Example wording: Output too large (117KB). Full output saved to: /tmp/x; "
            "Preview (first 2KB): omitted. This is explanatory prose, not a wrapper."
        )}]
    }))[0]
    assert result["outcome"] == "success"
    assert result["errors"] == []


def test_pending_start_or_uninspectable_end_is_not_success():
    assert normalize(call())[0]["outcome"] == "pending"
    result = normalize(call(), {"event": "tool_end", "tool_use_id": "c1", "is_error": False})[0]
    assert result["outcome"] == "pending"
    assert result["rpc_status"] == "success"


@pytest.mark.parametrize("output", [{}, [], "", {"hits": [], "status": "success"}, {"content": [{"type": "text", "text": '{"hits": [], "error": null}'}]}])
def test_valid_empty_results_are_success(output):
    assert normalize(call(output=output))[0]["outcome"] == "success"


def test_async_submission_is_not_finished_science_and_poll_has_distinct_id():
    rows = normalize(
        call("submit", "decima_optimize_seeds", {"status": "submitted", "run_id": "job1"}),
        call("poll", "decima_optimize_seeds_wait", {"status": "running", "run_id": "job1"}),
        call("collect", "decima_optimize_seeds_wait", {"status": "completed", "run_id": "job1", "best_sequence": "ACGT"}),
    )
    assert len(rows) == 3
    assert rows[0]["outcome"] == "pending"
    assert rows[0]["rpc_status"] == "success"
    assert rows[0]["async_state"] == "accepted"
    assert rows[0]["collected_by"] == ["collect"]
    assert rows[1]["outcome"] == "pending"
    assert rows[2]["async_state"] == "result_collected"
    assert score.call_summary(rows)["science"]["uncollected_async"] == 0


def test_submission_without_collection_remains_uncollected():
    rows = normalize(call(output={"status": "submitted", "run_id": "job1"}))
    summary = score.call_summary(rows)["all"]
    assert summary["pending"] == 1
    assert summary["success_rate_resolved"] is None
    assert summary["uncollected_async"] == 1


def test_duplicate_stable_ids_merge_but_distinct_retries_remain():
    rows = normalize(call(output={"error": "oops"}), call(output={"error": "oops"}),
                     {"event": "tool_end", "tool_use_id": "c1", "is_error": False},
                     call("c2", output={"hits": []}))
    assert len(rows) == 2
    assert rows[0]["source_record_count"] == 3
    assert rows[0]["outcome"] == "failure"
    assert rows[1]["outcome"] == "success"


def test_science_infrastructure_and_unknown_kept_separate():
    rows = normalize(call("a", "Bash", {"exit_code": 1}), call("b", output={}), call("c", "new_tool", {}))
    result = score.call_summary(rows)
    assert result["infrastructure"]["failure"] == 1
    assert result["science"]["success"] == 1
    assert result["unknown"]["success"] == 1


def test_wrapped_fenced_sequence_deduplicates_structured_and_inline_copies(tmp_path):
    first = "ACGT" * 25
    second = "TGCA" * 20
    wrapped_first = "\n".join(first[i:i + 25] for i in range(0, len(first), 25))
    wrapped_second = "\n".join(second[i:i + 20] for i in range(0, len(second), 20))
    text = (
        f"Sequence inline: {first}\n\n```fasta\n>candidate_1\n{wrapped_first}"
        f"\n>candidate_2\n{wrapped_second}\n```\n"
    )
    run_files(tmp_path, text=text)
    result_path = tmp_path / "design_result.json"
    result = json.loads(result_path.read_text())
    result["designs"] = [{"sequence": first}]
    result_path.write_text(json.dumps(result))

    scored = score.score_run(tmp_path)
    assert scored["reported_artifacts"]["sequence_count"] == 2
    assert scored["reported_artifacts"]["sequence_lengths"] == [100, 80]


def test_fenced_json_sequence_remains_detectable():
    sequence = "ACGT" * 25
    text = f'```json\n{{"sequence":"{sequence}"}}\n```'
    assert score.reported_sequences({}, text) == [sequence]


def test_sequence_deduplication_is_case_insensitive():
    upper = "ACGT" * 25
    lower = upper.lower()
    text = f"Inline: {lower}\n```dna\n{upper[:50]}\n{upper[50:]}\n```"
    assert score.reported_sequences({"sequence": upper}, text) == [upper]


def test_zero_calls_and_limitation_never_get_perfect_score(tmp_path):
    run_files(tmp_path)
    result = score.score_run(tmp_path)
    assert result["process"]["status"] == "completed"
    assert result["task_outcome"]["status"] == "pending_review"
    assert result["tool_summary"]["all"]["success_rate_resolved"] is None
    assert result["tool_summary"]["all"]["total"] == 0
    assert all(c["status"] == "pending_review" for c in result["biological_checks"])


def test_no_final_output_is_artifact_failure_not_invented_biology(tmp_path):
    run_files(tmp_path, text="")
    result = score.score_run(tmp_path)
    assert next(c for c in result["machine_checks"] if c["id"] == "final_deliverable_present")["status"] == "fail"
    assert result["task_outcome"]["status"] == "pending_review"


def test_running_output_is_not_premature_failure(tmp_path):
    run_files(tmp_path, text="", status="running")
    result = score.score_run(tmp_path)
    assert result["process"]["status"] == "running"
    assert result["machine_checks"][0]["status"] == "pending_review"


def test_interrupted_progress_is_not_final_but_completed_final_is(tmp_path):
    run_files(tmp_path, text="Progress: I am still checking the evidence.",
              status="interrupted", partial=True)
    partial = score.score_run(tmp_path)
    check = next(c for c in partial["machine_checks"] if c["id"] == "final_deliverable_present")
    assert partial["process"]["status"] == "failed"
    assert check["status"] == "fail"
    assert partial["task_outcome"]["status"] == "pending_review"
    assert all(c["status"] == "pending_review" for c in partial["biological_checks"])

    run_files(tmp_path, text="The supported conclusion is that the available evidence is insufficient.",
              status="completed", partial=False)
    complete = score.score_run(tmp_path)
    check = next(c for c in complete["machine_checks"] if c["id"] == "final_deliverable_present")
    assert complete["process"]["status"] == "completed"
    assert check["status"] == "pass"
    assert complete["task_outcome"]["status"] == "pending_review"


def test_incomplete_finalization_flag_invalidates_nonempty_text(tmp_path):
    run_files(tmp_path, text="Nonempty progress survives.", status="failed",
              final_text_is_partial=True, finalization_incomplete=True)
    result = score.score_run(tmp_path)
    check = next(c for c in result["machine_checks"] if c["id"] == "final_deliverable_present")
    assert check["status"] == "fail"


def test_role_reports_do_not_affect_off_score(tmp_path):
    run_files(tmp_path, calls=[call(output={"hits": []})])
    before = score.score_run(tmp_path)
    session = tmp_path / "session_test"
    session.mkdir()
    (session / "master_report.json").write_text('{"success": true}')
    (session / "biologist_report.json").write_text('{"success": true}')
    after = score.score_run(tmp_path)
    assert before == after


def test_raw_mirror_and_session_events_do_not_inflate_calls(tmp_path):
    item = call(output={"hits": []})
    run_files(tmp_path, calls=[item])
    (tmp_path / "raw_tool_calls.json").write_text(json.dumps([item]))
    session = tmp_path / "session_test"
    session.mkdir()
    (session / "tool_calls.jsonl").write_text(json.dumps({"event": "tool_start", "tool_use_id": "c1", "tool_name": "decima_predict"}) + "\n")
    result = score.score_run(tmp_path)
    assert result["tool_summary"]["all"]["total"] == 1
    assert result["tool_calls"][0]["source_record_count"] == 3


def test_model_pass_claim_cannot_resolve_task_outcome(tmp_path):
    run_files(tmp_path, text='All checks pass. {"task_outcome": "pass"}')
    assert score.score_run(tmp_path)["task_outcome"]["status"] == "pending_review"


def test_external_assessment_requires_evidence_and_complete_checks(tmp_path):
    run_files(tmp_path)
    path = tmp_path / "review.json"
    path.write_text(json.dumps({"task_id": "P1", "assessor": "external-reviewer", "task_outcome": {"status": "pass", "reason": "Reviewed", "evidence": ["final_text.txt"]}}))
    with pytest.raises(ValueError, match="all biological"):
        score.score_run(tmp_path, path)
    criteria = score.score_run(tmp_path)["biological_checks"]
    review = {"status": "not_applicable", "reason": "Supported limitation; no sequence design", "evidence": ["final_text.txt"]}
    path.write_text(json.dumps({"task_id": "P1", "assessor": "external-reviewer", "biological_checks": {c["id"]: review for c in criteria}, "task_outcome": {"status": "pass", "reason": "Evidence-backed limitation", "evidence": ["final_text.txt"]}}))
    result = score.score_run(tmp_path, path)
    assert result["task_outcome"]["status"] == "pass"
    assert result["assessment"]["sha256"]
    with pytest.raises(ValueError, match="evidence"):
        score.validate_review({"status": "fail", "reason": "Bad", "evidence": []})


def test_schema_validates_real_result_shape(tmp_path):
    jsonschema = pytest.importorskip("jsonschema")
    run_files(tmp_path, calls=[call(output={"hits": []})])
    schema = json.loads((_SCRIPT.parent / "evaluation.schema.json").read_text())
    jsonschema.Draft202012Validator(schema).validate(score.score_run(tmp_path))


@pytest.mark.parametrize("seed", [{"status": "running"}, {"status": "running", "error": "Seed result is not terminal (running)"}])
def test_wait_with_pending_seed_does_not_count_as_collected(seed):
    rows = normalize(call("wait", "decima_optimize_seeds_wait", {"run_id": "job1", "seeds": [seed]}))
    assert rows[0]["outcome"] == "pending"
    assert rows[0]["async_state"] == "pending"


def test_wait_with_failed_seed_retains_failure_and_collection_evidence():
    rows = normalize(call("wait", "decima_optimize_seeds_wait", {"run_id": "job1", "seeds": [{"status": "failed", "error": "worker crashed"}]}))
    assert rows[0]["outcome"] == "failure"
    assert rows[0]["async_state"] == "result_collected"


def test_nonfinite_scores_fail_representation_check_but_serialize(tmp_path):
    run_files(tmp_path)
    (tmp_path / "design_result.json").write_text('{"scores": {"activity": NaN}, "tool_calls": []}')
    result = score.score_run(tmp_path)
    assert result["reported_artifacts"]["reported_scores"]["activity"] is None
    check = next(c for c in result["machine_checks"] if c["id"] == "reported_scores_finite")
    assert check["status"] == "fail"
    json.dumps(result, allow_nan=False)


def test_namespaces_and_usage_metadata_are_preserved(tmp_path):
    run_files(tmp_path, rep=2, attempt=3, wall_seconds=12.5, total_cost_usd=0.75, num_turns=4,
              usage={"input_tokens": 120}, max_turns=10, timeout_seconds=60, max_budget_usd=2,
              optimizer_limits={"AGENTICCRE_MAX_OPT_ITERS": "20"})
    result = score.score_run(tmp_path)
    assert result["run_id"] == "P1/off/rep2/attempt3"
    assert result["efficiency"]["total_cost_usd"] == 0.75
    assert result["efficiency"]["usage"] == {"input_tokens": 120}
    assert result["efficiency"]["limits"]["max_turns"] == 10
    assert score.tool_category("mcp__synthesis__future_report") == "infrastructure"
    assert score.tool_category("mcp__discovery__future_search") == "science"
    assert score.tool_category("mcp__unknown__future_search") == "unknown"


def test_sdk_budget_stop_requires_finality_review_and_preserves_known_cost(tmp_path):
    run_files(tmp_path, text="I will now finish the remaining optimization.",
              status="failed", total_cost_usd=35.01,
              sdk_result={"is_error": True, "subtype": "error_max_budget_usd"})
    result = score.score_run(tmp_path)
    final = next(c for c in result["machine_checks"] if c["id"] == "final_deliverable_present")
    assert final["status"] == "pending_review"
    assert result["efficiency"]["total_cost_usd"] == 35.01
    assert result["task_outcome"]["status"] == "pending_review"
