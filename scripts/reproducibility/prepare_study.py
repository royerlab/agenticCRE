#!/usr/bin/env python3
"""Stage and verify offline, fixed-harness frozen-observation studies.

Usage (from the repository root)::

    python scripts/reproducibility/prepare_study.py stage \
        --config scripts/reproducibility/configs/study.example.json \
        --output analysis/reproducibility-study/outputs/draft-study
    python scripts/reproducibility/prepare_study.py verify \
        --snapshot analysis/reproducibility-study/outputs/draft-study \
        --expected-sha256 <digest-returned-by-stage>

Paths in a config are relative to that config's directory. Inputs must be
explicit regular files, including a single fixture package; directories are
not implicitly crawled. Config, this controller's source, harness/grader
sources, schemas, references and imported records are copied byte for byte
into controller-only blobs. Verification checks originals AND copies. Moving
or changing an original therefore requires a new snapshot, never an overwrite.

Null means unresolved, not a guessed default. Non-applicable model settings
can be represented explicitly as {"not_applicable": "reason"}. Readiness
means offline snapshot completeness only. Runtime contracts and attestations
are supplied external evidence, never executed here; neither their presence
nor a matching hash proves scientific validity or runtime isolation. See
RUNTIME_CONTRACT and RUNTIME_CHECKS for the version-1 integration contract.
An attestation binds the exact runtime_binding_sha256 emitted in a draft and
must contain schema_version=1, that digest, checks, and an evidence reference.

For existing results, attempt_records is a list of task_id, replicate,
attempt, terminal_status, origin (synthetic/recorded), and record_path.
Attempts are numbered from one; retries require every preceding attempt.
All attempts survive in imported_attempts, separate from the planned repeat
denominator. Adding outcomes requires a new config and a new snapshot.
Records are preserved and hashed, not scored or validated by sibling code.

The local manifest.sha256 detects accidental edits. Supply an independently
retained --expected-sha256 to detect coordinated replacement of the manifest
and its local seal. No unkeyed local digest authenticates its own author.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys


SCHEMA_VERSION = 1
INPUT_NAMES = (
    "task_bank", "tool_schema", "fixture_package", "reference_schema",
    "reference_answers", "run_record_schema", "task_checks", "runtime_contract",
    "runtime_attestation",
)
SOURCE_GROUPS = ("harness_sources", "grader_sources")
JSON_OBJECT_INPUTS = {
    "reference_schema", "run_record_schema", "task_checks", "runtime_contract",
    "runtime_attestation",
}
TERMINAL_STATUSES = {
    "completed", "error", "timeout", "cache_limited", "cancelled",
    "clarification", "limitation",
}
RUNTIME_CONTRACT = {
    "schema_version": 1,
    "mode": "frozen_observations",
    "scientific_dispatch": "disabled",
    "cache_miss_policy": "return_cache_miss",
    "session_policy": "fresh_per_attempt",
    "hidden_inputs": "controller_only",
    "observation_source": "replay_only",
}
RUNTIME_CHECKS = (
    "all_scientific_backends_replaced", "no_gpu_or_scheduler_dispatch",
    "no_live_scientific_queries", "no_cache_miss_fallback",
    "fresh_session_per_attempt", "same_run_role_reports",
    "hidden_inputs_excluded_from_filesystem_tools_and_context",
)
ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}\Z")


class StudyError(ValueError):
    """An invalid input, changed artifact, or incomplete snapshot."""


def _require(condition, message):
    if not condition:
        raise StudyError(message)


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _json(data, label):
    def reject(value):
        raise StudyError(f"non-finite JSON number in {label}: {value}")

    try:
        result = json.loads(data, object_pairs_hook=_pairs, parse_constant=reject)
        # Also catches overflow such as 1e999, which parse_constant does not.
        _canonical(result)
        return result
    except (ValueError, TypeError, UnicodeError) as exc:
        raise StudyError(f"invalid JSON in {label}: {exc}") from exc


def _file(path):
    _require(path.is_file(), f"required regular file not found: {path}")
    return path.read_bytes()


def _path(value, base):
    _require(isinstance(value, str) and bool(value.strip()), "path must be a nonempty string")
    path = Path(value)
    return (path if path.is_absolute() else base / path).resolve()


def _inside(path, root):
    return path == root or root in path.parents


def _positive_int(value):
    return type(value) is int and value > 0


def _resolved(value):
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip()) and value.lower().strip() not in {
            "pending", "unresolved", "unknown", "todo", "tbd",
        }
    if isinstance(value, dict):
        return all(_resolved(item) for item in value.values())
    if isinstance(value, list):
        return all(_resolved(item) for item in value)
    return True


def _config(config):
    _require(isinstance(config, dict), "config must be an object")
    _require(type(config.get("schema_version")) is int and
             config["schema_version"] == SCHEMA_VERSION, "unsupported config schema_version")
    _require(config.get("mode") == "frozen_observations", "mode must be frozen_observations")
    _require(isinstance(config.get("study_id"), str) and
             ID_PATTERN.fullmatch(config["study_id"]), "invalid study_id")
    tasks = config.get("tasks")
    _require(isinstance(tasks, list) and bool(tasks) and
             all(isinstance(task, str) and ID_PATTERN.fullmatch(task) for task in tasks),
             "tasks must be a nonempty list of task IDs")
    _require(len(tasks) == len(set(tasks)), "duplicate task IDs")
    _require(_positive_int(config.get("n_repeats")), "n_repeats must be a positive integer")
    inputs = config.get("inputs")
    _require(isinstance(inputs, dict), "inputs must be an object")
    _require(not (set(inputs) - set(INPUT_NAMES) - set(SOURCE_GROUPS)), "unknown input role")
    _require(inputs.get("task_bank") is not None, "inputs.task_bank is required")
    for group in SOURCE_GROUPS:
        _require(isinstance(inputs.get(group, []), list), f"inputs.{group} must be a list")
    for section in ("harness", "model", "runtime", "budgets", "interaction_policy", "isolation"):
        _require(config.get(section) is None or isinstance(config[section], dict),
                 f"{section} must be an object or null")
    _require(isinstance(config.get("attempt_records", []), list), "attempt_records must be a list")


def _input_paths(config, config_path):
    result = {"config": config_path.resolve(), "staging_source": Path(__file__).resolve()}
    for name in INPUT_NAMES:
        value = config["inputs"].get(name)
        if value is not None:
            result[name] = _path(value, config_path.parent)
    for group in SOURCE_GROUPS:
        for index, value in enumerate(config["inputs"].get(group, [])):
            result[f"{group}.{index}"] = _path(value, config_path.parent)
    for index, record in enumerate(config.get("attempt_records", [])):
        _require(isinstance(record, dict), "attempt record must be an object")
        result[f"attempt_records.{index}"] = _path(record.get("record_path"), config_path.parent)
    return result


def _isolation(config, base, output, paths):
    isolation = config.get("isolation") or {}
    result = {}
    for key in ("agent_visible_paths", "controller_only_paths"):
        values = isolation.get(key)
        _require(values is None or isinstance(values, list), f"isolation.{key} must be a list or null")
        result[key] = [str(_path(value, base)) for value in values or []]
    workspace = isolation.get("attempt_workspace_root")
    result["attempt_workspace_root"] = str(_path(workspace, base)) if workspace is not None else None
    visible = [Path(path) for path in result["agent_visible_paths"]]
    hidden = [Path(path) for path in result["controller_only_paths"]]
    protected = {"snapshot": output, **{key: path for key, path in paths.items()
                 if key not in {"task_bank", "tool_schema", "staging_source"}
                 and not key.startswith("harness_sources.")}}
    for path in hidden:
        for root in visible:
            _require(not (_inside(path, root) or _inside(root, path)),
                     f"controller-only and agent-visible paths overlap: {path}, {root}")
    for key, path in protected.items():
        _require(not any(_inside(path, root) for root in visible),
                 f"{key} must not be within agent-visible paths: {path}")
        if hidden:
            _require(any(_inside(path, root) for root in hidden),
                     f"{key} must be within declared controller-only paths: {path}")
    if workspace is not None:
        path = Path(result["attempt_workspace_root"])
        _require(any(_inside(path, root) for root in visible),
                 "attempt_workspace_root must be within an agent-visible path")
    return result


def _prompts(data, requested):
    bank = {}
    try:
        lines = data.decode("utf-8").splitlines()
    except UnicodeError as exc:
        raise StudyError(f"task bank is not UTF-8: {exc}") from exc
    for line_number, line in enumerate(lines, 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = _json(line, f"task_bank:{line_number}")
        _require(isinstance(item, dict) and isinstance(item.get("id"), str),
                 f"task_bank:{line_number}: missing task ID")
        _require(item["id"] not in bank, f"duplicate task bank ID: {item['id']}")
        _require(isinstance(item.get("prompt"), str) and bool(item["prompt"]),
                 f"task_bank:{line_number}: missing prompt")
        bank[item["id"]] = item["prompt"]
    _require(all(task in bank for task in requested),
             f"unknown task IDs: {[task for task in requested if task not in bank]}")
    return [{"task_id": task, "prompt": bank[task],
             "prompt_sha256": _digest(bank[task].encode("utf-8"))} for task in requested]


def _identity(config, task, replicate, attempt):
    return f"{config['study_id']}.{task}.r{replicate:03d}.a{attempt:03d}"


def _attempts(config, prompts, isolation, contents):
    planned, imported = [], []
    root = isolation["attempt_workspace_root"]
    for task in prompts:
        for replicate in range(1, config["n_repeats"] + 1):
            identity = _identity(config, task["task_id"], replicate, 1)
            planned.append({
                "attempt_id": identity, "task_id": task["task_id"],
                "replicate": replicate, "attempt": 1, "session_id": identity,
                "workspace": str(Path(root) / identity) if root else None,
                "prompt": task["prompt"], "prompt_sha256": task["prompt_sha256"],
                "status": "not_executed",
            })
    seen = set()
    for index, item in enumerate(config.get("attempt_records", [])):
        task, replicate, attempt = item.get("task_id"), item.get("replicate"), item.get("attempt")
        _require(task in config["tasks"], "imported attempt has unknown task")
        _require(_positive_int(replicate) and replicate <= config["n_repeats"],
                 "imported replicate outside planned denominator")
        _require(_positive_int(attempt), "imported attempt must be a positive integer")
        _require(item.get("terminal_status") in TERMINAL_STATUSES, "invalid terminal_status")
        _require(item.get("origin") in {"synthetic", "recorded"}, "attempt origin must be synthetic or recorded")
        key = (task, replicate, attempt)
        _require(key not in seen, "duplicate imported attempt identity")
        seen.add(key)
        role = f"attempt_records.{index}"
        _require(isinstance(_json(contents[role], role), dict), "attempt record must contain a JSON object")
        identity = _identity(config, task, replicate, attempt)
        imported.append({
            "attempt_id": identity, "task_id": task, "replicate": replicate,
            "attempt": attempt, "terminal_status": item["terminal_status"],
            "origin": item["origin"], "record_artifact": role,
            "retry_of": _identity(config, task, replicate, attempt - 1) if attempt > 1 else None,
            "session_id": identity, "workspace": str(Path(root) / identity) if root else None,
        })
    for task, replicate, attempt in seen:
        _require(attempt == 1 or (task, replicate, attempt - 1) in seen,
                 "retry is missing an earlier attempt; retain failures separately")
    return planned, imported


def _readiness(config, artifacts, contents, isolation):
    blockers = []
    for section, keys in {
        "harness": ("id", "version", "source_revision"),
        "model": ("provider", "id", "version"),
        "runtime": ("id", "version"),
        "interaction_policy": ("clarification", "retry", "stop"),
    }.items():
        values = config.get(section) or {}
        for key in keys:
            value = values.get(key)
            if not isinstance(value, str) or not _resolved(value):
                blockers.append(f"{section}.{key}")
    for section in ("harness", "model", "runtime"):
        values = config.get(section) or {}
        settings = values.get("settings")
        if not isinstance(settings, dict) or not settings or not _resolved(settings) or values.get("settings_complete") is not True:
            blockers.append(f"{section}.settings")
    budgets = config.get("budgets") or {}
    for key in ("max_turns", "max_model_tokens", "max_tool_calls", "timeout_seconds", "max_cost_usd"):
        value = budgets.get(key)
        valid = (type(value) is int or type(value) is float and math.isfinite(value)) and value >= 0
        if key in {"max_turns", "max_model_tokens", "max_tool_calls"}:
            valid = valid and type(value) is int
        if key in {"max_turns", "max_model_tokens", "timeout_seconds"}:
            valid = valid and value > 0
        if not valid:
            blockers.append(f"budgets.{key}")
    for role in INPUT_NAMES:
        if role not in artifacts:
            blockers.append(f"inputs.{role}")
    for group in SOURCE_GROUPS:
        if not config["inputs"].get(group):
            blockers.append(f"inputs.{group}")
    for key, value in isolation.items():
        if not value:
            blockers.append(f"isolation.{key}")
    if config.get("fixture_origin") != "recorded":
        blockers.append("fixture_origin.recorded_required_for_study")
    for name in JSON_OBJECT_INPUTS & contents.keys():
        value = _json(contents[name], name)
        _require(isinstance(value, dict), f"{name} must contain a JSON object")
        if name in {"reference_schema", "run_record_schema"}:
            _require(value.get("type") == "object" and isinstance(value.get("$schema"), str),
                     f"{name} must declare an object JSON Schema and $schema URI")
        if name == "runtime_contract":
            _require(all(type(value.get(key)) is type(expected) and value[key] == expected
                         for key, expected in RUNTIME_CONTRACT.items()),
                     "runtime_contract does not enforce frozen-observation requirements")
    if "tool_schema" in contents:
        _require(isinstance(_json(contents["tool_schema"], "tool_schema"), (dict, list)),
                 "tool_schema must contain a JSON object or array")
    # Bind evidence to all scientific/configuration inputs, excluding reports,
    # config-file formatting/location, controller implementation and outcomes.
    binding = _digest(_canonical({
        "configuration": {key: config.get(key) for key in (
            "study_id", "mode", "tasks", "n_repeats", "harness", "model", "runtime",
            "budgets", "interaction_policy", "fixture_origin")},
        "isolation": isolation,
        "inputs": {key: value["sha256"] for key, value in artifacts.items()
                   if key not in {"config", "staging_source", "runtime_attestation"}
                   and not key.startswith("attempt_records.")},
    }))
    if "runtime_attestation" in contents:
        evidence = _json(contents["runtime_attestation"], "runtime_attestation")
        _require(type(evidence.get("schema_version")) is int and evidence["schema_version"] == 1,
                 "unsupported runtime_attestation schema_version")
        _require(evidence.get("runtime_binding_sha256") == binding,
                 "runtime_attestation binding does not match the frozen configuration")
        checks = evidence.get("checks")
        _require(isinstance(checks, dict), "runtime_attestation.checks must be an object")
        for name in RUNTIME_CHECKS:
            if checks.get(name) is not True:
                blockers.append(f"runtime_attestation.checks.{name}")
        if not isinstance(evidence.get("evidence_reference"), str) or not _resolved(evidence["evidence_reference"]):
            blockers.append("runtime_attestation.evidence_reference")
    return {
        "ready": not blockers, "blockers": blockers,
        "scope": "offline_snapshot_completeness_only", "launch_ready": False,
        "runtime_isolation_certified_by_this_utility": False,
        "scientific_validity": "not_assessed",
    }, binding


def _build(config_path, output, contents):
    config = _json(contents["config"], "config")
    _config(config)
    paths = _input_paths(config, config_path)
    _require(set(paths) == set(contents), "artifact roles do not match config inputs")
    artifacts = {role: {"source_path": str(path), "sha256": _digest(contents[role]),
                        "size_bytes": len(contents[role]), "snapshot_path": f"blobs/{_digest(contents[role])}"}
                 for role, path in paths.items()}
    isolation = _isolation(config, config_path.parent, output, paths)
    prompts = _prompts(contents["task_bank"], config["tasks"])
    planned, imported = _attempts(config, prompts, isolation, contents)
    readiness, binding = _readiness(config, artifacts, contents, isolation)
    return {
        "schema_version": SCHEMA_VERSION, "study_id": config["study_id"],
        "mode": config["mode"], "snapshot_path": str(output), "configuration": config,
        "snapshot_status": "ready_snapshot" if readiness["ready"] else "candidate_draft",
        "readiness": readiness, "runtime_binding_sha256": binding,
        "execution": {"status": "not_executed", "executed_by_stager": False,
                      "imported_record_count": len(imported)},
        "interpretation": {
            "task_selection": "diagnostic proposal; not a held-out confirmatory benchmark",
            "frozen_observations": "shared evidence across model repeats; not independent scientific replicates",
            "planned_status": "initial plan only; imported outcomes do not overwrite planned attempts",
            "imported_records": "unscored controller-supplied records; transport success is not scientific correctness",
        },
        "artifacts": artifacts, "isolation": isolation, "tasks": prompts,
        "planned_attempt_count": len(planned), "planned_attempts": planned,
        "imported_attempts": imported,
    }


def stage_study(config_path, output_dir):
    """Create a new immutable snapshot; never execute an attempt or overwrite."""
    config_path, output = Path(config_path).resolve(), Path(output_dir).absolute()
    _require(not output.exists() and not output.is_symlink(), f"refusing overwrite: {output}")
    output = output.resolve()
    config_bytes = _file(config_path)
    config = _json(config_bytes, "config")
    _config(config)
    paths = _input_paths(config, config_path)
    contents = {role: config_bytes if role == "config" else _file(path) for role, path in paths.items()}
    manifest = _build(config_path, output, contents)
    output.mkdir(parents=True, exist_ok=False)
    (output / "blobs").mkdir()
    written = set()
    for role, artifact in manifest["artifacts"].items():
        target = output / artifact["snapshot_path"]
        if target not in written:
            with target.open("xb") as stream:
                stream.write(contents[role])
            written.add(target)
    payload = json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False).encode("utf-8") + b"\n"
    with (output / "manifest.json").open("xb") as stream:
        stream.write(payload)
    checksum = _digest(payload)
    with (output / "manifest.sha256").open("x", encoding="ascii") as stream:
        stream.write(checksum + "\n")
    return verify_study(output, expected_sha256=checksum)


def verify_study(output_dir, expected_sha256=None):
    """Check every declared original/copy hash and rebuild all manifest contracts.

    A valid draft returns integrity_verified=True and readiness.ready=False.
    This does not validate arbitrary JSON Schema semantics, replay coverage,
    imported run records, biological claims, or real runtime isolation.
    """
    output = Path(output_dir).resolve()
    payload = _file(output / "manifest.json")
    digest = _digest(payload)
    seal = _file(output / "manifest.sha256").decode("ascii").strip()
    _require(re.fullmatch(r"[0-9a-f]{64}", seal) and seal == digest, "manifest checksum mismatch")
    if expected_sha256 is not None:
        _require(expected_sha256 == digest, "manifest does not match externally pinned digest")
    manifest = _json(payload, "manifest")
    _require(isinstance(manifest, dict) and isinstance(manifest.get("artifacts"), dict),
             "manifest must declare artifacts")
    _require("config" in manifest["artifacts"], "manifest is missing config artifact")
    contents = {}
    for role, item in manifest["artifacts"].items():
        _require(isinstance(item, dict), f"invalid artifact: {role}")
        sha = item.get("sha256")
        _require(isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha), f"invalid artifact digest: {role}")
        _require(item.get("snapshot_path") == f"blobs/{sha}", f"invalid snapshot path: {role}")
        source = item.get("source_path")
        _require(isinstance(source, str) and Path(source).is_absolute(), f"invalid source path: {role}")
        blob = output / item["snapshot_path"]
        _require(blob.resolve() == blob and not blob.is_symlink(), f"snapshot blob is a symlink: {role}")
        contents[role] = _file(blob)
        _require(len(contents[role]) == item.get("size_bytes") and _digest(contents[role]) == sha,
                 f"snapshot artifact hash mismatch: {role}")
        _require(_digest(_file(Path(source))) == sha, f"source artifact hash mismatch: {role}")
    config_path = Path(manifest["artifacts"]["config"]["source_path"])
    rebuilt = _build(config_path, output, contents)
    _require(_canonical(manifest) == _canonical(rebuilt), "manifest contracts or derived metadata were altered")
    return {
        "manifest_path": str(output / "manifest.json"), "manifest_sha256": digest,
        "integrity_verified": True,
        "digest_trust": "externally_pinned" if expected_sha256 is not None else "local_seal_only",
        "snapshot_status": manifest["snapshot_status"], "readiness": manifest["readiness"],
        "planned_attempt_count": manifest["planned_attempt_count"],
        "imported_attempt_count": len(manifest["imported_attempts"]),
        "execution": manifest["execution"],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    stage = commands.add_parser("stage", help="create an immutable offline draft or complete snapshot")
    stage.add_argument("--config", required=True)
    stage.add_argument("--output", required=True)
    verify = commands.add_parser("verify", help="verify hashes and contracts; never launch")
    verify.add_argument("--snapshot", required=True)
    verify.add_argument("--expected-sha256")
    verify.add_argument("--require-ready", action="store_true", help="exit 2 for a valid but incomplete draft")
    args = parser.parse_args(argv)
    try:
        result = (stage_study(args.config, args.output) if args.command == "stage"
                  else verify_study(args.snapshot, args.expected_sha256))
        print(json.dumps(result, indent=2, allow_nan=False))
        return 2 if getattr(args, "require_ready", False) and not result["readiness"]["ready"] else 0
    except (StudyError, OSError, UnicodeError) as exc:
        print(json.dumps({"error": str(exc), "integrity_verified": False}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
