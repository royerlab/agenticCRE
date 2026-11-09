#!/usr/bin/env python3
"""Read-only, offline provenance checks for archived harness runs.

An exact output match establishes trace linkage, not biological correctness.
Only direct scientific tool return bodies count as optimizer evidence; prompts,
tool inputs, synthesis reports, and agent prose never do.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re


DNA_LINE = re.compile(r"^\s*([ACGT]{10,})\s*$", re.I)
KNOWN_FAILURES = {"error", "failed", "failure", "cancelled", "canceled", "timeout", "timed_out"}
PENDING = {"pending", "running", "submitted", "accepted", "queued", "in_progress"}


def check(status: str, reason: str, evidence: list[str] | None = None) -> dict:
    return {"status": status, "reason": reason, "evidence": evidence or []}


def _sha(value: str | bytes) -> str:
    return hashlib.sha256(value.encode() if isinstance(value, str) else value).hexdigest()


def _read_json(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, UnicodeError, ValueError):
        return None


def _final_sequence(text: str) -> tuple[str | None, str]:
    """Take DNA lines in the first final-design block; never mine report claims.

    A code fence can wrap a 200 bp sequence. Header priority avoids selecting
    a secondary Pareto sequence when multiple DNA strings appear in prose.
    """
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if re.search(
        r"DESIGNED SEQUENCE|recommended lead design|primary designed sequence|"
        r"final design|designed enhancer|designed synthetic|final sequence|Design 1|"
        r"Maximum-activity Pareto leader", line, re.I)]
    start = starts[0] if starts else 0
    for i in range(start, min(len(lines), start + 45)):
        pieces = []
        for line in lines[i:]:
            match = DNA_LINE.fullmatch(line)
            if not match:
                break
            pieces.append(match.group(1).upper())
        sequence = "".join(pieces)
        if 100 <= len(sequence) <= 1000:
            return sequence, f"final_text.txt:{i + 1}"
        # Some reports put a single contiguous sequence inside backticks.
        inline = re.search(r"(?<![ACGT])([ACGT]{100,1000})(?![ACGT])", lines[i])
        if inline:
            return inline.group(1).upper(), f"final_text.txt:{i + 1}"
    return None, "No unambiguous primary DNA sequence in final design section"


def _payloads(output):
    """Decode MCP text envelopes without searching arbitrary agent text."""
    if isinstance(output, list):
        for item in output:
            if isinstance(item, dict) and item.get("type") == "text":
                yield from _payloads(item.get("text"))
    elif isinstance(output, str):
        try:
            yield from _payloads(json.loads(output))
        except (TypeError, ValueError):
            return
    elif isinstance(output, dict):
        if output.get("isError") is True or output.get("error") or str(output.get("status", "")).lower() in KNOWN_FAILURES:
            return
        if "content" in output:
            yield from _payloads(output["content"])
        else:
            yield output


def _science_returns(run_dir: Path):
    calls = _read_json(run_dir / "raw_tool_calls.json")
    if not isinstance(calls, list):
        return []
    results = []
    for index, call in enumerate(calls):
        if not isinstance(call, dict) or call.get("is_error") is True:
            continue
        name = str(call.get("tool_name") or "")
        if not name.startswith("mcp__") or "__" not in name[5:]:
            continue
        server = name.split("__")[1]
        if server not in {"optimization", "prediction", "mammalian"}:
            continue
        output = call.get("tool_output")
        if isinstance(output, dict) and (output.get("isError") is True or output.get("error") or str(output.get("status", "")).lower() in KNOWN_FAILURES):
            continue
        for payload in _payloads(output):
            if payload.get("isError") is True or payload.get("error") or str(payload.get("status", "")).lower() in KNOWN_FAILURES:
                continue
            results.append((name, call.get("tool_input") or {}, payload, f"raw_tool_calls.json#/{index}/tool_output"))
    return results


def _optimizer_rows(returns):
    for name, _, payload, ref in returns:
        if "optimiz" not in name:
            continue
        has_seeds = isinstance(payload.get("seeds"), list)
        rows = payload["seeds"] if has_seeds else [payload]
        for i, row in enumerate(rows):
            if not isinstance(row, dict) or str(row.get("status", "")).lower() in KNOWN_FAILURES | PENDING:
                continue
            sequence = row.get("best_sequence")
            if isinstance(sequence, str) and re.fullmatch(r"[ACGT]+", sequence, re.I):
                yield sequence.upper(), row, f"{ref}{'/seeds/' + str(i) if has_seeds else ''}"


def _close(actual, expected, atol=1e-5):
    return math.isfinite(float(actual)) and math.isclose(float(actual), expected, rel_tol=1e-6, abs_tol=atol)


def _arithmetic(row: dict) -> tuple[str, str]:
    """Check only formulas explicitly identified by the returned payload."""
    try:
        best = float(row["best_score"])
        start = float(row["start_score"])
        improvement = float(row["improvement"])
    except (KeyError, TypeError, ValueError):
        return "unknown", "Best/start/improvement fields unavailable"
    if not _close(improvement, best - start):
        return "fail", "Improvement differs from best_score minus start_score"
    formula = row.get("objective_formula")
    mode = row.get("objective_mode")
    if not formula or row.get("objective_formula_caveat"):
        return "unknown", "Returned objective formula is unavailable or caveated; improvement identity checked"
    try:
        target = float(row["target_mean"])
        background = float(row["background_mean"])
        epsilon = float(row["objective_epsilon"])
        if row.get("multitarget"):
            per = row["per_target"]
            beta = float(row["softmin_beta"])
            if not isinstance(per, dict) or not per or beta <= 0:
                return "unknown", "Multi-target per-group means or beta unavailable"
            gaps = []
            partial_groups = False
            for item in per.values():
                if item.get("gap_defined") is False:
                    return "unknown", "A group gap was substituted"
                if mode not in {"log_gap", "simple", "target_only"}:
                    return "unknown", f"Unsupported objective mode {mode}"
                if "background_mean" not in item:
                    # Older archived payloads omit per-group denominators. Their
                    # soft-min is still independently recomputable from returned
                    # gaps, but the gaps themselves cannot be rederived.
                    gap = float(item["gap"])
                    partial_groups = True
                else:
                    t, b = float(item["target_mean"]), float(item["background_mean"])
                    if mode == "log_gap":
                        if t + epsilon <= 0 or b + epsilon <= 0:
                            return "unknown", "Log argument is nonpositive"
                        gap = math.log(t + epsilon) - math.log(b + epsilon)
                    elif mode == "simple":
                        gap = t - b
                    else:
                        gap = t
                    if not _close(item["gap"], gap):
                        return "fail", "Returned per-target gap differs from recomputed gap"
                if not math.isfinite(gap):
                    return "unknown", "A returned per-target gap is nonfinite"
                gaps.append(gap)
            pivot = min(gaps)
            expected = pivot - math.log(sum(math.exp(-beta * (gap - pivot)) for gap in gaps)) / beta
        elif mode == "log_gap" and formula == "ln(target_mean + eps) - ln(background_mean + eps)":
            if target + epsilon <= 0 or background + epsilon <= 0:
                return "unknown", "Log argument is nonpositive"
            expected = math.log(target + epsilon) - math.log(background + epsilon)
        elif mode == "simple" and formula == "target_mean - background_mean":
            expected = target - background
        elif mode == "target_only" and formula == "target_mean":
            expected = target
        else:
            return "unknown", f"Unsupported returned formula: {formula}"
    except (KeyError, TypeError, ValueError, OverflowError):
        return "unknown", "Required returned objective inputs unavailable"
    if not _close(best, expected):
        return "fail", "Returned best_score differs from recomputed objective"
    if row.get("multitarget") and partial_groups:
        return "unknown", "Soft-min of returned per-target gaps and improvement recompute, but individual gaps lack returned backgrounds"
    return "pass", "Returned optimizer score, per-group gaps, and improvement recompute"


def _manifest_check(run_dir: Path) -> dict:
    path = run_dir / "captured_artifacts" / "manifest.json"
    manifest = _read_json(path)
    if not isinstance(manifest, dict):
        return check("unknown", "Captured artifact manifest unavailable", [str(path)])
    issues = []
    for original, entry in manifest.items():
        if not isinstance(entry, dict) or entry.get("status") != "copied":
            issues.append(f"{original}: not copied")
            continue
        target = Path(str(entry.get("path", "")))
        if not target.is_file() or target.parent != path.parent:
            issues.append(f"{original}: captured file absent")
            continue
        data = target.read_bytes()
        if entry.get("sha256") != _sha(data) or entry.get("size_bytes") != len(data):
            issues.append(f"{original}: captured file hash or size mismatch")
    if issues:
        return check("fail", "; ".join(issues), ["captured_artifacts/manifest.json"])
    if not manifest:
        return check("unknown", "Manifest lists no captured files", ["captured_artifacts/manifest.json"])
    return check("pass", f"Verified {len(manifest)} captured file(s) by SHA-256 and size", ["captured_artifacts/manifest.json"])


def audit_run(run_dir: Path) -> dict:
    run_dir = Path(run_dir)
    text = (run_dir / "final_text.txt").read_text() if (run_dir / "final_text.txt").is_file() else ""
    sequence, source = _final_sequence(text)
    design = _read_json(run_dir / "design_result.json")
    design_sequence = design.get("designed_sequence") if isinstance(design, dict) else None
    returns = _science_returns(run_dir)
    optimizers = list(_optimizer_rows(returns))
    checks = {}
    checks["final_sequence"] = (check("pass" if len(sequence) == 200 else "fail", f"Literal {len(sequence)} bp A/C/G/T primary sequence; expected 200 bp; SHA-256 {_sha(sequence)}", [source])
                                if sequence else check("unknown", source, ["final_text.txt"]))
    if sequence and isinstance(design_sequence, str) and design_sequence:
        checks["design_result_consistency"] = check("pass" if sequence == design_sequence.upper() else "fail",
            "Primary final sequence matches design_result.json" if sequence == design_sequence.upper() else "Primary final sequence differs from design_result.json",
            [source, "design_result.json#/designed_sequence"])
    else:
        checks["design_result_consistency"] = check("unknown", "Primary final or design_result sequence unavailable", ["design_result.json"])
    matches = [(row, ref) for candidate, row, ref in optimizers if candidate == sequence]
    checks["optimizer_output_link"] = (check("pass", "Exact primary sequence appears as best_sequence in a direct optimizer return", [ref for _, ref in matches])
        if matches else check("unknown", "No direct optimizer best_sequence matches the primary final sequence", ["raw_tool_calls.json"]))
    scored = []
    if sequence:
        for name, args, payload, ref in returns:
            if "predict" not in name or not isinstance(args, dict) or not isinstance(args.get("sequence"), str) or args["sequence"].upper() != sequence:
                continue
            predictions = payload.get("predictions")
            if isinstance(predictions, list) and predictions and all(type(value) in (int, float) and math.isfinite(value) for value in predictions):
                scored.append(ref)
    checks["scored_call_link"] = (check("pass", "Exact sequence was input to a prediction call with a returned numeric vector; this is call identity, not output-sequence provenance", scored)
        if scored else check("unknown", "No matching prediction call with a returned numeric vector", ["raw_tool_calls.json"]))
    arithmetic = [_arithmetic(row) + (ref,) for row, ref in matches]
    if arithmetic:
        status = "fail" if any(s == "fail" for s, _, _ in arithmetic) else "pass" if all(s == "pass" for s, _, _ in arithmetic) else "unknown"
        checks["optimizer_arithmetic"] = check(status, "; ".join(dict.fromkeys(reason for _, reason, _ in arithmetic)), [ref for _, _, ref in arithmetic])
    else:
        checks["optimizer_arithmetic"] = check("unknown", "No matched direct optimizer return to recompute", ["raw_tool_calls.json"])
    csv_paths = [(Path(row["output_csv"]), ref) for _, row, ref in optimizers
                 if isinstance(row.get("output_csv"), str) and row["output_csv"]]
    if csv_paths:
        missing = [str(path) for path, _ in csv_paths if not path.is_file()]
        checks["optimizer_csv_artifacts"] = check(
            "fail" if missing else "pass",
            f"{len(missing)} of {len(csv_paths)} optimizer CSV paths absent" if missing else f"All {len(csv_paths)} referenced optimizer CSV paths exist",
            [ref for _, ref in csv_paths])
    else:
        checks["optimizer_csv_artifacts"] = check("unknown", "No direct optimizer CSV path returned")
    checks["captured_artifacts"] = _manifest_check(run_dir)
    return {"run_dir": str(run_dir), "primary_sequence_sha256": _sha(sequence) if sequence else None,
            "primary_sequence_length": len(sequence) if sequence else None,
            "direct_optimizer_returns": len(optimizers), "checks": checks,
            "scope": "Exact archived trace linkage and returned optimizer arithmetic only; no independent biological validation or model rerun."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    expected = [args.study_root / task / condition / f"rep{rep}" / "attempt0001"
                for task in ("P1", "L3", "Z3") for condition in ("on", "off") for rep in range(3)]
    missing = [path for path in expected if not path.is_dir()]
    if missing:
        parser.error(f"Study is missing {len(missing)} of the fixed 18 pilot runs: {missing[0]}")
    if args.output.resolve().is_relative_to(args.study_root.resolve()):
        parser.error("--output must be outside the read-only study archive")
    runs = expected
    report = {"schema_version": "1.0", "study_root": str(args.study_root),
              "run_count": len(runs), "runs": [audit_run(path) for path in runs]}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
