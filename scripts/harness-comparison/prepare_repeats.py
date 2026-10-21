#!/usr/bin/env python3
"""Stage a bounded, review-only manifest for the first two pilot repeats.

This script verifies a frozen six-cell rep0 study and its original approval as
provenance, checks that the requested repeat cells have never been attempted,
and prints a JSON manifest. It never submits jobs or calls a model/API.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any

TASKS = ("P1", "L3", "Z3")
ARMS = ("on", "off")
REPLICATES = (1, 2)
ALL_REPLICATES = (0, 1, 2)
ATTEMPT = 1
MAX_BUDGET_USD_PER_RUN = 35
EXPECTED_MANIFEST_SHA256 = "e41df489c8cd386b4c7d242b4278cd681bfc757e43feb8cf3782af0d93df56e8"
DEFAULT_STUDY_ROOT = Path(
    "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-harness-comparison/"
    "20261008T210217Z-output-fixed-staged"
)
DEFAULT_SOURCE_APPROVAL = Path(
    "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-harness-comparison/reviews/"
    "20261008T210217Z-output-fixed-staged/six_job_user_approval.json"
)
DEFAULT_REVIEW_ROOT = Path(
    "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE-harness-comparison/reviews/"
    "20261008T210217Z-output-fixed-staged/implementation_followup_review"
)
REVIEW_BASE = DEFAULT_REVIEW_ROOT.parent / "deferred_analysis"
CLI_VERSION_TIMEOUT_SECONDS = 15


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_sha256(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(encoded).hexdigest()


def read_json(path: Path, label: str) -> dict:
    try:
        value = json.loads(path.read_text())
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read {label}: {path}") from error
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object for {label}: {path}")
    return value


def verify_frozen_snapshot(study_root: Path, study: dict) -> dict:
    """Recheck the source snapshot using the frozen prepare_study verifier."""
    snapshot = Path(study.get("snapshot_root", ""))
    if snapshot.resolve() != study_root.resolve() / "snapshot":
        raise ValueError("Frozen snapshot root does not point inside the approved study")
    manifest_path = study_root / "snapshot_manifest.json"
    if (not manifest_path.is_file()
            or sha256_file(manifest_path) != study.get("snapshot_manifest_sha256")
            or study.get("snapshot_manifest_sha256") != EXPECTED_MANIFEST_SHA256):
        raise ValueError("Frozen snapshot manifest is missing, changed, or outside the accepted pilot identity")
    manifest = read_json(manifest_path, "snapshot manifest")
    expected = set(manifest.get("files", {}))
    actual = {str(path.relative_to(snapshot)) for path in snapshot.rglob("*") if path.is_file()}
    if actual != expected:
        raise ValueError(
            f"Frozen snapshot inventory changed: added={sorted(actual - expected)}, "
            f"missing={sorted(expected - actual)}"
        )
    for relative, record in manifest["files"].items():
        path = snapshot / relative
        if path.is_symlink() or sha256_file(path) != record.get("sha256"):
            raise ValueError(f"Frozen snapshot file changed: {relative}")
    for relative, record in study.get("runtime_asset_sources", {}).items():
        source = Path(record["source_path"])
        if not source.is_file() or sha256_file(source) != record.get("sha256"):
            raise ValueError(f"Shared runtime asset changed or disappeared: {relative}")
    patch = study_root / "source_revision.patch"
    if not patch.is_file() or sha256_file(patch) != study.get("source_patch_sha256"):
        raise ValueError("Frozen source revision patch is missing or changed")
    cli = study.get("cli_executable", {})
    cli_path = Path(cli.get("path", ""))
    if (not cli_path.is_file() or cli_path.is_symlink()
            or sha256_file(cli_path) != cli.get("sha256")
            or cli_path.stat().st_size != cli.get("size_bytes")):
        raise ValueError("Pinned Claude CLI is missing or changed")
    try:
        version = subprocess.check_output(
            [str(cli_path), "--version"], text=True, timeout=CLI_VERSION_TIMEOUT_SECONDS
        ).strip()
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("Could not verify pinned Claude CLI version") from error
    if version != cli.get("version"):
        raise ValueError("Pinned Claude CLI version changed")
    return manifest


def validate_source_approval(approval_path: Path, study: dict) -> dict:
    approval = read_json(approval_path, "original rep0 approval")
    scope = approval.get("scope") or {}
    if (scope.get("tasks") != list(TASKS)
            or scope.get("arms") != list(ARMS)
            or scope.get("replicates") != [0]
            or scope.get("attempt") != ATTEMPT
            or scope.get("jobs") != 6
            or scope.get("max_budget_usd_per_run") != MAX_BUDGET_USD_PER_RUN
            or scope.get("external_service") != "Anthropic Claude API"
            or scope.get("model") != study.get("model")):
        raise ValueError("Original approval receipt does not match the six-cell rep0 study")
    if approval.get("frozen_manifest_sha256") != study.get("snapshot_manifest_sha256"):
        raise ValueError("Original rep0 approval is bound to a different frozen snapshot")
    not_authorized = str(approval.get("not_authorized", "")).lower()
    if "replicates1-4" not in not_authorized or "automatic retries" not in not_authorized:
        raise ValueError("Original approval receipt does not explicitly exclude repeat runs and retries")
    return approval


def validate_study_contract(study: dict) -> None:
    if study.get("tasks") != list(TASKS) or study.get("arms") != list(ARMS):
        raise ValueError("Frozen study task/arm scope changed")
    if study.get("replicates") != [0, 1, 2, 3, 4]:
        raise ValueError("Frozen study replicate configuration changed")
    if study.get("attempt") != ATTEMPT or study.get("automatic_retries") is not False:
        raise ValueError("Frozen study attempt or retry policy changed")
    if study.get("model") != "claude-opus-4-8" or study.get("effort") != "xhigh":
        raise ValueError("Frozen model or effort changed")
    if study.get("max_turns") != 60 or study.get("timeout_seconds") != 21000:
        raise ValueError("Frozen turn or timeout limit changed")
    if study.get("max_budget_usd") != MAX_BUDGET_USD_PER_RUN:
        raise ValueError("Frozen per-run API budget changed")
    expected_resources = {
        "partition": "gpu", "gres": "gpu:a100:1", "cpus": 8,
        "memory": "96G", "walltime": "06:00:00", "exclude": "gpu-i-1",
        "requeue": False,
    }
    if study.get("resources") != expected_resources:
        raise ValueError("Frozen scheduler resource controls changed")
    execution = study.get("execution") or {}
    expected_execution = {
        "mode": "direct", "max_opt_iters": 20, "max_opt_inits": 2,
        "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT": 14400000,
        "mcp_timeout_ms": 14400000, "MAX_MCP_OUTPUT_TOKENS": 100000,
        "max_mcp_output_tokens": 100000, "mcp_max_result_size_chars": 200000,
    }
    for key, expected in expected_execution.items():
        if execution.get(key) != expected:
            raise ValueError(f"Frozen execution setting changed: {key}")


def reject_existing_attempts_or_submissions(study_root: Path) -> None:
    expected_targets = {(task, arm, rep) for task in TASKS for arm in ARMS for rep in REPLICATES}
    for task, arm, rep in sorted(expected_targets):
        cell = study_root / task / arm / f"rep{rep}"
        if cell.exists():
            raise ValueError(f"Repeat cell already exists; refusing duplicate staging: {cell}")
    for lifecycle in sorted((study_root / "slurm").glob("*.lifecycle.json")):
        try:
            record = read_json(lifecycle, "scheduler lifecycle")
        except ValueError:
            raise
        key = (record.get("task_id"), record.get("arm"), record.get("rep"))
        if key in expected_targets:
            raise ValueError(f"Repeat cell already has a scheduler lifecycle record: {lifecycle}")
    for receipt_name in ("pilot_submission_receipts.json", "submission_receipts.json", "repeat_submission_receipts.json"):
        receipt_path = study_root / receipt_name
        if not receipt_path.exists():
            continue
        receipt = read_json(receipt_path, "submission receipt")
        records = receipt.get("receipts", [])
        if not isinstance(records, list):
            raise ValueError(f"Malformed submission receipt: {receipt_path}")
        for record in records:
            if isinstance(record, dict) and (record.get("task_id"), record.get("arm"), record.get("rep")) in expected_targets:
                raise ValueError(f"Repeat cell already has a submission receipt: {receipt_path}")


def normalize_attempt_local(value: Any, attempt_root: Path) -> Any:
    """Remove only known attempt-path labels and executable stat timestamps."""
    if isinstance(value, str):
        normalized = value.replace(str(attempt_root.resolve()), "<BASELINE_ATTEMPT_ROOT>")
        return re.sub(r"<BASELINE_ATTEMPT_ROOT>/session_[^/\s]+", "<BASELINE_ATTEMPT_ROOT>/<SESSION>", normalized)
    if isinstance(value, list):
        return [normalize_attempt_local(item, attempt_root) for item in value]
    if isinstance(value, dict):
        normalized = {key: normalize_attempt_local(item, attempt_root)
                      for key, item in value.items()
                      if key.lower() not in {"mtime", "mtime_ns"}}
        # SDK role records carry a hash of the raw, session-specific prompt.
        # Recompute that derived value after normalizing its sibling text;
        # hashes without available prompt text retain their original meaning.
        if "prompt_sha256" in normalized and isinstance(normalized.get("prompt"), str):
            normalized["prompt_sha256"] = hashlib.sha256(normalized["prompt"].encode()).hexdigest()
        return normalized
    return value


def baseline_fingerprint(study_root: Path, study: dict, task: str, arm: str) -> dict:
    run_dir = study_root / task / arm / "rep0" / f"attempt{ATTEMPT:04d}"
    required = ("run_meta.json", "effective_options.json", "provenance.json", "task_prompt.txt", "common_contract.txt", "prompt.txt")
    missing = [name for name in required if not (run_dir / name).is_file()]
    if missing:
        raise ValueError(f"Completed rep0 baseline missing for {task}/{arm}: {', '.join(missing)}")
    meta = read_json(run_dir / "run_meta.json", "rep0 run metadata")
    options = read_json(run_dir / "effective_options.json", "rep0 effective options")
    provenance = read_json(run_dir / "provenance.json", "rep0 provenance")
    if (meta.get("status") != "completed"
            or (meta.get("task_id"), meta.get("arm"), meta.get("rep"), meta.get("attempt")) != (task, arm, 0, ATTEMPT)):
        raise ValueError(f"Rep0 baseline is not a completed matching cell: {task}/{arm}")
    expected_env = {
        "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT": str(study["execution"]["CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"]),
        "MCP_TOOL_TIMEOUT": str(study["execution"]["mcp_timeout_ms"]),
        "MAX_MCP_OUTPUT_TOKENS": str(study["execution"]["MAX_MCP_OUTPUT_TOKENS"]),
        "AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS": str(study["execution"]["mcp_max_result_size_chars"]),
    }
    optimizer_limits = {
        "AGENTICCRE_MAX_OPT_ITERS": str(study["execution"]["max_opt_iters"]),
        "AGENTICCRE_MAX_OPT_INITS": str(study["execution"]["max_opt_inits"]),
    }
    if (meta.get("model") != study.get("model") or meta.get("effort") != study.get("effort")
            or meta.get("max_turns") != study.get("max_turns")
            or meta.get("max_budget_usd") != study.get("max_budget_usd")
            or meta.get("timeout_seconds") != study.get("timeout_seconds")
            or meta.get("optimizer_limits") != optimizer_limits
            or meta.get("execution_profile") != "tool-only"):
        raise ValueError(f"Rep0 process controls differ from frozen study: {task}/{arm}")
    process_env = meta.get("selected_environment") or {}
    sdk_env = options.get("selected_environment") or {}
    for key, expected in expected_env.items():
        if str(process_env.get(key)) != expected or str(sdk_env.get(key)) != expected:
            raise ValueError(f"Rep0 process/SDK environment differs from frozen setting {key}: {task}/{arm}")
    if process_env.get("AGENTICCRE_EXECUTION_MODE") != study["execution"].get("mode"):
        raise ValueError(f"Rep0 execution mode differs from frozen study: {task}/{arm}")
    for key, filename in (("task_prompt_sha256", "task_prompt.txt"),
                          ("common_contract_sha256", "common_contract.txt"),
                          ("prompt_sha256", "prompt.txt")):
        if meta.get(key) != sha256_file(run_dir / filename):
            raise ValueError(f"Rep0 recorded prompt hash differs from its artifact: {task}/{arm}/{filename}")
    if (options.get("model") != study.get("model") or options.get("effort") != study.get("effort")
            or options.get("max_turns") != study.get("max_turns")
            or options.get("max_budget_usd") != float(study.get("max_budget_usd"))):
        raise ValueError(f"Rep0 effective model or resource controls differ from frozen study: {task}/{arm}")
    raw_hashes = {
        name: sha256_file(run_dir / name)
        for name in ("task_prompt.txt", "common_contract.txt", "prompt.txt", "effective_options.json")
    }
    semantic_text_hashes = {}
    for name in ("task_prompt.txt", "common_contract.txt", "prompt.txt"):
        normalized = normalize_attempt_local((run_dir / name).read_text(), run_dir)
        semantic_text_hashes[name] = canonical_sha256(normalized)
    effective_controls = {
        key: options.get(key) for key in (
            "model", "effort", "max_turns", "max_budget_usd", "allowed_tools", "roles",
            "permission_mode", "setting_sources", "plugins", "add_dirs",
            "selected_environment", "declared_mcp_tool_metadata", "cli_executable", "cli_version",
        )
    }
    normalized_effective_controls = normalize_attempt_local(effective_controls, run_dir)
    content = {
        "task_prompt_sha256": semantic_text_hashes["task_prompt.txt"],
        "common_contract_sha256": semantic_text_hashes["common_contract.txt"],
        "prompt_sha256": semantic_text_hashes["prompt.txt"],
        "source_sha256": provenance.get("source_sha256"),
        "tasks_sha256": provenance.get("tasks_sha256"),
        "model": meta.get("model"), "effort": meta.get("effort"),
        "max_turns": meta.get("max_turns"), "max_budget_usd": meta.get("max_budget_usd"),
        "timeout_seconds": meta.get("timeout_seconds"),
        "optimizer_limits": meta.get("optimizer_limits"),
        "execution_profile": meta.get("execution_profile"),
        "selected_environment": {key: process_env.get(key) for key in expected_env},
        "cli_sha256": (options.get("cli_executable") or {}).get("sha256"),
        "effective_options_sha256": canonical_sha256(normalized_effective_controls),
        "snapshot_manifest_sha256": study.get("snapshot_manifest_sha256"),
    }
    if any(value is None for value in (content["task_prompt_sha256"], content["common_contract_sha256"],
                                       content["prompt_sha256"], content["source_sha256"], content["tasks_sha256"],
                                       content["cli_sha256"])):
        raise ValueError(f"Rep0 baseline has incomplete source or control metadata: {task}/{arm}")
    return {
        "task_id": task,
        "arm": arm,
        "replicate": 0,
        "baseline_fingerprint_sha256": canonical_sha256(content),
        "baseline_controls": content,
        "fingerprint_semantics": "normalized semantic protocol fingerprint; attempt-local paths and file mtimes are excluded",
        "excluded_from_fingerprint": ["replicate index", "attempt/session path prefixes", "scheduler job id", "mtime", "mtime_ns"],
        "raw_artifact_sha256": raw_hashes,
    }


def compare_external_stat_metadata(study: dict) -> dict:
    """Compare lightweight external dependency stats; never hashes their contents."""
    records = study.get("external_paths_metadata") or {}
    current_records = {}
    drift = []
    for key, expected in records.items():
        path = Path(expected.get("path", "")).expanduser()
        current = {"path": str(path), "exists": path.exists()}
        if path.exists():
            try:
                stat = path.stat()
            except OSError as error:
                current["stat_error"] = type(error).__name__
            else:
                current.update({
                    "kind": "directory" if path.is_dir() else "file",
                    "size_bytes": stat.st_size, "mtime_ns": stat.st_mtime_ns,
                })
                if key == "decima_checkpoint" and path.is_dir():
                    checkpoints = []
                    for pattern in ("*.ckpt", "checkpoints/*.ckpt"):
                        for checkpoint in sorted(path.glob(pattern)):
                            item = checkpoint.stat()
                            checkpoints.append({"path": str(checkpoint), "size_bytes": item.st_size, "mtime_ns": item.st_mtime_ns})
                    current["checkpoint_files"] = checkpoints
        if "checkpoint_files" in expected and path.is_dir():
            expected_checkpoints = expected.get("checkpoint_files", [])
            current_checkpoints = current.get("checkpoint_files", [])
            if expected_checkpoints != current_checkpoints:
                drift.append({"key": key, "field": "checkpoint_files", "expected": expected_checkpoints, "observed": current_checkpoints})
        comparable = ("exists", "kind", "size_bytes", "mtime_ns")
        for field in comparable:
            expected_value = expected.get(field)
            current_value = current.get(field)
            if expected_value != current_value:
                drift.append({"key": key, "field": field, "expected": expected_value, "observed": current_value})
        current_records[key] = current
    return {
        "comparison": "saved path existence, kind, size, and mtime metadata only",
        "current_metadata": current_records,
        "drift": drift,
        "content_verified": False,
        "limitations": [
            "Large model weights, datasets, and the conda environment are shared dependencies and were not content-hashed.",
            "Stat metadata can miss same-size content changes and does not establish scientific-data validity.",
            "Recheck mutable shared dependencies immediately before any separately authorized launch.",
        ],
    }


def _ordered_cells(study_root: Path) -> list[dict]:
    cells = []
    for task_index, task in enumerate(TASKS):
        for rep_index, rep in enumerate(REPLICATES):
            first_arm = "on" if (task_index + rep_index) % 2 == 0 else "off"
            arms = (first_arm, "off" if first_arm == "on" else "on")
            for arm in arms:
                output_order = len(cells) + 1
                command = [
                    "sbatch", "--parsable", f"--chdir={study_root}",
                    f"--export=ALL,STUDY_ROOT={study_root},TASK_ID={task},ARM={arm},REP={rep},ATTEMPT={ATTEMPT}",
                    f"--output={study_root}/slurm/{task}_{arm}_%j.out",
                    f"--error={study_root}/slurm/{task}_{arm}_%j.err",
                    f"{study_root}/snapshot/scripts/harness-comparison/submit_task.slurm",
                ]
                cells.append({
                    "task_id": task, "arm": arm, "rep": rep, "attempt": ATTEMPT,
                    "run_dir": str(study_root / task / arm / f"rep{rep}" / f"attempt{ATTEMPT:04d}"),
                    "eligible": True, "exclusion_reason": None,
                    "staging_state": "planned_not_started",
                    "evaluation_state": "pending_not_yet_graded",
                    "assessment_path": str(DEFAULT_REVIEW_ROOT / "assessments" / f"{task}_{arm}_rep{rep}.json"),
                    "evaluation_path": str(DEFAULT_REVIEW_ROOT / "evaluations" / f"{task}_{arm}_rep{rep}.json"),
                    "baseline_fingerprint_sha256": None,
                    "scheduler_command": shlex.join(command),
                    "scheduler_order": output_order,
                })
    return cells


def build_manifests(study_root: Path, approval_path: Path, review_root: Path = DEFAULT_REVIEW_ROOT) -> dict:
    study_root = study_root.resolve()
    approval_path = approval_path.resolve()
    review_root = review_root.resolve()
    if review_root.is_relative_to(study_root):
        raise ValueError("Repeat review artifacts must be outside the frozen study")
    study_path = study_root / "study.json"
    study = read_json(study_path, "frozen study")
    validate_study_contract(study)
    snapshot_manifest = verify_frozen_snapshot(study_root, study)
    approval = validate_source_approval(approval_path, study)
    reject_existing_attempts_or_submissions(study_root)

    review_deferred = approval_path.parent / "deferred_analysis"
    cells = _ordered_cells(study_root)
    fingerprints = {}
    for task in TASKS:
        for arm in ARMS:
            ref = baseline_fingerprint(study_root, study, task, arm)
            fingerprints[f"{task}/{arm}"] = ref
    source_hashes = {ref["baseline_controls"]["source_sha256"] for ref in fingerprints.values()}
    tasks_hashes = {ref["baseline_controls"]["tasks_sha256"] for ref in fingerprints.values()}
    contracts = {ref["baseline_controls"]["common_contract_sha256"] for ref in fingerprints.values()}
    if len(source_hashes) != 1 or len(tasks_hashes) != 1 or len(contracts) != 1:
        raise ValueError("Completed rep0 cells do not share the same frozen source, tasks, and contract")
    for cell in cells:
        cell["baseline_fingerprint_sha256"] = fingerprints[f"{cell['task_id']}/{cell['arm']}"]["baseline_fingerprint_sha256"]
        cell["assessment_path"] = str(review_root / "assessments" / f"{cell['task_id']}_{cell['arm']}_rep{cell['rep']}.json")
        cell["evaluation_path"] = str(review_root / "evaluations" / f"{cell['task_id']}_{cell['arm']}_rep{cell['rep']}.json")

    aggregation_cells = []
    for task in TASKS:
        for arm in ARMS:
            for rep in ALL_REPLICATES:
                run_dir = study_root / task / arm / f"rep{rep}" / f"attempt{ATTEMPT:04d}"
                if rep == 0:
                    assessment_path = review_deferred / "assessments" / f"{task}_{arm}_rep0.json"
                    evaluation_path = review_deferred / "assessed_evaluations" / f"{task}_{arm}_rep0.json"
                    if not assessment_path.is_file() or not evaluation_path.is_file():
                        raise ValueError(f"Completed rep0 review artifacts are missing for {task}/{arm}")
                    assessment_status = evaluation_status = "completed_review_artifact"
                else:
                    assessment_path = review_root / "assessments" / f"{task}_{arm}_rep{rep}.json"
                    evaluation_path = review_root / "evaluations" / f"{task}_{arm}_rep{rep}.json"
                    assessment_status = evaluation_status = "not_yet_graded"
                aggregation_cells.append({
                    "task_id": task, "arm": arm, "rep": rep, "attempt": ATTEMPT,
                    "run_dir": str(run_dir), "assessment_path": str(assessment_path),
                    "evaluation_path": str(evaluation_path), "eligible": True,
                    "exclusion_reason": None,
                    "assessment_state": assessment_status,
                    "evaluation_state": evaluation_status,
                })

    scheduler_commands = [cell["scheduler_command"] for cell in cells]
    command_positions = {"on": [], "off": []}
    for cell in cells:
        command_positions[cell["arm"]].append(cell["scheduler_order"])
    first_arm_counts = {"on": 0, "off": 0}
    for pair_start in range(0, len(cells), 2):
        first_arm_counts[cells[pair_start]["arm"]] += 1
    if first_arm_counts != {"on": len(cells) // 4, "off": len(cells) // 4}:
        raise AssertionError("The matched-cell launch order must counterbalance which arm starts")
    per_run_cost = study["max_budget_usd"]
    external_dependency_check = compare_external_stat_metadata(study)
    has_external_drift = bool(external_dependency_check["drift"])
    return {
        "schema_version": "harness-repeat-stage-v1",
        "stage_only": True,
        "launch_authorized": False,
        "generated_for": "exactly 12 additional rep1/rep2 cells",
        "study_root": str(study_root),
        "study_sha256": sha256_file(study_path),
        "snapshot_manifest_sha256": sha256_file(study_root / "snapshot_manifest.json"),
        "snapshot_file_count": len(snapshot_manifest.get("files", {})),
        "source_approval": {
            "path": str(approval_path), "sha256": sha256_file(approval_path),
            "original_scope": approval["scope"],
            "use": "provenance_only; the original receipt authorizes rep0 only and does not authorize repeats",
        },
        "target_scope": {"tasks": list(TASKS), "arms": list(ARMS), "replicates": list(REPLICATES), "attempt": ATTEMPT},
        "preserved_controls": {
            "model": study["model"], "effort": study["effort"],
            "max_turns": study["max_turns"], "max_budget_usd_per_run": per_run_cost,
            "timeout_seconds": study["timeout_seconds"], "resources": study["resources"],
            "execution": study["execution"], "automatic_retries": False,
            "baseline_fingerprints_exclude": ["replicate index", "attempt path", "scheduler job id"],
        },
        "baseline_fingerprints": fingerprints,
        "external_dependencies": external_dependency_check,
        "launch_gate": {
            "launch_ready": False,
            "status": "review_required_external_stat_drift" if has_external_drift else "blocked_pending_dedicated_repeat_approval",
            "external_stat_drift": "review_required" if has_external_drift else "none_observed",
            "dedicated_repeat_approval_received": False,
            "live_scheduler_queue_rechecked": False,
            "required_before_launch": ["review external dependency stat drift", "obtain dedicated approval for exactly these 12 cells", "recheck live scheduler queue"],
        },
        "budget": {
            "additional_runs": len(cells), "configured_api_ceiling_usd_per_run": per_run_cost,
            "configured_api_ceiling_usd_total": len(cells) * per_run_cost,
            "pilot_based_projection_usd": 140,
            "pilot_based_projection_gpu_reservation_hours": 39,
            "projection_is_not_a_guarantee": True,
        },
        "balanced_scheduler_order": {
            "positions_by_arm": command_positions,
            "matched_pairs_starting_with_each_arm": first_arm_counts,
            "commands": scheduler_commands,
        },
        "cells": cells,
        "aggregation_manifest": {
            "expected": {"tasks": list(TASKS), "arms": list(ARMS), "replicates": list(ALL_REPLICATES),
                         "attempt": ATTEMPT, "automatic_retries": False},
            "plannedcells": aggregation_cells,
        },
        "validation": {
            "recorded_repeat_attempts_and_submissions": "checked_absent_from_study_filesystem_and_known_receipts",
            "live_scheduler_queue": "not_checked; recheck required before any launch",
            "snapshot_and_pinned_cli": "verified",
            "approval_scope": "original_rep0_only; repeat launch still requires dedicated approval",
            "jobs_submitted": 0,
            "paid_probes_run": 0,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-root", type=Path, default=DEFAULT_STUDY_ROOT)
    parser.add_argument("--source-approval", type=Path, default=DEFAULT_SOURCE_APPROVAL)
    parser.add_argument("--review-root", type=Path, default=DEFAULT_REVIEW_ROOT)
    parser.add_argument("--out", type=Path, help="Write the stage manifest here; stdout is used by default")
    args = parser.parse_args(argv)
    study_root = args.study_root.resolve()
    review_root = args.review_root.resolve()
    if review_root.is_relative_to(study_root):
        parser.error("--review-root must be outside the frozen study")
    if args.out and args.out.resolve().is_relative_to(study_root):
        parser.error("--out must be outside the frozen study")
    manifest = build_manifests(study_root, args.source_approval, review_root)
    serialized = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    if args.out:
        destination = args.out.resolve()
        if destination.exists():
            parser.error(f"Refusing to overwrite an existing manifest: {destination}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(serialized)
        print(destination)
    else:
        print(serialized, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
