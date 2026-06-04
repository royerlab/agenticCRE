#!/usr/bin/env python
"""Run one AgenticCREAgent code-review design prompt.

This is an evaluation harness for end-to-end role-based AgenticCRE runs.
It launches a non-interactive AgenticCREAgent session, preserves all logs under
``logs/code_review_three_runs/<case>/``, runs the built-in reasoning review, and
writes a compact machine-readable summary for downstream synthesis.

Example:
    module load anaconda
    module load data.science
    conda activate gReLu
    export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:${LD_LIBRARY_PATH:-}"
    export PYTHONPATH="$(git rev-parse --show-toplevel)/src:${PYTHONPATH:-}"
    unset CLAUDECODE
    python scripts/e2e-tests/run_agent_code_review_prompt.py --case zebrafish
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import traceback
from pathlib import Path
from typing import Any

# Ensure this worktree shadows the gReLu env's editable install.
_REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO_ROOT / "src"))

RUN_ROOT = _REPO_ROOT / "logs" / "code_review_three_runs"

BASE_CASES: dict[str, dict[str, str]] = {
    "zebrafish": {
        "organism": "zebrafish",
        "goal": "Design a synthetic enhancer for zebrafish MHB at 16 hpf",
        "target_detail": (
            "Target the zebrafish midbrain-hindbrain boundary (MHB) at 16 hpf. "
            "Resolve the exact Decima/DanioDecima cell-type label with the model/atlas tools; "
            "if the label differs from 'MHB', document the alias you used."
        ),
        "model_guidance": (
            "Use the zebrafish Decima/DanioDecima route for prediction and optimization. "
            "Use the default EBFP cargo/insertion-site behavior unless a tool requires otherwise."
        ),
    },
    "human": {
        "organism": "human",
        "goal": "Design a synthetic enhancer for human hepatocytes in adult",
        "target_detail": (
            "Target adult human hepatocytes / liver parenchymal hepatocytes. "
            "Use Census to resolve nomenclature and marker genes."
        ),
        "model_guidance": (
            "Use mammalian_* wrappers. For optimization, prefer a 200 bp gReLU model when a "
            "reasonable hepatocyte/HepG2 liver proxy is available (e.g. mpra-gosai); otherwise "
            "use Borzoi human and explicitly state the 524 kb flank/random-context caveat. "
            "Do not silently treat a cancer cell-line proxy as primary adult hepatocyte."
        ),
    },
    "mouse": {
        "organism": "mouse",
        "goal": "Design a synthetic enhancer for mouse spinal cord in adult",
        "target_detail": (
            "Target adult mouse spinal cord. If the model requires a cell subtype, choose the "
            "best-supported spinal cord/CNS neuronal or glial target from Census/model metadata "
            "and document the assumption."
        ),
        "model_guidance": (
            "Use mammalian_* wrappers. Mouse v1 optimization supports Borzoi only; state the "
            "Borzoi 524 kb flank/random-context caveat and do not pretend mouse Decima/CATlas/MPRA-Gosai exist."
        ),
    },
}


def _evaluation_goal(case: str, ism_iters: int) -> str:
    c = BASE_CASES[case]
    return f"""{c['goal']}

=== EVALUATION / CODE-REVIEW RUN BOUNDARY ===

Run the complete AgenticCRE role-based design workflow, but keep it resource-bounded
so that three organism examples can run in parallel for code review.

Biological target:
- {c['target_detail']}

Model/tool judgment:
- {c['model_guidance']}

Non-interactive instructions:
- Do NOT call AskUserQuestion. Proceed with your best justified interpretation.
- Document assumptions and substitutions in the appropriate report notes and in the final answer.
- Use objective `log_gap` unless a tool rejects it; if you change objective, explain why.
- Run exactly ONE de novo/random-seed ISM optimization for this code-review run.
- Set max_iterations={ism_iters} for the optimizer (not the usual 100) and explain that this is a bounded code-review run, not a wet-lab-ready production optimization.
- Use element_length=200 unless the selected model requires a longer context; if using Borzoi, preserve/report the mutable 200 bp element and the full-context caveat.
- Write all per-role reports as usual and provide a final master report including: designed sequence(s), score(s), recommendation, caveats, and reasoning summary.
"""


def _read_json(path: Path) -> Any | None:
    try:
        return json.loads(path.read_text())
    except Exception:
        return None


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    for line in path.read_text(errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except Exception:
            rows.append({"_parse_error": line[:500]})
    return rows


def _dna_preview(seq: str | None, head: int = 24, tail: int = 24) -> str | None:
    if not seq:
        return None
    if len(seq) <= head + tail + 5:
        return seq
    return f"{seq[:head]}...{seq[-tail:]}"


def _first_dna_strings(text: str, min_len: int = 100, limit: int = 3) -> list[str]:
    if not text:
        return []
    matches = re.findall(r"[ACGT]{%d,}" % min_len, text.upper())
    out: list[str] = []
    seen: set[str] = set()
    for m in matches:
        if m not in seen:
            seen.add(m)
            out.append(m)
        if len(out) >= limit:
            break
    return out


def _extract_designs(master: dict[str, Any] | None, session_dir: Path) -> list[dict[str, Any]]:
    designs: list[dict[str, Any]] = []
    ml = (master or {}).get("ml") if isinstance(master, dict) else None
    if isinstance(ml, dict):
        for i, d in enumerate(ml.get("ism_designs") or []):
            if not isinstance(d, dict):
                continue
            seq = (
                d.get("final_sequence")
                or d.get("best_sequence")
                or d.get("sequence")
                or d.get("designed_sequence")
            )
            score = (
                d.get("final_score")
                if d.get("final_score") is not None
                else d.get("best_score")
            )
            designs.append({
                "source": "ml.ism_designs",
                "index": i,
                "sequence": seq,
                "sequence_length": len(seq) if isinstance(seq, str) else None,
                "sequence_preview": _dna_preview(seq if isinstance(seq, str) else None),
                "score": score,
                "trajectory_csv": d.get("trajectory_csv") or d.get("output_csv"),
                "raw_keys": sorted(d.keys()),
            })

    # If the structured report omitted a sequence, look in master markdown.
    md_path = session_dir / "master_report.md"
    if md_path.exists() and not any(d.get("sequence") for d in designs):
        text = md_path.read_text(errors="replace")
        for i, seq in enumerate(_first_dna_strings(text)):
            designs.append({
                "source": "master_report.md_regex",
                "index": i,
                "sequence": seq,
                "sequence_length": len(seq),
                "sequence_preview": _dna_preview(seq),
                "score": None,
                "trajectory_csv": None,
                "raw_keys": [],
            })
    return designs


def _artifact_presence(session_dir: Path) -> dict[str, bool]:
    names = [
        "metadata.json",
        "tool_calls.jsonl",
        "reasoning_trace.json",
        "observation_log.jsonl",
        "transcript.md",
        "biologist_report.json",
        "ml_prediction_report.json",
        "interpretation_report.json",
        "master_report.json",
        "master_report.md",
        "reasoning_summary.md",
        "reasoning_grading.csv",
        "biologist_reasoning_review.md",
        "ai-ml-scientist_reasoning_review.md",
        "comp-biologist_reasoning_review.md",
    ]
    return {name: (session_dir / name).exists() for name in names}


def _summarize_session(case: str, result: Any | None, session_dir: Path | None, error: str | None) -> dict[str, Any]:
    summary: dict[str, Any] = {
        "case": case,
        "organism": BASE_CASES[case]["organism"],
        "goal": BASE_CASES[case]["goal"],
        "status": getattr(result, "status", None) if result is not None else "error",
        "success": bool(getattr(result, "success", False)) if result is not None else False,
        "error": error,
        "session_dir": str(session_dir) if session_dir else None,
        "result_designed_sequence_length": None,
        "result_designed_sequence_preview": None,
        "result_scores": {},
        "metadata": {},
        "tool_calls": [],
        "artifact_presence": {},
        "review_counts": {},
        "designs": [],
        "missing_reports": [],
        "blocking_issues": [],
        "has_blocking_issues": None,
        "notes": {},
    }

    if result is not None:
        seq = getattr(result, "designed_sequence", None)
        summary["result_designed_sequence_length"] = len(seq) if seq else None
        summary["result_designed_sequence_preview"] = _dna_preview(seq)
        summary["result_scores"] = dict(getattr(result, "scores", {}) or {})
        summary["metadata"] = dict(getattr(result, "metadata", {}) or {})
        calls = getattr(result, "tool_calls", []) or []
        summary["tool_calls"] = [
            {
                "tool_name": c.get("tool_name"),
                "success": c.get("success"),
                "agent_role": c.get("agent_role"),
            }
            for c in calls
            if isinstance(c, dict)
        ]

    if not session_dir or not session_dir.exists():
        return summary

    master = _read_json(session_dir / "master_report.json")
    summary["artifact_presence"] = _artifact_presence(session_dir)
    summary["designs"] = _extract_designs(master, session_dir)

    if isinstance(master, dict):
        audit = master.get("audit_json") or {}
        summary["missing_reports"] = audit.get("missing_reports") or []
        for key in ("biologist", "ml", "interpretation"):
            report = master.get(key)
            if isinstance(report, dict):
                note = report.get("notes")
                if note:
                    summary["notes"][key] = note
        interp = master.get("interpretation") or {}
        if isinstance(interp, dict):
            summary["has_blocking_issues"] = bool(interp.get("has_blocking_issues"))
            summary["blocking_issues"] = interp.get("blocking_issues") or []
        ml = master.get("ml") or {}
        if isinstance(ml, dict):
            summary["model_used"] = ml.get("model_used")
            summary["objective_function"] = ml.get("objective_function")
            summary["n_candidate_predictions"] = len(ml.get("candidate_predictions") or [])
            summary["n_ism_designs"] = len(ml.get("ism_designs") or [])
        bio = master.get("biologist") or {}
        if isinstance(bio, dict):
            summary["celltype"] = bio.get("celltype")
            summary["timepoint"] = bio.get("timepoint")
            summary["n_biologist_candidates"] = len(bio.get("candidates") or [])
            summary["atac_available"] = bio.get("atac_available")

    review_summary = _read_jsonl(session_dir / "reasoning_grading.csv")
    # CSV is not JSONL; leave detailed review parsing to the synthesis script.
    if (session_dir / "reasoning_summary.md").exists():
        text = (session_dir / "reasoning_summary.md").read_text(errors="replace")
        for role in ("biologist", "ai-ml-scientist", "comp-biologist"):
            summary["review_counts"][role] = text.lower().count(role.lower())

    return summary


async def _run(args: argparse.Namespace) -> dict[str, Any]:
    if "CLAUDECODE" in os.environ:
        del os.environ["CLAUDECODE"]
    os.environ.setdefault("AGENTICCRE_CENSUS_VERSION", "2025-11-08")

    case_dir = RUN_ROOT / args.case
    log_dir = case_dir / "sessions"
    slurm_dir = case_dir / "slurm_outputs"
    log_dir.mkdir(parents=True, exist_ok=True)
    slurm_dir.mkdir(parents=True, exist_ok=True)
    os.environ["AGENTICCRE_SLURM_OUTPUT_DIR"] = str(slurm_dir)

    before = {p.name for p in log_dir.glob("session_*") if p.is_dir()}
    goal = _evaluation_goal(args.case, args.ism_iters)

    print("=" * 80)
    print(f"AgenticCRE code-review prompt: {args.case}")
    print("=" * 80)
    print(f"Repo:       {_REPO_ROOT}")
    print(f"Log dir:    {log_dir}")
    print(f"SLURM dir:  {slurm_dir}")
    print(f"Model:      {args.model}")
    print(f"Max turns:  {args.max_turns}")
    print(f"ISM iters:  {args.ism_iters}")
    print(f"Goal:       {BASE_CASES[args.case]['goal']}")
    print("-" * 80)

    from agenticcre.agent import AgenticCREAgent

    result = None
    error = None
    try:
        result = await AgenticCREAgent.run(
            goal=goal,
            organism=BASE_CASES[args.case]["organism"],
            model=args.model,
            max_turns=args.max_turns,
            log_dir=str(log_dir),
            verbose=args.verbose,
            clarify_at_start=False,
            confirm_design_plan=False,
        )
    except Exception as exc:  # noqa: BLE001 - evaluation harness must capture failures.
        error = f"{type(exc).__name__}: {exc}"
        traceback.print_exc()

    after_paths = sorted([p for p in log_dir.glob("session_*") if p.is_dir()])
    new_paths = [p for p in after_paths if p.name not in before]
    session_dir = new_paths[-1] if new_paths else (after_paths[-1] if after_paths else None)

    # Force/retry review artifact generation. FileLoggingHooks does this best-effort,
    # but explicit invocation makes failures visible in this harness.
    if session_dir is not None and session_dir.exists():
        try:
            from agenticcre.cli.review import review_session

            review_session(session_dir, fmt="both")
        except Exception as exc:  # noqa: BLE001
            review_error = f"review_session failed: {type(exc).__name__}: {exc}"
            print(f"[WARN] {review_error}", file=sys.stderr)
            error = f"{error}; {review_error}" if error else review_error

    summary = _summarize_session(args.case, result, session_dir, error)
    case_dir.mkdir(parents=True, exist_ok=True)
    summary_path = case_dir / "run_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, default=str))
    print("\n" + "=" * 80)
    print(f"SUMMARY WRITTEN: {summary_path}")
    print(json.dumps({
        "case": summary.get("case"),
        "status": summary.get("status"),
        "success": summary.get("success"),
        "session_dir": summary.get("session_dir"),
        "model_used": summary.get("model_used"),
        "objective_function": summary.get("objective_function"),
        "n_designs": len(summary.get("designs") or []),
        "missing_reports": summary.get("missing_reports"),
        "error": summary.get("error"),
    }, indent=2))
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", choices=sorted(BASE_CASES), required=True)
    parser.add_argument("--model", default="claude-opus-4-7")
    parser.add_argument("--max-turns", type=int, default=100)
    parser.add_argument("--ism-iters", type=int, default=25)
    parser.add_argument("--verbose", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument(
        "--fail-on-error",
        action="store_true",
        help="Exit non-zero if the AgenticCRE run raised; default is to keep going for review synthesis.",
    )
    args = parser.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set", file=sys.stderr)
        return 2

    summary = asyncio.run(_run(args))
    if args.fail_on_error and summary.get("error"):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
