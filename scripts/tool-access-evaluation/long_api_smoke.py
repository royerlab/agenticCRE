#!/usr/bin/env python3
"""Bounded actual-SDK smoke for >60 s input stream and mixed tool transport.

No GPU/model inference is used. The only paid work is two capped API sessions,
which must be launched separately by the study controller after review.
"""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import threading

import run_access_study as runner


SLEEP_SECONDS = 70
MIN_SESSION_SECONDS = 65
SCIENCE_SEQUENCE = "A" * 200
SMOKE_SYSTEM_PROMPT = (
    "You are verifying a bounded execution interface. Follow the user task exactly, "
    "using the available tools. The scientific client and curated tools in this smoke "
    "return deterministic fake data; no scientific inference is performed. "
    "Finish promptly after writing /workspace/long_smoke.json."
)


class FakeScience:
    """Deterministic tool transport target; zero real science forwards."""
    def __init__(self):
        self.events = []
        self.oracle_evaluations = 0
        self.cancelled = False
        self.lock = threading.Lock()
        self.calls = []
        self.context_id = None

    def initialize(self):
        return None

    def begin_attempt(self, task, log_dir):
        self.events = []
        self.oracle_evaluations = 0
        self.cancelled = False
        self.calls = []
        self.context_id = task["context_id"]

    def call(self, method, arguments, *, access="native"):
        self.calls.append({"method": method, "access": access})
        base = {"event_id": f"fake-{len(self.calls):04d}",
                "context_id": self.context_id, "fake_science": True}
        if method == "metadata":
            return {**base, "heads": [{"celltype": "smoke", "timepoint": "24hpf"},
                                       {"celltype": "background", "timepoint": "24hpf"}]}
        if method == "filter_celltypes":
            return {**base, "targets": [{"index": 0, "celltype": "smoke"}],
                    "background": [{"index": 1, "celltype": "background"}]}
        if method == "decima_filter_tasks":
            return {**base, "target_indices": [0], "background_indices": [1],
                    "target_count": 1, "background_count": 1}
        if method in {"predict", "decima_predict"}:
            return {**base, "predictions": [0.75, 0.25], "target_mean": 0.75,
                    "background_mean": 0.25}
        return {"error": {"type": "ScienceDisabled", "message": "Only fake metadata/filter/predict are available"}}


def _prompt(arm: str) -> str:
    native = ("In the SECOND run_python call, import science_api from /public/api. "
              "Call science_api.filter_celltypes('smoke','24hpf') and "
              f"science_api.predict('{SCIENCE_SEQUENCE}'). ")
    curated = ("For arm C, also call decima_filter_tasks for smoke/24hpf and "
               f"decima_predict for sequence '{SCIENCE_SEQUENCE}', smoke/24hpf. "
               if arm == "C" else "")
    return (
        "You must make TWO separate run_python tool calls. In the FIRST call, "
        f"execute Python time.sleep({SLEEP_SECONDS}) and then write /workspace/stage1.txt "
        "containing ready. Wait for that tool result before continuing. "
        + curated + native +
        "In the SECOND run_python call, read stage1.txt; verify it says ready; "
        "write /workspace/long_smoke.json with exactly "
        '{"answer": 56, "stage": "ready", "native_prediction": [0.75, 0.25]}. '
        "Do not write long_smoke.json in the first call. Finish after the second call."
    )


def _tool_timing(run_dir: Path) -> tuple[int, float | None, set[str]]:
    path = run_dir / "tool_calls.jsonl"
    if not path.is_file():
        return 0, None, set()
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    code_times = [datetime.fromisoformat(row["timestamp"]) for row in rows
                  if row.get("tool") == "run_python"]
    elapsed = ((code_times[1] - code_times[0]).total_seconds()
               if len(code_times) >= 2 else None)
    return len(code_times), elapsed, {row.get("tool") for row in rows}


async def smoke(source_manifest_path: Path, output_root: Path) -> int:
    source_manifest_path = source_manifest_path.resolve(strict=True)
    source = json.loads(source_manifest_path.read_text())
    cli = Path(source["model"]["cli_path"]).resolve(strict=True)
    if runner._hash(cli) != source["runtime"]["cli_sha256"]:
        raise ValueError("CLI hash differs from reviewed source manifest")
    output_root = output_root.resolve()
    output_root.mkdir(parents=True, exist_ok=False)
    (output_root / "source_manifest.sha256").write_text(
        hashlib.sha256(source_manifest_path.read_bytes()).hexdigest() + "\n")
    runner.SYSTEM_PROMPT = SMOKE_SYSTEM_PROMPT
    manifest = {
        "model": source["model"], "context": {"head_count": 2},
        "limits": {"max_turns": 14, "timeout_seconds": 240,
                   "code_timeout_seconds": 120, "total_api_budget_usd": 2.0},
        "tasks": [{"task_id": "API_SMOKE", "level": "single_operation",
                   "context_id": "long-infrastructure-only", "target_celltype": "smoke",
                   "stage": "24hpf", "target_head_indices": [0],
                   "background_head_indices": [1],
                   "objective": {"mode": "target_only", "epsilon": None},
                   "candidates": [],
                   "total_scientific_work_cap": {"prediction_sequences": 0},
                   "prompt": _prompt("B")}],
        "cells": [{"run_id": f"LONG_API_SMOKE_{arm}", "task_id": "API_SMOKE",
                   "arm": arm, "rep": 0, "max_budget_usd": 1.0}
                  for arm in ("B", "C")],
    }
    report = {"schema_version": "tool-access-long-api-smoke-v1", "status": "fail",
              "purpose": "Actual SDK >65s control channel, fake scientific responses, excluded from measured cohort",
              "started_at": datetime.now(timezone.utc).isoformat(), "api_cap_usd": 2.0,
              "runs": []}
    try:
        for cell in manifest["cells"]:
            arm = cell["arm"]
            manifest["tasks"][0]["prompt"] = _prompt(arm)
            (output_root / f"smoke_manifest_{arm}.json").write_text(
                json.dumps(manifest, indent=2) + "\n")
            backend = FakeScience()
            run_dir = output_root / cell["run_id"]
            meta = await runner.run_attempt(manifest, cell, backend, run_dir)
            artifact = run_dir / "workspace/long_smoke.json"
            expected = {"answer": 56, "stage": "ready", "native_prediction": [0.75, 0.25]}
            artifact_valid = (artifact.is_file() and not artifact.is_symlink()
                              and json.loads(artifact.read_text()) == expected)
            code_calls, code_gap, tools = _tool_timing(run_dir)
            native_methods = {row["method"] for row in backend.calls if row["access"] == "native"}
            curated_methods = {row["method"] for row in backend.calls if row["access"] == "curated"}
            valid = (meta["status"] == "completed" and meta["cost_status"] == "known"
                     and artifact_valid and code_calls >= 2 and code_gap is not None
                     and code_gap >= MIN_SESSION_SECONDS
                     and {"filter_celltypes", "predict"} <= native_methods
                     and (arm == "B" or {"decima_filter_tasks", "decima_predict"} <= curated_methods)
                     and meta["oracle_evaluations"] == 0
                     and not meta.get("interrupted_tool_use_ids"))
            record = {"run_id": cell["run_id"], "status": meta["status"],
                      "cost_status": meta["cost_status"],
                      "total_cost_usd": meta["total_cost_usd"],
                      "artifact_valid": artifact_valid, "run_python_calls": code_calls,
                      "first_to_second_code_call_seconds": code_gap,
                      "native_methods": sorted(native_methods),
                      "curated_methods": sorted(curated_methods),
                      "oracle_evaluations": meta["oracle_evaluations"],
                      "interrupted_tool_result_count": len(meta.get("interrupted_tool_use_ids", [])),
                      "pass": valid}
            report["runs"].append(record)
            if not valid:
                raise RuntimeError(f"Long SDK transport smoke failed for {cell['run_id']}")
        report["status"] = "pass"
    except BaseException as exc:
        report["error"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        report["finished_at"] = datetime.now(timezone.utc).isoformat()
        report["known_api_cost_usd"] = sum(row["total_cost_usd"] for row in report["runs"]
                                           if row["cost_status"] == "known")
        report["cost_complete"] = len(report["runs"]) == 2 and all(
            row["cost_status"] == "known" for row in report["runs"])
        (output_root / "long_api_smoke_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "pass" else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output-root", required=True, type=Path)
    args = parser.parse_args(argv)
    return asyncio.run(smoke(args.manifest, args.output_root))


if __name__ == "__main__":
    raise SystemExit(main())
