"""Maintained POST-HOC sensitivity adapter with an explicit depth-64 boundary.

Accepts the frozen original primary summary and verifies its original source,
cohort and result hashes with the unchanged sensitivity implementation. Only
answer boundary handling changes; output is explicitly separate from primary
and archived post-hoc results. No recursive deep object survives extraction.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
PARSER_REVISION = "posthoc-single-balanced-json-object-depth64-compat-v1"


def _module(name):
    spec = importlib.util.spec_from_file_location("_compat_sensitivity_" + name, HERE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


frozen = _module("sensitivity_bounded_v2")
scorer = _module("score_bounded_v2_compat")
maintained_analysis = _module("summarize_bounded_v2_compat")
_frozen_extract = frozen.extract_answer


def extract_answer(text):
    if type(text) is str:
        try:
            scorer.check_text_depth(text)
        except ValueError as exc:
            return {"revision": PARSER_REVISION, "status": "invalid", "answer": None,
                    "span": None, "errors": [str(exc)], "surrounding_prose": None,
                    "prose_review": "needs_review"}
    result = _frozen_extract(text)
    if result["answer"] is not None:
        try:
            scorer.check_object_depth(result["answer"])
        except ValueError as exc:
            result.update(status="invalid", answer=None, span=None, errors=[str(exc)], surrounding_prose=None)
    result["revision"] = PARSER_REVISION
    return result


frozen.extract_answer = extract_answer
frozen.scorer = scorer
# Private runtime globals only; original primary source hashes remain mandatory.
frozen.PARSER_REVISION = PARSER_REVISION
write = frozen.write


def sensitivity(primary_summary_path):
    primary, validated_primary_sha256 = frozen.base._read(Path(primary_summary_path))
    if "compatibility_boundary" in primary:
        expected_entrypoint = "summarize_bounded_v2_compat.py; maintained compatibility analysis, not archived primary output"
        if (scorer._key(primary["compatibility_boundary"]) != scorer._key(maintained_analysis.compatibility_metadata())
                or primary.get("analysis_entrypoint") != expected_entrypoint):
            raise ValueError("Maintained primary compatibility provenance mismatch")
        primary_kind = "maintained_v2_compatibility_summary"
    elif "analysis_entrypoint" in primary:
        raise ValueError("Unknown primary analysis entrypoint without compatibility provenance")
    else:
        primary_kind = "frozen_original_v2_primary"
    report, compact, manifest = frozen.sensitivity(primary_summary_path)
    if report["primary_summary_sha256"] != validated_primary_sha256:
        raise ValueError("Primary summary changed after compatibility provenance validation")
    metadata = scorer.compatibility_metadata()
    metadata["sensitivity_adapter_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    metadata["frozen_sensitivity_sha256"] = hashlib.sha256((HERE / "sensitivity_bounded_v2.py").read_bytes()).hexdigest()
    for value in (report, compact, manifest):
        value["compatibility_boundary"] = dict(metadata)
        value["analysis_entrypoint"] = "sensitivity_bounded_v2_compat.py; maintained post-hoc compatibility analysis"
        value["primary_analysis_kind"] = primary_kind
    report["parser_policy"] = __doc__ + "\nFrozen policy:\n" + frozen.__doc__
    return report, compact, manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--primary-summary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    report, compact, manifest = sensitivity(args.primary_summary)
    print(json.dumps({"output": write(report, compact, manifest, args.output),
                      "analysis_label": report["analysis_label"],
                      "compatibility_policy": scorer.COMPATIBILITY_POLICY,
                      "scheduled_attempts": report["scheduled_attempts"]}))
    return 0


if __name__ == "__main__":
    main()
