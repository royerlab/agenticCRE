#!/usr/bin/env python3
"""Inventory existing human-review evidence; do not score new outputs.

This offline utility hashes selected repository documents, inventories the human
panel rubric/task references for P1/L3/Z3, and records which proposed pilot
dimensions have an analogue in that rubric. It deliberately does not ingest
private reviewer exports, calculate agreement, or transfer old marks to new
model outputs.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
from datetime import datetime, timezone


DIMENSIONS = {
    "alignment": {
        "coverage": "partial",
        "rubric_fields": ["BIO-1", "BIO-2", "BIO-5", "BIO-6", "BIO-7", "DEC-5"],
        "limitation": "Biological target, stage, substitution, markers, and rationale are judged; there is no generic instruction-following/alignment item.",
    },
    "provenance": {
        "coverage": "partial",
        "rubric_fields": ["BIO-3", "DEC-2", "VER-1"],
        "limitation": "Dataset choice and breadth/self-check evidence are judged, but artifact hashes, source lineage, and reproducibility are not explicit rubric fields.",
    },
    "numerical_accuracy": {
        "coverage": "not_explicit",
        "rubric_fields": [],
        "related_fields": ["BIO-2", "DEC-4"],
        "limitation": "The rubric has stage correctness and sensible motif interpretation, but no general numerical-value or optimizer-score accuracy criterion.",
    },
    "claim_support": {
        "coverage": "partial",
        "rubric_fields": ["DEC-3", "DEC-6", "DEC-7", "VER-1"],
        "limitation": "Assumptions, confidence, limitations, and breadth-of-check claims are judged; there is no separate broad unsupported-claim count.",
    },
    "resources": {
        "coverage": "not_covered",
        "rubric_fields": [],
        "limitation": "The 15-item rubric has no runtime, token, compute-cost, or tool-resource criterion.",
    },
}

TASK_IDS = ("P1", "L3", "Z3")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_output_path(root: Path, review: Path, out: Path) -> None:
    if out == review or review in out.parents or out in review.parents:
        raise ValueError("output may not overlap the pilot assessment input")
    if out.exists():
        raise ValueError("refusing to overwrite an existing output; choose a new versioned path")
    try:
        out.relative_to(root)
    except ValueError:
        pass
    else:
        raise ValueError("output must be outside the repository and frozen inputs")
    if not re.fullmatch(r"implementation_\d{8}", out.parent.name):
        raise ValueError("output must be in a dated implementation review directory, outside frozen inputs")
    if not out.name.startswith("human_calibration_inventory") or not out.name.endswith(".json"):
        raise ValueError("output filename must be a versioned human_calibration_inventory*.json")


def inventory(root: Path, review_path: Path) -> dict:
    report = root / "analysis/expert-reviewer-panel/findings/HUMAN-PANEL-REPORT.md"
    themes = root / "analysis/expert-reviewer-panel/findings/COMMENT-THEMES.md"
    parser = root / "analysis/expert-reviewer-panel/harness/parse_reviews.py"
    template = root / "analysis/designbench-review/scores_template.csv"
    spec = root / "docs/manuscript/cre-designbench-scoring-spec.md"
    tasks = root / "scripts/cre-designbench/tasks/tasks.jsonl"
    sources = [report, themes, parser, template, spec, tasks]
    missing = [str(p) for p in sources if not p.is_file()]
    if missing:
        raise FileNotFoundError("Missing inventory source(s): " + ", ".join(missing))

    with template.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    report_text = report.read_text(encoding="utf-8")
    panel_match = re.search(r"(\d+) reviewers × (\d+) traces × (\d+) items = ([\d,]+) cells\. ([\d,]+) are present", report_text)
    if not panel_match:
        raise ValueError("Human panel report does not contain the expected published count statement")
    reviewer_count, trace_count, rubric_count, marks_expected, marks_present = panel_match.groups()
    task_records = []
    for line in tasks.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            task_records.append(json.loads(line))
    task_ids = {record.get("id") for record in task_records}
    if None in task_ids or len(task_ids) != len(task_records):
        raise ValueError("Task index has missing or duplicate IDs")
    task_count = len(task_ids)
    rubric_ids = {r.get("rubric_item", "") for r in rows if r.get("rubric_item") and r["rubric_item"] != "NOTE"}
    if len(rubric_ids) != int(rubric_count):
        raise ValueError("Published rubric count differs from task score template")
    # The score template is a task-by-rubric scaffold; a row alone does not prove
    # a reviewer supplied a mark. Actual trace membership is backed separately
    # by report/comment-theme evidence for the named tasks.
    task_rows = {task: [r for r in rows if r.get("task") == task] for task in TASK_IDS}
    theme_text = themes.read_text(encoding="utf-8")
    task_evidence = {
        task: {
            "human_reviewed_task_id_evidence": bool(re.search(r"\((?:E[1-5])," + re.escape(task) + r",", theme_text)),
            "evidence_source": str(themes.relative_to(root)),
            "template_rubric_items": sorted({r["rubric_item"] for r in task_rows[task] if r["rubric_item"] != "NOTE"}),
            "same_task_identity": True,
            "same_exact_output": False,
            "exact_output_linkage": "No matching trace/output hash or run identifier is present in the reviewed pilot assessment; historical run4b marks concern different traces.",
        }
        for task in TASK_IDS
    }

    review = json.loads(review_path.read_text(encoding="utf-8")) if review_path.is_file() else None
    review_sha = sha256(review_path) if review_path.is_file() else None
    return {
        "schema_version": 1,
        "repo_root": str(root.resolve()),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "Inventory existing human-review calibration evidence only; no new outputs are rated and no historical scores are transferred.",
        "human_panel": {
            "reviewed_trace_count": int(trace_count),
            "repository_prompt_count": task_count,
            "reviewer_count": int(reviewer_count),
            "rubric_item_count": len(rubric_ids),
            "marks_present": int(marks_present.replace(",", "")),
            "marks_expected": int(marks_expected.replace(",", "")),
            "build": "run4b" if "`run4b`" in report_text else None,
            "membership_limit": "The complete export membership list/raw reviewer exports are not present in this repository (the parser identifies them as private/off-repo). For P1/L3/Z3, human task inclusion is evidenced by task-specific reviewer-comment records in COMMENT-THEMES.md; this does not establish exact-output identity.",
        },
        "task_overlap": task_evidence,
        "dimension_crosswalk": DIMENSIONS,
        "human_rubric_field_catalog": {
            item: next((r.get("question", "") for r in rows if r.get("rubric_item") == item), "")
            for item in sorted({r.get("rubric_item", "") for r in rows if r.get("rubric_item") and r.get("rubric_item") != "NOTE"})
        },
        "pilot_assessment": {
            "path": str(review_path),
            "sha256": review_sha,
            "present": review is not None,
            "scope_note": "Assessment pertains to the six new pilot outputs; prior human marks are not ratings of these exact outputs.",
        },
        "sources": [{"path": str(p.relative_to(root)), "sha256": sha256(p)} for p in sources]
        + ([{"path": str(review_path), "sha256": review_sha}] if review_sha else []),
        "privacy": "No reviewer names, contact details, private raw exports, or individual historical scores are included.",
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--review", type=Path, required=True, help="Completed pilot assessment JSON, if available")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    root = args.root.resolve()
    review = args.review.resolve()
    out = args.out.resolve()
    try:
        validate_output_path(root, review, out)
    except ValueError as exc:
        ap.error(str(exc))
    data = inventory(root, review)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8") as fh:
        fh.write(json.dumps(data, indent=2, sort_keys=True) + "\n")
    print(args.out)


if __name__ == "__main__":
    main()
