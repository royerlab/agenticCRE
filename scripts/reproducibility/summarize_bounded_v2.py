"""V2-only study analysis using the explicit v2 extraction/evidence adapter.

The v1 summarizer is imported into a private module and supplied the v2 scorer.
No v1 files, runs, or frozen summaries are modified. Raw runtime calls still feed
tool-trace grouping; evidence alias normalization never changes the raw trace.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def _module(name):
    path = HERE / (name + ".py")
    spec = importlib.util.spec_from_file_location("_v2_analysis_" + name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base, scorer = _module("summarize_bounded"), _module("score_bounded_v2")
base.scorer = scorer
base.SCORER_PATH = HERE / "score_bounded_v2.py"
base.CSV_FIELDS = (*base.CSV_FIELDS, "strict_raw_json_compliance", "answer_extraction_status")


def summarize_study(cohort_directory, output_root):
    protocol, _ = base._read(Path(cohort_directory) / "protocol.json")
    if protocol.get("answer_extraction_policy") != scorer.EXTRACTION_POLICY:
        raise ValueError("V2 analysis requires an explicitly frozen v2 extraction policy")
    report = base.summarize_study(cohort_directory, output_root)
    report["v1_summarizer_sha256"] = report["summarizer_sha256"]
    report["summarizer_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    report["v1_scorer_sha256"] = hashlib.sha256((HERE / "score_bounded.py").read_bytes()).hexdigest()
    report["answer_extraction_policy"] = scorer.EXTRACTION_POLICY
    outcomes = {row["attempt_id"]: row for row in report["outcomes"]}
    for row in report["attempt_rows"]:
        extraction = outcomes.get(row["attempt_id"], {}).get("v2_answer_extraction", {})
        row["strict_raw_json_compliance"] = extraction.get("strict_raw_json_compliance")
        row["answer_extraction_status"] = extraction.get("status", "unavailable")
    for task_id, aggregate in report["tasks"].items():
        rows = [r for r in report["attempt_rows"] if r["task_id"] == task_id]
        n = aggregate["scheduled_attempts"]
        compliant = sum(r["strict_raw_json_compliance"] is True for r in rows)
        aggregate["strict_raw_json_compliance_rate_over_scheduled"] = compliant / n if n else None
    report["v2_analysis_scope"] = "Versioned structured extraction and verified full-vector default aliases; surrounding prose remains ungraded; never used to rescore v1"
    return report


write_summary = base.write_summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--csv", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = summarize_study(args.cohort, args.output_root)
        write_summary(report, args.json, args.csv)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps({"scheduled_attempts": report["scheduled_attempts"],
                      "recorded_attempts": report["recorded_attempts"],
                      "answer_extraction_policy": report["answer_extraction_policy"]}))
    return 0


if __name__ == "__main__":
    main()
