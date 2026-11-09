"""Maintained v2 analysis CLI with an explicit Python-independent depth boundary.

Use new output paths. Archived primary summaries and frozen source files remain
unchanged; compatibility metadata identifies this separate analysis entrypoint.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent


def _module(name):
    spec = importlib.util.spec_from_file_location("_compat_analysis_" + name, HERE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


frozen = _module("summarize_bounded_v2")
scorer = _module("score_bounded_v2_compat")
base = frozen.base
frozen.scorer = scorer
base.scorer = scorer
# Keep original scorer identity fields referring to the actual frozen sources;
# the adapter identity is separately and explicitly recorded below.
write_summary = frozen.write_summary


def compatibility_metadata():
    metadata = scorer.compatibility_metadata()
    metadata["summary_adapter_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    metadata["frozen_summary_sha256"] = hashlib.sha256((HERE / "summarize_bounded_v2.py").read_bytes()).hexdigest()
    return metadata


def summarize_study(cohort_directory, output_root):
    report = frozen.summarize_study(cohort_directory, output_root)
    report["compatibility_boundary"] = compatibility_metadata()
    report["analysis_entrypoint"] = "summarize_bounded_v2_compat.py; maintained compatibility analysis, not archived primary output"
    return report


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
                      "compatibility_policy": scorer.COMPATIBILITY_POLICY}))
    return 0


if __name__ == "__main__":
    main()
