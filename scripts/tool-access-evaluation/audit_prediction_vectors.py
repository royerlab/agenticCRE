#!/usr/bin/env python3
"""Recompute arithmetic from archived prediction vectors, without inference.

This checks tool-return self-consistency, not the accuracy of an oracle or an
agent's final answer. A head partition is used only when a successful filter
return in the same run names the exact returned target(s) and stage(s).
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import statistics

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("harness_score_vectors", HERE.parent / "harness-comparison/score_run.py")
score = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(score)


def labels(value):
    if isinstance(value, str):
        return (value,)
    if isinstance(value, list) and all(isinstance(x, str) for x in value):
        return tuple(sorted(set(value)))
    return None


def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def compare(actual, expected):
    if not finite(actual):
        return {"status": "fail" if actual is not None else "unknown", "reported": actual,
                "recomputed": expected, "reason": "missing or non-finite numeric return"}
    return {"status": "pass" if math.isclose(actual, expected, rel_tol=1e-5, abs_tol=1e-6) else "fail",
            "reported": actual, "recomputed": expected}


def check_vector(payload, partitions=()):
    vector = payload.get("predictions")
    if not isinstance(vector, list) or not vector or not all(finite(x) for x in vector):
        return {"status": "unknown", "reason": "no finite one-dimensional vector", "checks": {}}
    checks = {name: compare(payload.get(name), value) for name, value in {
        "mean": statistics.fmean(vector), "max": max(vector), "min": min(vector),
        "std": statistics.pstdev(vector), "num_tasks": len(vector),
    }.items()}
    matching = [p for p in partitions
                if labels(p.get("target_celltypes")) == labels(payload.get("target_celltype"))
                and labels(p.get("timepoint")) == labels(payload.get("timepoint"))
                and labels(payload.get("target_celltype")) is not None
                and labels(payload.get("timepoint")) is not None]
    unique = {(tuple(p.get("target_indices", [])), tuple(p.get("background_indices", []))) for p in matching}
    partition_status = "unknown"
    if len(unique) == 1:
        target, background = next(iter(unique))
        valid = (target and background and len(set(target)) == len(target)
                 and len(set(background)) == len(background) and not set(target) & set(background)
                 and all(type(i) is int and 0 <= i < len(vector) for i in target + background))
        if valid:
            t = statistics.fmean(vector[i] for i in target)
            b = statistics.fmean(vector[i] for i in background)
            checks.update({"target_mean": compare(payload.get("target_mean"), t),
                           "background_mean": compare(payload.get("background_mean"), b),
                           "target_count": compare(payload.get("target_count"), len(target)),
                           "background_count": compare(payload.get("background_count"), len(background))})
            partition_status = "checked"
            eps = payload.get("log_gap_epsilon")
            if (payload.get("log_gap_formula") == "ln(target_mean + eps) - ln(background_mean + eps)"
                    and finite(eps) and eps > 0 and t + eps > 0 and b + eps > 0):
                checks["log_gap"] = compare(payload.get("log_gap"), math.log(t + eps) - math.log(b + eps))
            else:
                checks["log_gap"] = {"status": "unknown", "reason": "formula/epsilon not recognized or invalid domain"}
        else:
            partition_status = "invalid_filter_indices"
    elif len(unique) > 1:
        partition_status = "conflicting_filter_returns"
    states = Counter(x["status"] for x in checks.values())
    status = "fail" if states["fail"] else "pass" if states["pass"] else "unknown"
    return {"status": status, "check_states": dict(states),
            "scope": "available arithmetic only; unknown checks are not passes",
            "vector_length": len(vector), "target_celltype": payload.get("target_celltype"),
            "timepoint": payload.get("timepoint"), "partition_status": partition_status,
            "checks": checks}


def audit_run(run_dir: Path):
    path = run_dir / "raw_tool_calls.json"
    key = ""
    if not path.exists():
        path, key = run_dir / "design_result.json", "tool_calls"
    if not path.exists():
        return {"run_dir": str(run_dir), "status": "unknown", "reason": "no tool-call source", "vectors": []}
    raw = json.loads(path.read_text())
    calls = raw.get(key or "tool_calls", []) if isinstance(raw, dict) else raw
    partitions, predictions, seen = [], [], set()
    for index, call in enumerate(calls):
        name = call.get("tool_name") or call.get("name") or ""
        identity = call.get("tool_use_id") or call.get("tool_call_id") or f"row:{index}"
        if identity in seen:
            continue
        seen.add(identity)
        output = call.get("tool_output", call.get("full_return", call.get("result")))
        parts = list(score.payloads(output))
        if score.error_in(call) or any(score.error_in(p) for p in parts):
            continue
        for payload in parts:
            if score.bare_name(name) == "decima_filter_tasks" and "target_indices" in payload:
                partitions.append(payload)
            if score.bare_name(name) in {"decima_predict", "predict_activity"} and "predictions" in payload:
                predictions.append((identity, index, payload))
    records = []
    for identity, index, payload in predictions:
        result = check_vector(payload, partitions)
        result.update({"call_id": identity, "source_record": f"{path.name}#/{key + '/' if key else ''}{index}"})
        records.append(result)
    return {"run_dir": str(run_dir), "source": {"path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()},
            "vectors": records, "prediction_vector_calls": len(records),
            "arithmetic_states": dict(Counter(r["status"] for r in records)),
            "target_partition_states": dict(Counter(r.get("partition_status", "unknown") for r in records))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-root", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    archive = args.study_root.resolve()
    output = args.output.resolve()
    if output == archive or archive in output.parents:
        parser.error("--output must be outside the read-only study archive")
    paths = [archive / task / arm / f"rep{rep}" / "attempt0001"
             for task in ("P1", "L3", "Z3") for arm in ("on", "off") for rep in range(3)]
    missing = [str(p) for p in paths if not p.is_dir()]
    if missing:
        parser.error("Accepted run is missing: " + ", ".join(missing))
    runs = [audit_run(p) for p in paths]
    result = {"schema_version": "prediction-arithmetic-audit-v1", "runs": runs,
              "run_count": len(runs), "prediction_vector_calls": sum(r.get("prediction_vector_calls", 0) for r in runs),
              "arithmetic_states": dict(sum((Counter(r.get("arithmetic_states", {})) for r in runs), Counter())),
              "target_partition_states": dict(sum((Counter(r.get("target_partition_states", {})) for r in runs), Counter())),
              "limitations": ["No fresh model inference. Arithmetic is recomputed from archived vectors.",
                              "Final-answer prose and biological appropriateness are not evaluated.",
                              "No head indices are inferred from a sorted vocabulary or from another stage.",
                              "Partition linkage assumes one fixed checkpoint/head order within each historical pilot run."]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "runs"}, indent=2))


if __name__ == "__main__":
    main()
