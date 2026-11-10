"""Offline resume-control tests: no SDK, GPU, scientific model, or network calls."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/tool-access-evaluation/resume_access_study.py"
SPEC = importlib.util.spec_from_file_location("tool_access_resume", SCRIPT)
resume = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(resume)


def cell(run_id, arm, rep=0):
    return {"run_id": run_id, "task_id": "C1", "arm": arm, "rep": rep,
            "max_budget_usd": 7.0}


def write_attempt(runs_root, frozen_cell, *, subtype="success", status="completed",
                  cost=0.2, science_drained=None):
    p = runs_root / frozen_cell["run_id"]
    p.mkdir()
    tools = ["mcp__study__run_python"]
    if frozen_cell["arm"] == "C":
        tools += ["mcp__study__decima_filter_tasks", "mcp__study__decima_predict",
                  "mcp__study__decima_optimize"]
    is_error = subtype != "success"
    raw = {"subtype": subtype, "is_error": is_error, "num_turns": 41 if is_error else 9,
           "session_id": "fake-session", "total_cost_usd": cost}
    (p / "raw_messages.jsonl").write_text(json.dumps({"type": "ResultMessage", "message": raw}) + "\n")
    meta = {**{k: frozen_cell[k] for k in ("run_id", "task_id", "arm", "rep")},
            "status": status, "cost_status": "known", "total_cost_usd": cost,
            "sdk_result_subtype": subtype, "sdk_result_is_error": is_error,
            "num_turns": raw["num_turns"], "sdk_session_id": raw["session_id"],
            "finished_at": "2026-11-09T20:24:48+00:00", "rpc_thread_stuck": False,
            "science_thread_drained": science_drained, "startup_tools": tools,
            "validation_status": "pass" if not is_error else "unknown"}
    (p / "run_meta.json").write_text(json.dumps(meta))
    return p


def fixture_study(tmp_path):
    root = tmp_path / "study"
    root.mkdir()
    (root / "code").mkdir()
    (root / "code/run_access_study.py").write_text("# frozen runner placeholder\n")
    (root / "code/summarize_access_study.py").write_text("# frozen summary placeholder\n")
    runs = root / "runs"
    runs.mkdir()
    cells = [cell("C1_B_rep1", "B", 1), cell("C1_C_rep1", "C", 1),
             cell("C1_B_rep0", "B", 0)]
    manifest = {"study_root": str(root), "snapshot_root": "/fake/snapshot",
                "paths_file": "/fake/paths", "context": {"head_count": 3},
                "gates": ["gate1"], "cells": cells, "limits": {"total_api_budget_usd": 200}}
    manifest_path = root / "study.json"
    manifest_path.write_text(json.dumps(manifest))
    launch = root / "launch_ready.json"
    launch.write_text(json.dumps({"study_sha256": resume.digest(manifest_path),
                                  "authorization_kind": "user_autonomous",
                                  "gates_passed": ["gate1"]}))
    first = write_attempt(runs, cells[0])
    second = write_attempt(runs, cells[1], subtype="error_max_turns", status="failed",
                           cost=0.9, science_drained=True)
    review = root / "independent_resume_review.json"
    review.write_text(json.dumps({"decision": "GO", "study_sha256": resume.digest(manifest_path),
                                  "resume_controller_sha256": resume.digest(SCRIPT)}))
    receipt = root / "resume_ready.json"
    receipt.write_text(json.dumps({"schema_version": resume.RESUME_SCHEMA,
        "study_sha256": resume.digest(manifest_path),
        "launch_receipt_sha256": resume.digest(launch),
        "frozen_runner_sha256": resume.digest(root / "code/run_access_study.py"),
        "resume_controller_sha256": resume.digest(SCRIPT),
        "authorization_kind": "user_autonomous", "review_path": str(review),
        "review_sha256": resume.digest(review),
        "existing_run_meta_sha256": {p.name: resume.digest(p / "run_meta.json")
                                     for p in (first, second)}}))
    return root, manifest_path, launch, receipt, cells


def test_classifies_known_terminal_resource_cap_and_rejects_infra(tmp_path):
    runs = tmp_path / "runs"
    runs.mkdir()
    c = cell("C1_C_rep1", "C", 1)
    p = write_attempt(runs, c, subtype="error_max_turns", status="failed",
                      cost=0.90937775, science_drained=True)
    assert resume.classify_terminal(c, p)["classification"] == "recorded_resource_stop"
    meta = json.loads((p / "run_meta.json").read_text())
    meta["cost_status"] = "unknown"
    (p / "run_meta.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="unknown SDK cost"):
        resume.classify_terminal(c, p)
    meta["cost_status"] = "known"
    meta["sdk_result_subtype"] = "error_during_execution"
    (p / "run_meta.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="raw terminal mismatch"):
        resume.classify_terminal(c, p)


def test_prefix_and_receipt_binding_are_mandatory(tmp_path):
    root, manifest_path, launch, receipt_path, cells = fixture_study(tmp_path)
    manifest = resume.read_object(manifest_path)
    receipt = resume.read_object(receipt_path)
    prior, pending = resume.plan_resume(manifest, root / "runs", receipt)
    assert [r["classification"] for r in prior] == ["completed", "recorded_resource_stop"]
    assert [c["run_id"] for c in pending] == ["C1_B_rep0"]
    receipt["existing_run_meta_sha256"]["C1_C_rep1"] = "0" * 64
    with pytest.raises(ValueError, match="does not bind"):
        resume.plan_resume(manifest, root / "runs", receipt)
    receipt = resume.read_object(receipt_path)
    (root / "runs/C1_B_rep1").rename(root / "runs/prior-hidden")
    with pytest.raises(ValueError, match="Unexpected attempt directories"):
        resume.plan_resume(manifest, root / "runs", receipt)


def test_check_and_resume_preserve_prior_attempts_and_new_analysis(tmp_path, monkeypatch):
    root, manifest_path, launch, receipt, cells = fixture_study(tmp_path)
    calls = []
    class FakeBackend:
        def initialize(self):
            calls.append("initialize")
    def module(name):
        if name == "reference_preflight":
            return SimpleNamespace(verify_assets=lambda backend, context: calls.append("verify_assets"))
        raise AssertionError(name)
    fake_runner = SimpleNamespace(_verify_frozen_files=lambda manifest, path: calls.append("verify_frozen"),
                                  _module=module)
    def fake_summary(manifest_path, runs_root, output_dir):
        output_dir.mkdir(parents=True, exist_ok=False)
        (output_dir / "summary.json").write_text("{}")
    real_load = resume.load_module
    def fake_load(path, name):
        if name == "frozen_tool_access_runner":
            return fake_runner
        if name == "frozen_tool_access_summary":
            return SimpleNamespace(write_summary=fake_summary)
        return real_load(path, name)
    monkeypatch.setattr(resume, "load_module", fake_load)
    before = {c["run_id"]: resume.digest(root / "runs" / c["run_id"] / "run_meta.json")
              for c in cells[:2]}
    analysis = root / "analysis-resumed"
    check = resume.execute(manifest_path, root / "runs", launch, receipt, analysis,
                           check_only=True)
    assert check["pending_run_ids"] == ["C1_B_rep0"]
    assert not analysis.exists()
    def attempt(manifest, cell, backend, run_dir):
        calls.append("attempt:" + cell["run_id"])
        write_attempt(run_dir.parent, cell)
    result = resume.execute(manifest_path, root / "runs", launch, receipt, analysis,
                            backend_factory=lambda manifest: FakeBackend(), attempt_fn=attempt)
    assert result["status"] == "completed" and result["total_terminal_sessions"] == 3
    assert result["resource_stops"] == ["C1_C_rep1"]
    assert calls == ["verify_frozen", "verify_frozen", "initialize", "verify_assets", "attempt:C1_B_rep0"]
    assert all(resume.digest(root / "runs" / name / "run_meta.json") == hash_
               for name, hash_ in before.items())
    assert (analysis / "study_summary/summary.json").exists()
    assert "attempt_terminal" in (analysis / "lifecycle.jsonl").read_text()
    with pytest.raises(ValueError, match="does not bind exact existing attempt"):
        resume.execute(manifest_path, root / "runs", launch, receipt, analysis,
                       backend_factory=lambda manifest: FakeBackend(), attempt_fn=attempt)


def test_resume_receipt_rejects_changed_runner_and_review(tmp_path):
    root, manifest_path, launch, receipt_path, cells = fixture_study(tmp_path)
    runner_path = root / "code/run_access_study.py"
    manifest = resume.read_object(manifest_path)
    resume.verify_approval(manifest_path, launch, receipt_path, manifest, runner_path)
    runner_path.write_text("# changed frozen runner\n")
    with pytest.raises(ValueError, match="frozen_runner_sha256 mismatch"):
        resume.verify_approval(manifest_path, launch, receipt_path, manifest, runner_path)
    runner_path.write_text("# frozen runner placeholder\n")
    review_path = root / "independent_resume_review.json"
    review_path.write_text(json.dumps({"decision": "NO GO", "study_sha256": resume.digest(manifest_path),
                                       "resume_controller_sha256": resume.digest(SCRIPT)}))
    with pytest.raises(ValueError, match="review hash mismatch"):
        resume.verify_approval(manifest_path, launch, receipt_path, manifest, runner_path)
