#!/usr/bin/env python3
"""Continue only unattempted cells of a frozen tool-access study.

This is an additive controller for a batch stopped by the original controller
on a terminal, known-cost SDK resource limit. It imports the frozen runner and
never changes or retries existing attempt directories.
"""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
from typing import Any


RESOURCE_SUBTYPES = frozenset({"error_max_turns", "error_max_budget", "error_max_budget_usd"})
RESUME_SCHEMA = "tool-access-resume-approval-v1"


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def read_object(path: Path) -> dict:
    value = json.loads(path.read_text())
    if not isinstance(value, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return value


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ValueError(f"Cannot import frozen source: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def verify_approval(manifest_path: Path, launch_path: Path, resume_path: Path,
                    manifest: dict, runner_path: Path) -> dict:
    launch = read_object(launch_path)
    study_hash = digest(manifest_path)
    if (launch.get("study_sha256") != study_hash
            or launch.get("authorization_kind") != "user_autonomous"
            or set(launch.get("gates_passed", [])) != set(manifest.get("gates", []))):
        raise ValueError("Original launch approval does not match frozen study and gates")
    receipt = read_object(resume_path)
    expected = {"study_sha256": study_hash,
                "launch_receipt_sha256": digest(launch_path),
                "frozen_runner_sha256": digest(runner_path),
                "resume_controller_sha256": digest(Path(__file__).resolve())}
    if receipt.get("schema_version") != RESUME_SCHEMA:
        raise ValueError("Resume approval schema mismatch")
    if receipt.get("authorization_kind") != "user_autonomous":
        raise ValueError("Resume approval authorization missing")
    for key, value in expected.items():
        if receipt.get(key) != value:
            raise ValueError(f"Resume approval {key} mismatch")
    review_path = receipt.get("review_path")
    if not isinstance(review_path, str) or not review_path:
        raise ValueError("Independent resume review path missing")
    review = read_object(Path(review_path).resolve(strict=True))
    if digest(Path(review_path)) != receipt.get("review_sha256"):
        raise ValueError("Independent resume review hash mismatch")
    if (review.get("decision") != "GO"
            or review.get("resume_controller_sha256") != expected["resume_controller_sha256"]
            or review.get("study_sha256") != study_hash):
        raise ValueError("Independent resume review does not approve this controller and study")
    return receipt


def _terminal_record(run_dir: Path) -> dict:
    matches = []
    with (run_dir / "raw_messages.jsonl").open() as stream:
        for line in stream:
            row = json.loads(line)
            if row.get("type") == "ResultMessage":
                matches.append(row.get("message"))
    if len(matches) != 1 or not isinstance(matches[0], dict):
        raise ValueError(f"Expected exactly one raw SDK terminal result: {run_dir}")
    return matches[0]


def classify_terminal(cell: dict, run_dir: Path) -> dict:
    """Accept completed or declared resource-cap outcomes; reject infrastructure failures."""
    meta = read_object(run_dir / "run_meta.json")
    for key in ("run_id", "task_id", "arm", "rep"):
        if meta.get(key) != cell.get(key):
            raise ValueError(f"Existing attempt identity mismatch: {run_dir.name}:{key}")
    if meta.get("cost_status") != "known":
        raise ValueError(f"Existing attempt has unknown SDK cost: {run_dir.name}")
    cost = meta.get("total_cost_usd")
    if type(cost) not in (int, float) or not math.isfinite(cost) or cost < 0:
        raise ValueError(f"Existing attempt has invalid SDK cost: {run_dir.name}")
    if meta.get("finished_at") is None or meta.get("rpc_thread_stuck") is True:
        raise ValueError(f"Existing attempt did not finish cleanly: {run_dir.name}")
    if meta.get("science_thread_drained") is False:
        raise ValueError(f"Existing attempt science thread remained active: {run_dir.name}")
    expected_tools = {"mcp__study__run_python"}
    if cell["arm"] == "C":
        expected_tools.update({"mcp__study__decima_filter_tasks",
                               "mcp__study__decima_predict", "mcp__study__decima_optimize"})
    startup = meta.get("startup_tools")
    if not isinstance(startup, list) or len(startup) != len(expected_tools) or set(startup) != expected_tools:
        raise ValueError(f"Existing attempt startup tools differ from arm allowlist: {run_dir.name}")
    raw = _terminal_record(run_dir)
    for key in ("subtype", "is_error", "num_turns", "session_id"):
        meta_key = {"subtype": "sdk_result_subtype", "is_error": "sdk_result_is_error",
                    "num_turns": "num_turns", "session_id": "sdk_session_id"}[key]
        if meta.get(meta_key) != raw.get(key):
            raise ValueError(f"Existing attempt raw terminal mismatch: {run_dir.name}:{key}")
    raw_cost = raw.get("total_cost_usd")
    if type(raw_cost) not in (int, float) or not math.isclose(cost, raw_cost, rel_tol=0, abs_tol=1e-9):
        raise ValueError(f"Existing attempt raw cost mismatch: {run_dir.name}")
    subtype = meta.get("sdk_result_subtype")
    if meta.get("status") == "completed" and subtype == "success" and meta.get("sdk_result_is_error") is False:
        kind = "completed"
    elif (meta.get("status") in {"sdk_error", "failed"}
          and subtype in RESOURCE_SUBTYPES and meta.get("sdk_result_is_error") is True):
        kind = "recorded_resource_stop"
    else:
        raise ValueError(f"Existing attempt has unexplained infrastructure/SDK failure: {run_dir.name}")
    return {"run_id": cell["run_id"], "classification": kind,
            "status": meta["status"], "sdk_result_subtype": subtype,
            "validation_status": meta.get("validation_status"), "cost_usd": float(cost),
            "run_meta_sha256": digest(run_dir / "run_meta.json")}


def plan_resume(manifest: dict, runs_root: Path, receipt: dict) -> tuple[list[dict], list[dict]]:
    cells = manifest["cells"]
    ids = [cell["run_id"] for cell in cells]
    if len(set(ids)) != len(ids):
        raise ValueError("Frozen manifest has duplicate run IDs")
    if not runs_root.is_dir():
        raise ValueError("Original runs root is missing")
    actual_dirs = {p.name for p in runs_root.iterdir() if p.is_dir()}
    unexpected = actual_dirs - set(ids)
    if unexpected:
        raise ValueError(f"Unexpected attempt directories: {sorted(unexpected)}")
    existing = []
    pending = []
    seen_gap = False
    for cell in cells:
        run_dir = runs_root / cell["run_id"]
        if run_dir.exists():
            if seen_gap:
                raise ValueError(f"Existing attempts are not a prefix of frozen cell order: {cell['run_id']}")
            if not run_dir.is_dir() or run_dir.is_symlink():
                raise ValueError(f"Existing attempt path is not a real directory: {run_dir}")
            existing.append(classify_terminal(cell, run_dir))
        else:
            seen_gap = True
            pending.append(cell)
    pinned = receipt.get("existing_run_meta_sha256")
    actual = {record["run_id"]: record["run_meta_sha256"] for record in existing}
    if pinned != actual:
        raise ValueError("Resume receipt does not bind exact existing attempt metadata")
    if not existing or not pending:
        raise ValueError("Resume requires a stopped partial batch with existing and pending cells")
    return existing, pending


def _append_lifecycle(path: Path, event: dict) -> None:
    with path.open("a") as stream:
        stream.write(json.dumps({"at": utcnow(), **event}, sort_keys=True) + "\n")
        stream.flush()


def execute(manifest_path: Path, runs_root: Path, launch_path: Path,
            resume_path: Path, analysis_dir: Path, *, check_only: bool = False,
            backend_factory=None, attempt_fn=None) -> dict:
    manifest_path = manifest_path.resolve(strict=True)
    runs_root = runs_root.resolve(strict=True)
    launch_path = launch_path.resolve(strict=True)
    resume_path = resume_path.resolve(strict=True)
    manifest = read_object(manifest_path)
    study_root = Path(manifest["study_root"]).resolve(strict=True)
    if manifest_path != study_root / "study.json" or runs_root != study_root / "runs":
        raise ValueError("Resume must use the exact frozen study and original runs root")
    runner_path = study_root / "code" / "run_access_study.py"
    runner = load_module(runner_path, "frozen_tool_access_runner")
    receipt = verify_approval(manifest_path, launch_path, resume_path, manifest, runner_path)
    runner._verify_frozen_files(manifest, manifest_path)
    existing, pending = plan_resume(manifest, runs_root, receipt)
    plan = {"study_sha256": digest(manifest_path),
            "frozen_runner_sha256": digest(runner_path),
            "resume_controller_sha256": digest(Path(__file__).resolve()),
            "launch_receipt_sha256": digest(launch_path),
            "resume_approval_sha256": digest(resume_path),
            "existing": existing, "pending_run_ids": [cell["run_id"] for cell in pending]}
    if check_only:
        return plan
    analysis_dir = analysis_dir.resolve()
    if study_root not in analysis_dir.parents or analysis_dir == study_root / "analysis":
        raise ValueError("Resumed analysis must be a new child of the frozen study root")
    analysis_dir.mkdir(parents=True, exist_ok=False)
    lifecycle = analysis_dir / "lifecycle.jsonl"
    lifecycle.touch(exist_ok=False)
    (analysis_dir / "resume_plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    _append_lifecycle(lifecycle, {"event": "resume_started", "existing_run_ids": [r["run_id"] for r in existing],
                                  "pending_run_ids": plan["pending_run_ids"]})
    if backend_factory is None:
        scientific = runner._module("scientific_backend")
        backend = scientific.ScientificBackend(manifest["snapshot_root"], manifest["paths_file"],
                                               max_rounds=int(manifest.get("max_rounds", 1)))
    else:
        backend = backend_factory(manifest)
    backend.initialize()
    runner._module("reference_preflight").verify_assets(backend, manifest["context"])
    _append_lifecycle(lifecycle, {"event": "scientific_assets_verified"})
    outcomes = list(existing)
    failure = None
    for cell in pending:
        run_dir = runs_root / cell["run_id"]
        if run_dir.exists():
            raise ValueError(f"Unattempted cell unexpectedly appeared: {run_dir}")
        _append_lifecycle(lifecycle, {"event": "attempt_start", "run_id": cell["run_id"]})
        try:
            if attempt_fn is None:
                runner_meta = asyncio.run(runner.run_attempt(manifest, cell, backend, run_dir))
            else:
                runner_meta = attempt_fn(manifest, cell, backend, run_dir)
            record = classify_terminal(cell, run_dir)
            outcomes.append(record)
            _append_lifecycle(lifecycle, {"event": "attempt_terminal", **record})
        except BaseException as exc:
            failure = {"run_id": cell["run_id"], "error_type": type(exc).__name__, "error": str(exc)}
            _append_lifecycle(lifecycle, {"event": "resume_halted", **failure})
            break
    control_summary = {"schema_version": "tool-access-resume-control-summary-v1",
                       "study_sha256": plan["study_sha256"],
                       "planned_sessions": len(manifest["cells"]),
                       "previous_terminal_sessions": len(existing),
                       "new_terminal_sessions": len(outcomes) - len(existing),
                       "total_terminal_sessions": len(outcomes),
                       "resource_stops": [r["run_id"] for r in outcomes
                                          if r["classification"] == "recorded_resource_stop"],
                       "total_known_sdk_cost_usd": sum(r["cost_usd"] for r in outcomes),
                       "status": "completed" if failure is None else "halted",
                       "failure": failure,
                       "analysis_dir": str(analysis_dir)}
    (analysis_dir / "resume_control_summary.json").write_text(json.dumps(control_summary, indent=2) + "\n")
    _append_lifecycle(lifecycle, {"event": "resume_finished", "status": control_summary["status"],
                                  "terminal_sessions": len(outcomes)})
    summarizer = load_module(study_root / "code" / "summarize_access_study.py", "frozen_tool_access_summary")
    summarizer.write_summary(manifest_path, runs_root, analysis_dir / "study_summary")
    return control_summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--launch-approval", type=Path, required=True)
    parser.add_argument("--resume-approval", type=Path, required=True)
    parser.add_argument("--analysis-dir", type=Path)
    parser.add_argument("--check", action="store_true", help="Validate hashes and resume plan without GPU or writes")
    args = parser.parse_args(argv)
    study_root = args.manifest.resolve(strict=True).parent
    analysis_dir = args.analysis_dir or study_root / "analysis-resumed"
    result = execute(args.manifest, args.output_root, args.launch_approval,
                     args.resume_approval, analysis_dir, check_only=args.check)
    print(json.dumps(result, indent=2), flush=True)
    return 0 if result.get("status", "ready") != "halted" else 1


if __name__ == "__main__":
    raise SystemExit(main())
