"""Tests for the read-only historical tool-call audit."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "tool-access-evaluation" / "audit_calls.py"
spec = importlib.util.spec_from_file_location("audit_calls", SCRIPT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def _run(tmp_path, calls, raw=None, meta=None):
    root = tmp_path / "P1" / "on" / "rep0" / "attempt0001"
    root.mkdir(parents=True)
    (root / "design_result.json").write_text(json.dumps({"tool_calls": calls}))
    (root / "run_meta.json").write_text(json.dumps({
        "task_id": "P1", "arm": "on", "status": "completed",
        "wall_seconds": 42.5, "total_cost_usd": 0.125, "num_turns": 3,
        **(meta or {}),
    }))
    if raw is not None:
        (root / "raw_tool_calls.json").write_text(json.dumps(raw))
    return root


def test_mirrored_sdk_ids_are_one_call_and_nested_error_is_failure(tmp_path):
    call = {
        "tool_use_id": "stable-1", "tool_name": "mcp__prediction__predict_activity",
        "tool_output": [{"type": "text", "text": '{"isError":true,"error":"model unavailable"}'}],
    }
    root = _run(tmp_path, [call], [call])
    result = audit.audit_run(root)
    assert result["call_counts"] == {
        "raw_records": 2, "unique_calls": 1,
        "non_unique_or_unpaired_records": 1, "exact_idless_mirrors_removed": 0,
        "missing_stable_id": 0,
    }
    assert result["operational_call_outcomes"]["science"]["failure"] == 1
    assert result["scientific_task_outcome"] == "not_assessed"
    assert result["sdk_effort"] == {
        "wall_seconds": 42.5, "total_cost_usd": 0.125, "num_turns": 3,
    }
    assert result["source_sha256"]["design_result.json"] == hashlib.sha256(
        (root / "design_result.json").read_bytes()
    ).hexdigest()


def test_pending_submission_and_collected_wait_are_distinct(tmp_path):
    root = _run(tmp_path, [
        {"tool_use_id": "submit", "tool_name": "mcp__optimization__grelu_optimize",
         "tool_output": [{"type": "text", "text": '{"status":"submitted","run_id":"job-1"}'}]},
        {"tool_use_id": "wait", "tool_name": "mcp__optimization__grelu_optimize_wait",
         "tool_input": {"run_id": "job-1"},
         "tool_output": [{"type": "text", "text": '{"status":"completed","run_id":"job-1"}'}]},
        {"tool_use_id": "record", "tool_name": "mcp__synthesis__record_step",
         "tool_output": [{"type": "text", "text": '{"status":"recorded"}'}]},
    ])
    result = audit.audit_run(root)
    science = result["operational_call_outcomes"]["science"]
    assert (science["total"], science["pending"], science["success"]) == (2, 1, 1)
    assert science["accepted_async"] == science["collected_async"] == 1
    assert science["uncollected_async"] == 0
    assert result["operational_call_outcomes"]["infrastructure"]["success"] == 1


def test_unidentified_terminal_event_is_not_invented_as_call(tmp_path):
    root = _run(tmp_path, [], meta={"status": "timeout", "wall_seconds": float("nan")})
    (root / "tool_calls.jsonl").write_text(
        json.dumps({"event": "tool_end", "tool_name": "mcp__prediction__predict_activity"}) + "\n"
        + json.dumps({"tool_name": "mcp__prediction__predict_activity", "tool_output": {"status": "running"}}) + "\n"
    )
    result = audit.audit_run(root)
    assert result["call_counts"]["raw_records"] == 2
    assert result["call_counts"]["unique_calls"] == 1
    assert result["call_counts"]["missing_stable_id"] == 1
    assert result["operational_call_outcomes"]["science"]["pending"] == 1
    assert result["process_status"] == "time_limit"
    assert result["sdk_effort"]["wall_seconds"] is None
    assert any("Unpaired terminal event" in warning for warning in result["warnings"])


def test_published_evaluation_is_cross_check_not_source(tmp_path):
    root = _run(tmp_path, [{
        "tool_use_id": "one", "tool_name": "mcp__prediction__predict_activity",
        "tool_output": {"status": "completed"},
    }])
    (root / "evaluation.json").write_text(json.dumps({"tool_summary": {"science": {"failure": 10}}}))
    result = audit.audit_run(root)
    assert result["operational_call_outcomes"]["science"]["success"] == 1
    assert result["published_evaluation_check"] == {
        "present": True, "tool_summary_matches": False,
    }
    assert any("differs" in warning for warning in result["warnings"])


def test_cli_refuses_to_write_inside_study_archive(tmp_path):
    with pytest.raises(SystemExit):
        audit.main(["--study-root", str(tmp_path), "--output", str(tmp_path / "report.json")])
    assert not (tmp_path / "report.json").exists()


def test_exact_idless_cross_file_mirror_is_paired_but_repeats_remain(tmp_path):
    call = {
        "tool_name": "mcp__prediction__predict_activity",
        "tool_output": {"status": "completed"},
    }
    root = _run(tmp_path, [call, call], [call, call])
    result = audit.audit_run(root)
    assert result["call_counts"]["raw_records"] == 4
    assert result["call_counts"]["exact_idless_mirrors_removed"] == 2
    assert result["call_counts"]["unique_calls"] == 2
    assert result["operational_call_outcomes"]["science"]["success"] == 2


def test_legacy_run_identity_uses_task_and_replicate_path(tmp_path):
    root = tmp_path / "legacy" / "P1" / "rep0"
    root.mkdir(parents=True)
    (root / "run_meta.json").write_text(json.dumps({"status": "ok", "arm": "A"}))
    (root / "design_result.json").write_text(json.dumps({"tool_calls": []}))
    result = audit.audit_run(root)
    assert (result["task_id"], result["arm"], result["replicate"]) == ("P1", "A", "rep0")
    assert result["call_counts"]["unique_calls"] == 0
