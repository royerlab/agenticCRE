"""Offline scope and duplicate checks for repeat staging."""
from __future__ import annotations

import importlib.util
import hashlib
import json
from pathlib import Path
import sys

import pytest


REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts/harness-comparison/prepare_repeats.py"
spec = importlib.util.spec_from_file_location("prepare_repeats", SCRIPT)
prepare_repeats = importlib.util.module_from_spec(spec)
assert spec.loader is not None
sys.modules[spec.name] = prepare_repeats
spec.loader.exec_module(prepare_repeats)


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")


def frozen_fixture(tmp_path: Path):
    study_root = tmp_path / "frozen-study"
    snapshot = study_root / "snapshot"
    snapshot.mkdir(parents=True)
    marker = snapshot / "runtime.txt"
    marker.write_text("unchanged frozen runtime\n")
    snapshot_manifest = {"algorithm": "sha256", "files": {
        "runtime.txt": {"sha256": prepare_repeats.sha256_file(marker), "size_bytes": marker.stat().st_size}
    }}
    write_json(study_root / "snapshot_manifest.json", snapshot_manifest)
    (study_root / "source_revision.patch").write_text("frozen source patch\n")
    cli = tmp_path / "claude"
    cli.write_text("#!/bin/sh\necho 'test-cli 1.0'\n")
    cli.chmod(0o755)
    manifest_path = study_root / "snapshot_manifest.json"
    study = {
        "schema_version": "harness-comparison-study-v1",
        "study_root": str(study_root), "snapshot_root": str(snapshot),
        "snapshot_manifest_sha256": prepare_repeats.sha256_file(manifest_path),
        "source_patch_sha256": prepare_repeats.sha256_file(study_root / "source_revision.patch"),
        "runtime_asset_sources": {},
        "tasks": ["P1", "L3", "Z3"], "arms": ["on", "off"],
        "replicates": [0, 1, 2, 3, 4], "attempt": 1, "automatic_retries": False,
        "model": "claude-opus-4-8", "effort": "xhigh", "max_turns": 60,
        "max_budget_usd": 35, "timeout_seconds": 21000,
        "resources": {"partition": "gpu", "gres": "gpu:a100:1", "cpus": 8, "memory": "96G",
                       "walltime": "06:00:00", "exclude": "gpu-i-1", "requeue": False},
        "execution": {"mode": "direct", "max_opt_iters": 20, "max_opt_inits": 2,
                      "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT": 14400000, "mcp_timeout_ms": 14400000,
                      "MAX_MCP_OUTPUT_TOKENS": 100000, "max_mcp_output_tokens": 100000,
                      "mcp_max_result_size_chars": 200000},
        "cli_executable": {"path": str(cli), "sha256": prepare_repeats.sha256_file(cli),
                           "size_bytes": cli.stat().st_size, "version": "test-cli 1.0"},
    }
    write_json(study_root / "study.json", study)
    approval = {
        "scope": {"tasks": ["P1", "L3", "Z3"], "arms": ["on", "off"], "replicates": [0],
                  "attempt": 1, "jobs": 6, "max_budget_usd_per_run": 35,
                  "external_service": "Anthropic Claude API", "model": "claude-opus-4-8"},
        "not_authorized": "Replicates1-4; automatic retries; protocol changes",
        "frozen_manifest_sha256": study["snapshot_manifest_sha256"],
    }
    approval_path = tmp_path / "reviews" / "six_job_user_approval.json"
    write_json(approval_path, approval)
    review_root = tmp_path / "reviews" / "implementation_followup_review"
    deferred = approval_path.parent / "deferred_analysis"
    for task in ("P1", "L3", "Z3"):
        for arm in ("on", "off"):
            cell = study_root / task / arm / "rep0" / "attempt0001"
            cell.mkdir(parents=True)
            (cell / "task_prompt.txt").write_text(f"prompt {task}\n")
            (cell / "common_contract.txt").write_text("same contract\n")
            (cell / "prompt.txt").write_text(f"full prompt {task} {arm}\n")
            write_json(cell / "run_meta.json", {
                "status": "completed", "task_id": task, "arm": arm, "rep": 0, "attempt": 1,
                "model": study["model"], "effort": study["effort"], "max_turns": 60,
                "max_budget_usd": 35, "timeout_seconds": 21000,
                "task_prompt_sha256": prepare_repeats.sha256_file(cell / "task_prompt.txt"),
                "common_contract_sha256": prepare_repeats.sha256_file(cell / "common_contract.txt"),
                "prompt_sha256": prepare_repeats.sha256_file(cell / "prompt.txt"),
                "optimizer_limits": {"AGENTICCRE_MAX_OPT_ITERS": "20", "AGENTICCRE_MAX_OPT_INITS": "2"},
                "execution_profile": "tool-only", "selected_environment": {
                    "AGENTICCRE_EXECUTION_MODE": "direct",
                    "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT": "14400000", "MCP_TOOL_TIMEOUT": "14400000",
                    "MAX_MCP_OUTPUT_TOKENS": "100000", "AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS": "200000",
                },
            })
            write_json(cell / "effective_options.json", {
                "model": study["model"], "effort": study["effort"], "max_turns": 60, "max_budget_usd": 35,
                "allowed_tools": ["mcp__prediction__*", "Task"] if arm == "on" else ["mcp__prediction__*"],
                "roles": {"biologist": {"prompt": "frozen role"}} if arm == "on" else {},
                "permission_mode": "dontAsk", "setting_sources": [], "plugins": [], "add_dirs": [],
                "selected_environment": {
                    "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT": "14400000", "MCP_TOOL_TIMEOUT": "14400000",
                    "MAX_MCP_OUTPUT_TOKENS": "100000", "AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS": "200000",
                },
                "declared_mcp_tool_metadata": {"anthropic/maxResultSizeChars": 200000},
                "cli_executable": study["cli_executable"], "cli_version": "test-cli 1.0",
            })
            write_json(cell / "provenance.json", {"source_sha256": "source-fingerprint", "tasks_sha256": "tasks-fingerprint"})
            write_json(deferred / "assessments" / f"{task}_{arm}_rep0.json", {"task_id": task, "arm": arm})
            write_json(deferred / "assessed_evaluations" / f"{task}_{arm}_rep0.json", {"task_outcome": {"status": "pending_review"}})
    prepare_repeats.EXPECTED_MANIFEST_SHA256 = study["snapshot_manifest_sha256"]
    return study_root, approval_path, review_root


def test_stage_manifest_has_exact_balanced_scope_and_aggregates_rep0_to_rep2(tmp_path):
    study_root, approval_path, review_root = frozen_fixture(tmp_path)
    manifest = prepare_repeats.build_manifests(study_root, approval_path, review_root)

    cells = manifest["cells"]
    assert len(cells) == 12
    assert {(row["task_id"], row["arm"], row["rep"], row["attempt"]) for row in cells} == {
        (task, arm, rep, 1) for task in ("P1", "L3", "Z3") for arm in ("on", "off") for rep in (1, 2)
    }
    assert all(row["scheduler_command"].startswith("sbatch --parsable") for row in cells)
    assert manifest["launch_authorized"] is False
    assert manifest["budget"]["configured_api_ceiling_usd_total"] == 420
    assert manifest["balanced_scheduler_order"]["matched_pairs_starting_with_each_arm"] == {"on": 3, "off": 3}
    assert len({row["baseline_fingerprint_sha256"] for row in cells if row["task_id"] == "P1" and row["arm"] == "off"}) == 1

    aggregate = manifest["aggregation_manifest"]
    assert aggregate["expected"]["replicates"] == [0, 1, 2]
    assert len(aggregate["plannedcells"]) == 18
    for row in aggregate["plannedcells"]:
        if row["rep"] == 0:
            assert "deferred_analysis/assessments/" in row["assessment_path"]
            assert "deferred_analysis/assessed_evaluations/" in row["evaluation_path"]
            assert row["assessment_state"] == "completed_review_artifact"
        else:
            assert "implementation_followup_review/assessments/" in row["assessment_path"]
            assert row["assessment_state"] == "not_yet_graded"
            assert row["evaluation_state"] == "not_yet_graded"

    summarizer_path = REPO / "scripts/harness-comparison/summarize_repeats.py"
    summarize_spec = importlib.util.spec_from_file_location("summarize_repeats_under_test", summarizer_path)
    summarizer = importlib.util.module_from_spec(summarize_spec)
    assert summarize_spec.loader is not None
    sys.modules[summarize_spec.name] = summarizer
    summarize_spec.loader.exec_module(summarizer)
    result = summarizer.summarize(aggregate, Path("/"))
    assert sum(group["cell_count"] for group in result["groups"].values()) == 18
    assert sum(group["cell_states"].get("not_started", 0) for group in result["groups"].values()) == 12


def test_original_six_job_receipt_cannot_expand_to_repeat_scope(tmp_path):
    study_root, approval_path, review_root = frozen_fixture(tmp_path)
    approval = json.loads(approval_path.read_text())
    approval["scope"]["replicates"] = [0, 1, 2]
    write_json(approval_path, approval)
    with pytest.raises(ValueError, match="Original approval receipt does not match"):
        prepare_repeats.build_manifests(study_root, approval_path, review_root)


def test_existing_repeat_attempt_is_rejected_before_manifest_creation(tmp_path):
    study_root, approval_path, review_root = frozen_fixture(tmp_path)
    duplicate = study_root / "Z3" / "on" / "rep2" / "attempt0001"
    duplicate.mkdir(parents=True)
    with pytest.raises(ValueError, match="already exists"):
        prepare_repeats.build_manifests(study_root, approval_path, review_root)


def test_changed_frozen_input_fails_snapshot_validation(tmp_path):
    study_root, approval_path, review_root = frozen_fixture(tmp_path)
    marker = study_root / "snapshot/runtime.txt"
    marker.write_text("changed input\n")
    with pytest.raises(ValueError, match="Frozen snapshot file changed"):
        prepare_repeats.build_manifests(study_root, approval_path, review_root)


def test_baseline_fingerprint_ignores_attempt_path_and_cli_mtime_but_detects_prompt_change(tmp_path):
    study_root, _, _ = frozen_fixture(tmp_path)
    cell = study_root / "P1" / "on" / "rep0" / "attempt0001"
    options_path = cell / "effective_options.json"
    options = json.loads(options_path.read_text())
    options["roles"]["biologist"] = {
        "prompt": f"Save the report to {cell}/session_alpha/biologist_report.json\nBiological guidance stays fixed."
    }
    options["roles"]["biologist"]["prompt_sha256"] = hashlib.sha256(
        options["roles"]["biologist"]["prompt"].encode()).hexdigest()
    initial_raw_prompt_hash = options["roles"]["biologist"]["prompt_sha256"]
    options["cli_executable"]["mtime_ns"] = 100
    write_json(options_path, options)
    study = json.loads((study_root / "study.json").read_text())
    first = prepare_repeats.baseline_fingerprint(study_root, study, "P1", "on")["baseline_fingerprint_sha256"]

    options["roles"]["biologist"]["prompt"] = (
        f"Save the report to {cell}/session_beta/biologist_report.json\nBiological guidance stays fixed."
    )
    options["roles"]["biologist"]["prompt_sha256"] = hashlib.sha256(
        options["roles"]["biologist"]["prompt"].encode()).hexdigest()
    assert options["roles"]["biologist"]["prompt_sha256"] != initial_raw_prompt_hash
    options["cli_executable"]["mtime_ns"] = 200
    write_json(options_path, options)
    second = prepare_repeats.baseline_fingerprint(study_root, study, "P1", "on")["baseline_fingerprint_sha256"]
    assert first == second

    options["roles"]["biologist"]["prompt"] += " Prioritize muscle activity."
    options["roles"]["biologist"]["prompt_sha256"] = hashlib.sha256(
        options["roles"]["biologist"]["prompt"].encode()).hexdigest()
    write_json(options_path, options)
    changed_guidance = prepare_repeats.baseline_fingerprint(study_root, study, "P1", "on")["baseline_fingerprint_sha256"]
    assert changed_guidance != first


def test_external_dependency_stat_drift_is_reported_without_content_hashing(tmp_path):
    external = tmp_path / "shared-data.bin"
    external.write_bytes(b"shared external dependency")
    stat = external.stat()
    study = {"external_paths_metadata": {"reference": {
        "path": str(external), "exists": True, "kind": "file",
        "size_bytes": stat.st_size, "mtime_ns": stat.st_mtime_ns,
    }}}
    unchanged = prepare_repeats.compare_external_stat_metadata(study)
    assert unchanged["drift"] == []
    assert unchanged["content_verified"] is False

    study["external_paths_metadata"]["reference"]["size_bytes"] += 1
    drifted = prepare_repeats.compare_external_stat_metadata(study)
    assert any(item["field"] == "size_bytes" for item in drifted["drift"])


def test_changed_protocol_budget_is_rejected(tmp_path):
    study_root, approval_path, review_root = frozen_fixture(tmp_path)
    study_path = study_root / "study.json"
    study = json.loads(study_path.read_text())
    study["max_budget_usd"] = 40
    write_json(study_path, study)
    with pytest.raises(ValueError, match="per-run API budget changed"):
        prepare_repeats.build_manifests(study_root, approval_path, review_root)


def test_prompt_hash_without_sibling_text_is_preserved(tmp_path):
    source = {"prompt_sha256": "opaque-source-identity"}
    assert prepare_repeats.normalize_attempt_local(source, tmp_path) == source
