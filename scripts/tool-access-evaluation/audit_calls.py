#!/usr/bin/env python3
"""Read-only audit of archived harness calls and SDK effort.

Call success is an operational result, never a claim of biological correctness.
The fixed study cohort is three tasks x two arms x three accepted replicates.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import math
from pathlib import Path


SCORER_PATH = Path(__file__).resolve().parents[1] / "harness-comparison" / "score_run.py"
spec = importlib.util.spec_from_file_location("harness_comparison_score_run", SCORER_PATH)
if spec is None or spec.loader is None:
    raise RuntimeError(f"Cannot load scorer: {SCORER_PATH}")
scorer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scorer)

TASKS = ("P1", "L3", "Z3")
ARMS = ("on", "off")
REPS = (0, 1, 2)
ATTEMPT = "attempt0001"


def _json_object(path: Path, warnings: list[str]) -> dict:
    value = scorer.read_json(path, warnings)
    if value is None:
        warnings.append(f"Missing or unreadable {path.name}")
        return {}
    if not isinstance(value, dict):
        warnings.append(f"{path.name} is not a JSON object")
        return {}
    return value


def _finite_number(value):
    return value if type(value) in (int, float) and math.isfinite(value) else None


def _source_hashes(run_dir: Path) -> dict[str, str]:
    """Hash only files consumed or used as a published-evaluation cross-check."""
    paths = [run_dir / name for name in (
        "run_meta.json", "design_result.json", "raw_tool_calls.json", "evaluation.json"
    )]
    paths += sorted(run_dir.glob("tool_calls.jsonl"))
    paths += sorted(run_dir.glob("session_*/tool_calls.jsonl"))
    return {
        str(path.relative_to(run_dir)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in paths if path.is_file()
    }


def _remove_exact_idless_mirrors(records):
    """Pair equivalent ID-less design/raw copies without collapsing repeats."""
    design_counts = Counter()
    for call, reference in records:
        if reference.startswith("design_result.json#") and not any(
            bool(call.get(key)) and isinstance(call.get(key), (str, int)) and not isinstance(call.get(key), bool)
            for key in ("tool_use_id", "tool_call_id", "id")
        ):
            design_counts[json.dumps(call, sort_keys=True, separators=(",", ":"))] += 1
    retained = []
    removed = 0
    for call, reference in records:
        if reference.startswith("raw_tool_calls.json#") and not any(
            bool(call.get(key)) and isinstance(call.get(key), (str, int)) and not isinstance(call.get(key), bool)
            for key in ("tool_use_id", "tool_call_id", "id")
        ):
            key = json.dumps(call, sort_keys=True, separators=(",", ":"))
            if design_counts[key]:
                design_counts[key] -= 1
                removed += 1
                continue
        retained.append((call, reference))
    return retained, removed


def _path_identity(root: Path):
    if root.name.startswith("rep"):
        return root.parent.name, root.name, None
    if root.name.startswith("attempt") and root.parent.name.startswith("rep"):
        parent = root.parent.parent
        arm = parent.name if parent.name in ARMS else None
        task = parent.parent.name if arm else parent.name
        return task, root.parent.name, arm
    return "unknown", "unknown", None


def audit_run(run_dir: Path) -> dict:
    """Normalize one run from raw files; published evaluation is cross-check only."""
    root = Path(run_dir)
    if not root.is_dir():
        raise ValueError(f"Run directory does not exist: {root}")
    warnings: list[str] = []
    meta = _json_object(root / "run_meta.json", warnings)
    result = _json_object(root / "design_result.json", warnings)
    records = scorer.collect_call_records(root, result, warnings)
    normalized_records, exact_mirrors_removed = _remove_exact_idless_mirrors(records)
    calls, call_warnings = scorer.normalize_calls(normalized_records)
    warnings.extend(call_warnings)
    summaries = scorer.call_summary(calls)
    by_tool = {}
    for name in sorted({call["tool_name"] for call in calls}):
        subset = [call for call in calls if call["tool_name"] == name]
        by_tool[name] = {
            "category": scorer.tool_category(name),
            "outcomes": dict(sorted(Counter(call["outcome"] for call in subset).items())),
        }
    published_path = root / "evaluation.json"
    published = scorer.read_json(published_path, warnings) if published_path.exists() else None
    if isinstance(published, dict):
        comparable = published.get("tool_summary") == summaries
        if not comparable:
            warnings.append("Published evaluation tool summary differs from raw-log normalization")
        published_check = {"present": True, "tool_summary_matches": comparable}
    else:
        published_check = {"present": published_path.exists(), "tool_summary_matches": None}
        if published_path.exists():
            warnings.append("Published evaluation is not a JSON object")
    path_task, rep, path_arm = _path_identity(root)
    task_id = str(meta.get("task_id") or path_task)
    arm = str(meta.get("condition") or meta.get("arm") or path_arm or "unknown")
    process_status = scorer.process_record(meta)["status"]
    if process_status == "unknown" and meta.get("status"):
        warnings.append(f"Unrecognized launcher status: {meta['status']}")
    return {
        "run_id": str(meta.get("run_id") or f"{task_id}/{arm}/{rep}/{root.name}"),
        "task_id": task_id,
        "arm": arm,
        "replicate": rep,
        "process_status": process_status,
        "scientific_task_outcome": "not_assessed",
        "call_counts": {
            "raw_records": len(records),
            "unique_calls": len(calls),
            "non_unique_or_unpaired_records": len(records) - len(calls),
            "exact_idless_mirrors_removed": exact_mirrors_removed,
            "missing_stable_id": sum(not call["stable_id"] for call in calls),
        },
        "operational_call_outcomes": summaries,
        "by_tool": by_tool,
        "sdk_effort": {
            "wall_seconds": _finite_number(meta.get("wall_seconds")),
            "total_cost_usd": _finite_number(meta.get("total_cost_usd")),
            "num_turns": meta.get("num_turns") if type(meta.get("num_turns")) is int else None,
        },
        "source_sha256": _source_hashes(root),
        "recorded_provenance_sha256": meta.get("provenance_sha256"),
        "published_evaluation_check": published_check,
        "warnings": warnings,
    }


def audit_study(study_root: Path) -> dict:
    root = Path(study_root)
    if not root.is_dir():
        raise ValueError(f"Study directory does not exist: {root}")
    runs = []
    for task in TASKS:
        for arm in ARMS:
            for rep in REPS:
                path = root / task / arm / f"rep{rep}" / ATTEMPT
                if not path.is_dir():
                    raise ValueError(f"Accepted run is missing: {path}")
                run = audit_run(path)
                if run["task_id"] != task or run["arm"] != arm:
                    raise ValueError(f"Run identity conflicts with accepted path: {path}")
                run["relative_path"] = str(path.relative_to(root))
                runs.append(run)
    return {
        "schema_version": "tool-access-call-audit-v1",
        "scope": "fixed accepted attempt0001 cohort: P1, L3, Z3; on/off; rep0-2",
        "study_root": str(root.resolve()),
        "study_json_sha256": hashlib.sha256((root / "study.json").read_bytes()).hexdigest()
        if (root / "study.json").is_file() else None,
        "scorer_sha256": hashlib.sha256(SCORER_PATH.read_bytes()).hexdigest(),
        "interpretation": "Operational tool-call outcomes and SDK effort only; scientific quality was not assessed.",
        "runs": runs,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    study = args.study_root.resolve()
    output = args.output.resolve()
    if output == study or study in output.parents:
        parser.error("--output must be outside the read-only study archive")
    report = audit_study(study)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"output": str(output), "runs": len(report["runs"])}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
