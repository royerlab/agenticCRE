#!/usr/bin/env python3
"""Add evidence-linked diagnostic dimensions without changing frozen verdicts.

Reads an existing scientific review, measured resources and explicit supplemental
annotations. Never calls a model, submits a job, or infers correctness from tool
success. Outputs are new JSON, CSV and HTML artifacts outside the frozen study.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import html
import io
import json
import math
from pathlib import Path
import re

DIMENSIONS = ("alignment", "provenance", "numerical_accuracy", "claim_support")
STATUSES = {"pass", "mixed", "fail", "not_assessed"}
RESOURCE_FIELDS = (
    "api_cost_usd", "cost_status", "queue_seconds", "allocated_elapsed_seconds",
    "runner_wall_seconds", "gpu_allocated_hours", "cpu_allocated_hours",
    "accounted_cpu_seconds", "peak_recorded_step_maxrss_gib",
    "completed_decima_optimization_rounds", "collected_optimizer_seed_records",
    "uncached_input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens",
    "output_tokens",
)
NOTES = [
    "A dimension pass means the inspected evidence supports that dimension; it is not exhaustive verification of every claim or numerical quantity.",
    "Supplemental dimensions are post-pilot diagnostics, assessed by an internal unblinded model reviewer. They do not replace the frozen all-criteria verdicts.",
    "A provenance pass establishes linkage to recorded computational artifacts, not biological validity or experimental enhancer activity.",
    "Mixed means the reviewed evidence contains both supported and contradicted or unsupported components; it is not a numeric partial-credit score.",
    "No weighted composite or ON-as-answer-key score is computed. Operational tool success does not establish scientific correctness.",
    "L3 proxy delivery, requested-design completion and justified limitations are separate outcomes. Current-state activity does not establish future lineage fate.",
    "Raw prediction scores from different heads, stages or objectives must not be ranked across arms.",
    "GPU allocation is reserved time, not active GPU time. Missing costs and counters remain unknown. Recorded token components may not fully account for delegated traffic.",
    "The six-run pilot has one observation per task and arm. It does not estimate reproducibility or establish a causal benefit of biological priors.",
]


def read_json(path):
    return json.loads(Path(path).read_text())


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cell_key(cell):
    rep = cell.get("replicate", cell.get("rep", 0))
    if type(rep) is not int or rep < 0:
        raise ValueError("replicate must be a nonnegative integer")
    if not isinstance(cell.get("task_id"), str) or cell.get("arm") not in {"on", "off"}:
        raise ValueError("Missing task identity or invalid ON/OFF arm")
    return cell["task_id"], cell["arm"], rep


def indexed(cells, label):
    result = {}
    for cell in cells:
        key = cell_key(cell)
        if key in result:
            raise ValueError(f"Duplicate {label} cell: {key}")
        result[key] = cell
    if not result:
        raise ValueError(f"No {label} cells")
    return result


def under(path, root):
    return path == root or root in path.parents


def evidence_receipt(reference, roots):
    """Verify artifact existence and JSON pointers, recording original bytes' hash."""
    if not isinstance(reference, str) or not reference.strip():
        raise ValueError("Evidence must be a nonempty artifact reference")
    raw_path, separator, pointer = reference.partition("#")
    path = Path(raw_path)
    if not path.is_absolute():
        raise ValueError(f"Evidence path must be absolute: {reference}")
    path = path.resolve()
    if not any(under(path, root) for root in roots):
        raise ValueError(f"Evidence outside study/review roots: {reference}")
    if not path.is_file():
        raise ValueError(f"Evidence artifact missing: {reference}")
    if separator and pointer:
        if not pointer.startswith("/"):
            raise ValueError(f"Evidence fragment must be a JSON pointer: {reference}")
        try:
            value = read_json(path)
            for token in pointer[1:].split("/"):
                token = token.replace("~1", "/").replace("~0", "~")
                if isinstance(value, list):
                    if not re.fullmatch(r"0|[1-9][0-9]*", token):
                        raise ValueError("Invalid list index")
                    value = value[int(token)]
                elif isinstance(value, dict):
                    value = value[token]
                else:
                    raise ValueError("Pointer traverses a scalar")
        except (ValueError, IndexError, KeyError, TypeError) as exc:
            raise ValueError(f"Unresolved evidence pointer: {reference}") from exc
    return {"reference": reference, "path": str(path), "sha256": sha256(path)}


def build_report(review_path, resources_path, annotations_path):
    review_path, resources_path, annotations_path = map(Path, (review_path, resources_path, annotations_path))
    review, resources, annotations = map(read_json, (review_path, resources_path, annotations_path))
    if annotations.get("schema_version") != "harness-dimensions-v1":
        raise ValueError("Unsupported dimension annotation schema")
    if annotations.get("assessment_scope") != "post_pilot_diagnostic":
        raise ValueError("Supplement must explicitly disclose post-pilot diagnostic scope")
    if annotations.get("review_sha256") != sha256(review_path):
        raise ValueError("Original scientific review hash changed")
    if not annotations.get("assessor"):
        raise ValueError("Explicit assessor required")
    study = Path(annotations["study_root"])
    if not study.is_absolute() or not study.is_dir():
        raise ValueError("Existing absolute frozen study_root required")
    study = study.resolve()
    roots = (study, review_path.resolve().parent.parent)
    original = indexed(review["cells"], "original review")
    measured = indexed(resources["rows"], "resource")
    supplement = indexed(annotations["cells"], "supplemental annotation")
    if original.keys() != measured.keys() or original.keys() != supplement.keys():
        raise ValueError("Review, resource and annotation cell identities must match exactly")
    rows, evidence = [], {}
    for key in sorted(original):
        source, resource, annotation = original[key], measured[key], supplement[key]
        task, arm, rep = key
        attempt = Path(resource["source_attempt"]).resolve()
        expected_parent = study / task / arm / f"rep{rep}"
        if not attempt.is_dir() or attempt.parent != expected_parent or not re.fullmatch(r"attempt[0-9]{4}", attempt.name):
            raise ValueError(f"Resource source_attempt does not match cell/study: {key}")
        dimensions = annotation.get("dimensions", {})
        if set(dimensions) != set(DIMENSIONS):
            raise ValueError(f"Exactly four diagnostic dimensions required: {key}")
        for dimension in DIMENSIONS:
            item = dimensions[dimension]
            if item.get("status") not in STATUSES or not str(item.get("reason", "")).strip():
                raise ValueError(f"Invalid status or missing explanation: {key}/{dimension}")
            refs = item.get("evidence")
            if not isinstance(refs, list) or (item["status"] != "not_assessed" and not refs):
                raise ValueError(f"Assessed dimensions require evidence: {key}/{dimension}")
            for reference in refs:
                if reference not in evidence:
                    evidence[reference] = evidence_receipt(reference, roots)
        values = {field: resource.get(field) for field in RESOURCE_FIELDS}
        for field, value in values.items():
            if field == "cost_status" or value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError(f"Invalid nonnegative resource quantity: {key}/{field}")
        machine_path = review_path.parent / "machine_evaluations" / f"{task}_{arm}.json"
        machine = read_json(machine_path) if rep == 0 and machine_path.is_file() else None
        rows.append({
            "task_id": task, "arm": arm, "replicate": rep,
            "original_execution_judgment": source["execution_judgment"],
            "original_task_outcome": source["task_outcome"],
            "original_biological_checks": source["biological_checks"],
            "requested_design_completed": source["requested_design_completed"],
            "proxy_candidate_delivered": source["proxy_candidate_delivered"],
            "original_outcome_kind": source["outcome_kind"],
            "decisions": source.get("decisions"),
            "dimensions": dimensions, "resources": values,
            "source_attempt": str(attempt),
            "tool_diagnostics": None if machine is None else machine.get("tool_summary"),
            "tool_diagnostics_source": str(machine_path) if machine is not None else None,
            "tool_diagnostics_sha256": sha256(machine_path) if machine is not None else None,
        })
    summaries = {}
    for arm in ("on", "off"):
        group = [row for row in rows if row["arm"] == arm]
        if not group:
            continue
        costs = [r["resources"]["api_cost_usd"] for r in group]
        known = [x for x in costs if x is not None]
        summaries[arm] = {
            "n": len(group),
            "frozen_task_outcomes": dict(Counter(r["original_task_outcome"]["status"] for r in group)),
            "dimension_counts": {d: dict(Counter(r["dimensions"][d]["status"] for r in group)) for d in DIMENSIONS},
            "recorded_api_cost_known_sum_usd": sum(known) if known else None,
            "api_cost_unknown_cells": len(costs) - len(known),
            "api_cost_total_usd": sum(known) if len(known) == len(costs) else None,
        }
    return {
        "schema_version": "harness-dimension-report-v1", "created_at": datetime.now(timezone.utc).isoformat(),
        "assessment_scope": annotations["assessment_scope"], "assessor": annotations["assessor"],
        "study_root": str(study), "original_verdicts_preserved": True,
        "inputs": [{"path": str(p.resolve()), "sha256": sha256(p)} for p in (review_path, resources_path, annotations_path)],
        "notes": NOTES, "cells": rows, "arm_descriptive_summaries": summaries,
        "evidence_manifest": list(evidence.values()),
    }


def csv_text(report):
    fields = ["task_id", "arm", "replicate", "frozen_task_outcome", "requested_design_completed", "proxy_candidate_delivered"]
    fields += [f"{d}_{part}" for d in DIMENSIONS for part in ("status", "reason")]
    fields += list(RESOURCE_FIELDS)
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=fields)
    writer.writeheader()
    for row in report["cells"]:
        flat = {key: row[key] for key in fields[:3]}
        flat.update(frozen_task_outcome=row["original_task_outcome"]["status"], requested_design_completed=row["requested_design_completed"], proxy_candidate_delivered=row["proxy_candidate_delivered"])
        for d in DIMENSIONS:
            for part in ("status", "reason"):
                flat[f"{d}_{part}"] = row["dimensions"][d][part]
        flat.update({key: "unknown" if value is None else value for key, value in row["resources"].items()})
        writer.writerow(flat)
    return out.getvalue()


def html_text(report):
    def esc(value):
        return html.escape("unknown" if value is None else str(value))
    labels = {"alignment": "Target / objective alignment", "provenance": "Candidate provenance", "numerical_accuracy": "Numerical accuracy", "claim_support": "Claim support"}
    parts = ['<!doctype html><html><head><meta charset="utf-8"><title>Harness pilot: diagnostic dimensions</title><style>body{font:16px/1.5 system-ui;max-width:1300px;margin:32px auto;padding:0 20px;color:#18232d}table{border-collapse:collapse;width:100%;font-size:14px}td,th{border:1px solid #ccd4db;padding:7px;text-align:left;vertical-align:top}th{background:#eef2f5}code{overflow-wrap:anywhere}details{margin:12px 0}li{margin:6px 0}</style></head><body><h1>Harness pilot: diagnostic dimensions</h1>',
             '<p>Original verdicts are retained alongside supplemental, evidence-linked diagnostic assessments. No new agent runs were required to generate this report.</p>',
             '<p>Assessor: '+esc(report['assessor'])+'. Scope: '+esc(report['assessment_scope'])+'.</p>',
             '<table><tr>'+''.join('<th>'+esc(x)+'</th>' for x in ['Task', 'Arm', 'Rep', 'Frozen verdict', *labels.values(), 'API USD', 'GPU allocated h'])+'</tr>']
    for row in report['cells']:
        values = [row['task_id'], row['arm'], row['replicate'], row['original_task_outcome']['status']]
        values += [row['dimensions'][d]['status'] for d in DIMENSIONS]
        values += [None if row['resources'][k] is None else f"{row['resources'][k]:.3f}" for k in ('api_cost_usd','gpu_allocated_hours')]
        parts.append('<tr>'+''.join('<td>'+esc(v)+'</td>' for v in values)+'</tr>')
    parts.append('</table>')
    for row in report['cells']:
        parts.append('<details><summary>'+esc(f"{row['task_id']} {row['arm'].upper()} rep{row['replicate']}")+' — evidence and explanations</summary>')
        parts.append('<p><b>Original verdict:</b> '+esc(row['original_task_outcome']['reason'])+'</p>')
        parts.append('<p>Requested computational design completed: '+esc(row['requested_design_completed'])+'. Proxy candidate delivered: '+esc(row['proxy_candidate_delivered'])+'. Neither field denotes experimental validation.</p>')
        for d in DIMENSIONS:
            item=row['dimensions'][d]
            parts.append('<p><b>'+esc(labels[d])+': '+esc(item['status'])+'</b> — '+esc(item['reason'])+'</p><ul>'+''.join('<li><code>'+esc(e)+'</code></li>' for e in item['evidence'])+'</ul>')
        parts.append('</details>')
    parts.append('<h2>Interpretation and limits</h2><ul>'+''.join('<li>'+esc(n)+'</li>' for n in report['notes'])+'</ul></body></html>')
    return '\n'.join(parts)+'\n'


def write_outputs(report, output_dir):
    output_dir = Path(output_dir).resolve()
    if under(output_dir, Path(report['study_root']).resolve()):
        raise ValueError("Derived reports must be outside the frozen study")
    files = {
        "dimension_report.json": json.dumps(report, indent=2, allow_nan=False)+'\n',
        "dimension_results.csv": csv_text(report),
        "dimension_report.html": html_text(report),
    }
    if any((output_dir/name).exists() for name in files):
        raise FileExistsError("Derived outputs already exist; choose a new versioned output directory")
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        with (output_dir/name).open('x') as handle:
            handle.write(content)
    return [str(output_dir/name) for name in files]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review-json', type=Path, required=True)
    parser.add_argument('--resources-json', type=Path, required=True)
    parser.add_argument('--dimension-assessments', type=Path, required=True)
    parser.add_argument('--out-dir', type=Path, required=True)
    args = parser.parse_args()
    report = build_report(args.review_json, args.resources_json, args.dimension_assessments)
    print(json.dumps({'outputs': write_outputs(report, args.out_dir), 'cells': len(report['cells']), 'original_verdicts_preserved': True}))


if __name__ == '__main__':
    main()
