"""Deterministic, explicit, secret-safe evidence packaging without live study calls."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/tool-access-evaluation/package_access_evidence.py"
SPEC = importlib.util.spec_from_file_location("tool_access_evidence_package", SCRIPT)
packer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(packer)


def fixture_study(tmp_path):
    # Synthetic study. Every run id, date and file name below is made up for the test.
    root = tmp_path / "study"
    root.mkdir()
    (root / "code").mkdir()
    (root / "code/run_access_study.py").write_text("print('frozen runner')\n")
    (root / "runs").mkdir()
    cells = [{"run_id": "C1_B_rep0", "task_id": "C1", "arm": "B", "rep": 0},
             {"run_id": "C1_C_rep0", "task_id": "C1", "arm": "C", "rep": 0}]
    manifest = {"study_root": str(root), "cells": cells,
                "frozen_files": {"code/run_access_study.py": packer.sha(
                    (root / "code/run_access_study.py").read_bytes())}}
    (root / "study.json").write_text(json.dumps(manifest))
    (root / "study.sha256").write_text(packer.sha((root / "study.json").read_bytes()) + "\n")
    for name in ("input_manifest.json", "launch_ready.json", "launch_review.json"):
        (root / name).write_text("{}\n")
    preflight = tmp_path / "preflight"
    preflight.mkdir()
    controller_reference = preflight / "controller_reference.json"
    controller_reference.write_text('{"reference": "controller-only"}\n')
    (preflight / "scientific_parity_report.json").write_text('{"status":"pass"}\n')
    for cell in cells:
        run = root / "runs" / cell["run_id"]
        (run / "workspace").mkdir(parents=True)
        (run / "public_api").mkdir()
        meta = {**cell, "status": "completed", "cost_status": "known",
                "total_cost_usd": 0.1, "finished_at": "2026-11-09T20:00:00+00:00"}
        (run / "run_meta.json").write_text(json.dumps(meta))
        (run / "raw_messages.jsonl").write_text(json.dumps(
            {"type": "ResultMessage", "message": {"result": "Finished exactly."}}) + "\n")
        for name in ("tool_calls.jsonl", "scientific_events.jsonl", "native_rpc.jsonl",
                     "snapshot_index.jsonl"):
            (run / name).write_text("{}\n")
        for name in ("validation.json", "snapshot_validation.json", "effective_config.json"):
            (run / name).write_text("{}\n")
        (run / "prompt.txt").write_text("Prompt\n")
        (run / "public_api/science_api.py").write_text("def metadata(): pass\n")
        (run / "workspace/task.json").write_text("{}\n")
        (run / "workspace/context.json").write_text("{}\n")
        (run / "workspace/deliverable.json").write_text('{"answer":56}\n')
        (run / "workspace/analysis.py").write_text("print(56)\n")
        (run / "workspace/large.pkl").write_bytes(b"private binary")
        (run / "science-00001.log").write_text("science log\n")
        (run / ("optimizer_" + "a" * 32 + ".csv")).write_text("round,score\n0,0.5\n")
        (run / "cli_config").mkdir()
        (run / "cli_config/.claude.json").write_text("never archive this private config")
    (root / "runs/C1_B_rep0/workspace/link.py").symlink_to(root / "code/run_access_study.py")
    (root / "slurm").mkdir()
    (root / "slurm/12345.out").write_text("batch ended\n")
    (root / "slurm/study-12345.out").write_text("study batch ended\n")
    return root, preflight, controller_reference


def test_archive_deterministic_exact_raw_records_and_whitelist(tmp_path):
    root, preflight, reference = fixture_study(tmp_path)
    out1, out2 = tmp_path / "out1", tmp_path / "out2"
    first = packer.package(root, out1, reference, preflight)
    second = packer.package(root, out2, reference, preflight)
    assert first["archive_sha256"] == second["archive_sha256"]
    assert (out1 / "access_evidence.tar.gz").read_bytes() == (out2 / "access_evidence.tar.gz").read_bytes()
    assert hashlib.sha256((out1 / "access_evidence.tar.gz").read_bytes()).hexdigest() == first["archive_sha256"]
    manifest = json.loads((out1 / "evidence_manifest.json").read_text())
    paths = {row["path"] for row in manifest["files"]}
    assert "preflight/controller_reference.json" in paths
    assert "runs/C1_B_rep0/science-00001.log" in paths
    assert "runs/C1_B_rep0/optimizer_" + "a" * 32 + ".csv" in paths
    assert "runs/C1_B_rep0/workspace/analysis.py" in paths
    assert "runs/C1_B_rep0/final_text.txt" in paths
    assert "slurm/12345.out" in paths
    assert "slurm/study-12345.out" in paths
    assert all("cli_config" not in path and not path.endswith(".pkl") and not path.endswith("link.py") for path in paths)
    assert {row["path"] for row in manifest["excluded"]} >= {"runs/C1_B_rep0/workspace/link.py"}
    archive = out1 / "access_evidence.tar.gz"
    with tarfile.open(archive, "r:gz") as tar:
        members = tar.getmembers()
        assert [m.name for m in members] == sorted(m.name for m in members)
        assert all(m.mtime == 0 and m.uid == 0 and m.gid == 0 and m.mode == 0o644 for m in members)
        raw = tar.extractfile("runs/C1_B_rep0/raw_messages.jsonl").read()
        assert raw == (root / "runs/C1_B_rep0/raw_messages.jsonl").read_bytes()
        embedded = json.loads(tar.extractfile("EVIDENCE_MANIFEST.json").read())
        assert embedded == manifest
        assert tar.extractfile("runs/C1_B_rep0/final_text.txt").read() == b"Finished exactly."
    for row in manifest["files"]:
        assert row["sha256"] == packer.sha((tarfile.open(archive, "r:gz").extractfile(row["path"]).read()))


def test_secret_scanner_fails_without_printing_or_archiving_value(tmp_path):
    root, preflight, reference = fixture_study(tmp_path)
    secret = "sk-ant-" + "A" * 24
    (root / "runs/C1_C_rep0/raw_messages.jsonl").write_text(secret)
    output = tmp_path / "blocked"
    with pytest.raises(ValueError, match="Likely credential") as error:
        packer.package(root, output, reference, preflight)
    assert secret not in str(error.value)
    assert not output.exists()


def test_partial_pilot_requires_explicit_override_and_reports_missing(tmp_path):
    root, preflight, reference = fixture_study(tmp_path)
    (root / "runs/C1_C_rep0/run_meta.json").unlink()
    with pytest.raises(ValueError, match="missing/nonterminal/unknown-cost"):
        packer.package(root, tmp_path / "blocked", reference, preflight)
    assert not (tmp_path / "blocked").exists()
    output = tmp_path / "partial"
    result = packer.package(root, output, reference, preflight, allow_incomplete=True)
    assert result["incomplete_run_ids"] == ["C1_C_rep0"]
    manifest = json.loads((output / "evidence_manifest.json").read_text())
    assert {row["path"] for row in manifest["missing"]} >= {"runs/C1_C_rep0/run_meta.json"}


def test_archive_cap_fails_before_output_created(tmp_path):
    root, preflight, reference = fixture_study(tmp_path)
    with pytest.raises(ValueError, match="over cap"):
        packer.package(root, tmp_path / "too_small", reference, preflight,
                       max_archive_bytes=10)
    assert not (tmp_path / "too_small").exists()


def test_unknown_cancelled_attempt_raw_and_meta_retained_explicitly(tmp_path):
    root, preflight, reference = fixture_study(tmp_path)
    run = root / "runs/C1_C_rep0"
    meta = json.loads((run / "run_meta.json").read_text())
    meta.update(status="running", cost_status="unknown", total_cost_usd=None,
                finished_at=None)
    (run / "run_meta.json").write_text(json.dumps(meta))
    (run / "raw_messages.jsonl").write_text('{"type":"AssistantMessage","message":{"content":[]}}\n')
    output = tmp_path / "partial_cancelled"
    result = packer.package(root, output, reference, preflight, allow_incomplete=True)
    assert result["incomplete_run_ids"] == ["C1_C_rep0"]
    with tarfile.open(output / "access_evidence.tar.gz", "r:gz") as tar:
        assert json.loads(tar.extractfile("runs/C1_C_rep0/run_meta.json").read())["cost_status"] == "unknown"
        assert tar.extractfile("runs/C1_C_rep0/raw_messages.jsonl").read() == (
            run / "raw_messages.jsonl").read_bytes()
    manifest = json.loads((output / "evidence_manifest.json").read_text())
    assert {x["path"] for x in manifest["missing"]} >= {"runs/C1_C_rep0/final_text.txt"}


def test_status_field_name_is_not_mistaken_for_secret_value(tmp_path):
    root, preflight, reference = fixture_study(tmp_path)
    p = root / "runs/C1_C_rep0/raw_messages.jsonl"
    p.write_text(json.dumps({"type":"ResultMessage", "message":{
        "result":"done", "credential_status":{"ANTHROPIC_API_KEY":"present"}}}) + "\n")
    result = packer.package(root, tmp_path / "safe", reference, preflight)
    assert result["selected_files"] > 0


def test_existing_final_text_file_preserved_exactly(tmp_path):
    root, preflight, reference = fixture_study(tmp_path)
    exact = "Final answer from runtime\n"
    (root / "runs/C1_B_rep0/final_text.txt").write_text(exact)
    output = tmp_path / "with_final"
    packer.package(root, output, reference, preflight)
    with tarfile.open(output / "access_evidence.tar.gz", "r:gz") as tar:
        assert tar.extractfile("runs/C1_B_rep0/final_text.txt").read() == exact.encode()
    manifest = json.loads((output / "evidence_manifest.json").read_text())
    final = next(row for row in manifest["files"] if row["path"] == "runs/C1_B_rep0/final_text.txt")
    assert final["derived"] is False


def test_changed_frozen_code_blocks_archive(tmp_path):
    root, preflight, reference = fixture_study(tmp_path)
    (root / "code/run_access_study.py").write_text("print('modified')\n")
    with pytest.raises(ValueError, match="Frozen file hash mismatch"):
        packer.package(root, tmp_path / "blocked_code", reference, preflight)
    assert not (tmp_path / "blocked_code").exists()


def test_optional_symlinked_runtime_log_is_excluded(tmp_path):
    root, preflight, reference = fixture_study(tmp_path)
    run = root / "runs/C1_B_rep0"
    (run / "cli_stderr.txt").symlink_to(root / "launch_ready.json")
    output = tmp_path / "safe_symlink"
    packer.package(root, output, reference, preflight)
    manifest = json.loads((output / "evidence_manifest.json").read_text())
    assert {row["path"] for row in manifest["excluded"]} >= {"runs/C1_B_rep0/cli_stderr.txt"}
    assert "runs/C1_B_rep0/cli_stderr.txt" not in {row["path"] for row in manifest["files"]}


def test_unplanned_attempt_directory_blocks_archive(tmp_path):
    root, preflight, reference = fixture_study(tmp_path)
    (root / "runs/UNPLANNED_B_rep0").mkdir()
    with pytest.raises(ValueError, match="Unexpected unplanned attempt directories"):
        packer.package(root, tmp_path / "blocked_extra", reference, preflight)
    assert not (tmp_path / "blocked_extra").exists()
