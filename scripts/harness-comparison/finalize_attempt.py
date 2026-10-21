#!/usr/bin/env python3
"""Durably mark a killed harness attempt partial without replacing completion."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path


def capture_referenced_outputs(directory: Path, calls) -> dict:
    capture_path = Path(__file__).with_name("artifact_capture.py")
    spec = importlib.util.spec_from_file_location("harness_comparison_artifact_capture", capture_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.capture_artifacts(directory, calls)


def atomic_json(path: Path, value) -> None:
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def score_if_missing(directory: Path, meta: dict) -> dict:
    evaluation_path = directory / "evaluation.json"
    scorer = Path(__file__).with_name("score_run.py")
    if not evaluation_path.exists() and scorer.exists():
        try:
            spec = importlib.util.spec_from_file_location("harness_comparison_score", scorer)
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module
            spec.loader.exec_module(module)
            atomic_json(evaluation_path, module.score_run(directory))
        except Exception as exc:
            meta["scoring_error"] = f"{type(exc).__name__}: {exc}"
            atomic_json(directory / "run_meta.json", meta)
    return meta


def finalize(directory: Path, reason: str) -> dict:
    directory = directory.resolve()
    meta_path = directory / "run_meta.json"
    if not meta_path.exists():
        meta = {"schema_version": 1, "status": "running", "run_dir": str(directory)}
    else:
        meta = json.loads(meta_path.read_text())
    # The runner writes a terminal status and finished_at atomically in its
    # own finally block. Preserve completed results and genuine SDK/tool
    # failures, including their known cost and sdk_result.
    if meta.get("status") in {"completed", "planned"} or (
            meta.get("status") != "running" and meta.get("finished_at")):
        calls_path = directory / "raw_tool_calls.json"
        if calls_path.exists():
            calls = json.loads(calls_path.read_text())
        elif (directory / "design_result.json").exists():
            calls = json.loads((directory / "design_result.json").read_text()).get("tool_calls", [])
        else:
            calls = []
        capture_referenced_outputs(directory, calls)
        return score_if_missing(directory, meta)

    calls_path = directory / "raw_tool_calls.json"
    if not calls_path.exists():
        calls = []
        calls_path.write_text("[]\n")
    else:
        calls = json.loads(calls_path.read_text())
    messages_path = directory / "raw_messages.jsonl"
    messages_path.touch(exist_ok=True)
    final_text_path = directory / "final_text.txt"
    final_text_path.touch(exist_ok=True)
    result_path = directory / "design_result.json"
    if result_path.exists():
        result = json.loads(result_path.read_text())
        result["tool_calls"] = calls
        result.setdefault("metadata", {})
        result["metadata"]["partial"] = True
        result["metadata"]["total_cost_usd"] = None
        result["final_text"] = final_text_path.read_text()
    else:
        result = {"status": "partial", "success": False, "tool_calls": calls,
                  "final_text": final_text_path.read_text(),
                  "metadata": {"partial": True, "total_cost_usd": None}}
    atomic_json(result_path, result)
    atomic_json(calls_path, calls)
    capture_referenced_outputs(directory, calls)

    meta.update(status="interrupted", error_type="interrupted", error=reason,
                partial=True, cost_status="unknown", total_cost_usd=None,
                n_tool_calls=len(calls), finished_at=datetime.now(timezone.utc).isoformat())
    atomic_json(meta_path, meta)

    # Evaluation is useful for partial attempts too. Scorer failure is itself
    # recorded and never prevents the lifecycle metadata from being durable.
    return score_if_missing(directory, meta)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--reason", default="Scheduler stopped runner after graceful shutdown window")
    args = parser.parse_args(argv)
    result = finalize(args.run_dir, args.reason)
    print(json.dumps({"run_dir": str(args.run_dir), "status": result.get("status")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
