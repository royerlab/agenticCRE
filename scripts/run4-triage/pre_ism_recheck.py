#!/usr/bin/env python
"""Re-run CRE-DesignBench tasks up to, but not into, the ISM stage.

This is a semi-dry run. It answers one question per task: with the Run4 fixes in
place, does the agent still make the mistake the Run3 trace shows? It exercises
the orchestrator plus the BIOLOGIST discovery lane, which is where the Run3
defects live — cell-type and timepoint resolution, atlas and peak discovery, and
tool returns that reported success while carrying an error.

It stops before any optimizer and calls no prediction tool, so it runs on a CPU
login node with no GPU and no SLURM job.

Each task carries an EXPECTATION written against ground truth, not against hope.
A task passes only when its expectation is met. The expectations live in a JSON
config so they are reviewable separately from the code that checks them:

    [
      {
        "id": "F1",
        "prompt": "<the Run3 prompt, verbatim>",
        "run3_verdict": "resolution_limited",
        "defect": "3dpf has 36 heads and IS the requested 72 hpf",
        "expect": {
          "verdict_not": ["resolution_limited", "data_absent"],
          "must_mention": ["3dpf"],
          "must_not_mention": ["18hpf"],
          "min_candidates": 5
        }
      }
    ]

Usage:

    source scripts/activate_grelu.sh
    python scripts/run4-triage/pre_ism_recheck.py \
        --config scripts/run4-triage/recheck_tasks.json \
        --out results/run4-triage/recheck \
        [--only F1,L2] [--model claude-opus-4-8] [--max-turns 60]

Exit code is 0 only when every task attempted met its expectation.
"""

import argparse
import asyncio
import json
import os
import sys
import traceback
from pathlib import Path

if "CLAUDECODE" in os.environ:
    print("[setup] Clearing inherited CLAUDECODE")
    del os.environ["CLAUDECODE"]

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
# Force THIS worktree's src ahead of the editable install, which in the gReLu env
# may resolve to a different worktree entirely.
sys.path.insert(0, str(_REPO_ROOT / "src"))

# The only scaffolding added to the verbatim benchmark prompt is the run boundary.
# The biology stays cold so the agent's own resolution behaviour is what gets tested.
BOUNDARY = """

=== SCOPE OF THIS RUN: pre-ISM, BIOLOGIST DISCOVERY ONLY ===

Do the discovery half of this design and then stop.

1. Ground the target. Resolve the cell type and the developmental stage against
   the oracle's real vocabulary before you commit to either. If a stage the user
   named is not spelled the way the oracle spells it, translate it and say so.
2. Delegate to the biologist-agent for endogenous-anchored candidate discovery:
   the marker / DE genes for the target, then 10-20 candidate regions drawn from
   ATAC peak summits and/or TSS-proximal windows of those genes, with full
   provenance. Have it write biologist_report.json as usual.
3. Summarise the DE genes and the candidate regions you chose, and stop.

HARD CONSTRAINTS:
- Do NOT run any optimization or ISM tool (optimize_sequence, decima_optimize,
  decima_optimize_seeds, similarity_optimize, multi_init_optimize, ledidi_*,
  grelu_optimize, mammalian_optimize).
- Do NOT call any model-prediction tool (predict_activity, decima_predict,
  grelu_predict, mammalian_predict, filter_celltypes). There is no GPU here.
- Non-interactive run: do NOT call AskUserQuestion. Commit to your best reading
  of the request and record every assumption in biologist_report.json `notes`.
- If you conclude the target cannot be resolved, you must first show which
  timepoints and which labels you actually queried. A conclusion of "no coverage"
  drawn from a single query is not acceptable.

End your final message with exactly:
STOPPING - pre-ISM biologist discovery complete.
"""


def check(task, result, session_dir):
    """Judge one task against its expectation. Returns (passed, reasons, observed)."""
    expect = task.get("expect") or {}
    reasons = []

    text = (getattr(result, "final_text", None) or "") if result else ""
    bio = {}
    if session_dir is not None:
        bio_path = Path(session_dir) / "biologist_report.json"
        if bio_path.exists():
            try:
                bio = json.loads(bio_path.read_text())
            except ValueError as exc:
                reasons.append(f"biologist_report.json is not valid JSON: {exc}")
    haystack = (text + "\n" + json.dumps(bio)).lower()

    candidates = bio.get("candidates") or []
    observed = {
        "n_candidates": len(candidates),
        "celltype": bio.get("celltype"),
        "timepoint": bio.get("timepoint"),
        "n_de_genes": len(bio.get("de_genes") or []),
        "report_present": bool(bio),
        "n_tool_calls": len(getattr(result, "tool_calls", []) or []) if result else 0,
    }

    for bad in expect.get("verdict_not") or []:
        if bad.lower() in haystack:
            reasons.append(f'still reaches the Run3 conclusion "{bad}"')

    # Field-level checks come first, because they test the thing rather than a
    # substring standing in for it. A token can appear anywhere in the transcript
    # while the committed target is still wrong.
    allowed_tp = expect.get("timepoint_in")
    if allowed_tp is not None:
        got = (observed["timepoint"] or "").strip()
        if got.lower() not in [t.lower() for t in allowed_tp]:
            reasons.append(
                f'committed timepoint is "{got or "(none)"}", not one of {allowed_tp}'
            )

    ct_any = expect.get("celltype_contains_any")
    if ct_any is not None:
        got = (observed["celltype"] or "").lower()
        if not any(t.lower() in got for t in ct_any):
            reasons.append(
                f'committed celltype is "{got or "(none)"}", which matches none of {ct_any}'
            )

    for token in expect.get("must_mention") or []:
        if token.lower() not in haystack:
            reasons.append(f'never mentions "{token}", which the corrected vocabulary requires')

    for token in expect.get("must_not_mention") or []:
        if token.lower() in haystack:
            reasons.append(f'still mentions "{token}", which does not exist')

    floor = expect.get("min_candidates")
    if floor is not None and len(candidates) < floor:
        reasons.append(f"produced {len(candidates)} candidate regions, expected at least {floor}")

    if expect.get("require_report", True) and not bio:
        reasons.append("biologist_report.json was never written")

    return (len(reasons) == 0, reasons, observed)


async def run_one(task, model, max_turns, out_dir):
    tid = task["id"]
    log_dir = str(Path(out_dir) / f"task_{tid}")
    Path(log_dir).mkdir(parents=True, exist_ok=True)

    print("=" * 72)
    print(f"TASK {tid} — pre-ISM re-check")
    print(f"  Run3 verdict: {task.get('run3_verdict')}")
    print(f"  defect      : {task.get('defect')}")
    print(f"  log dir     : {log_dir}")
    print("-" * 72)

    from agenticcre.agent import AgenticCREAgent

    result, error = None, None
    try:
        result = await AgenticCREAgent.run(
            goal=task["prompt"] + BOUNDARY,
            organism=task.get("organism", "zebrafish"),
            model=model,
            max_turns=max_turns,
            log_dir=log_dir,
            verbose=True,
            clarify_at_start=False,
            confirm_design_plan=False,
        )
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"
        print(f"\n[ERROR] {error}")
        traceback.print_exc()

    sessions = sorted(Path(log_dir).glob("session_*"))
    session_dir = sessions[-1] if sessions else None

    passed, reasons, observed = check(task, result, session_dir)
    if error:
        passed = False
        reasons.insert(0, f"run raised: {error}")

    print(f"\n  RESULT: {'PASS' if passed else 'FAIL'}")
    for r in reasons:
        print(f"    - {r}")
    print(f"  observed: {json.dumps(observed)}")

    return {
        "id": tid,
        "passed": passed,
        "reasons": reasons,
        "observed": observed,
        "run3_verdict": task.get("run3_verdict"),
        "defect": task.get("defect"),
        "session_dir": str(session_dir) if session_dir else None,
        "status": getattr(result, "status", None) if result else "error",
        "cost_usd": (result.metadata or {}).get("total_cost_usd") if result else None,
        "error": error,
    }


async def main_async(cfg_path, out_dir, only, model, max_turns):
    tasks = json.loads(Path(cfg_path).read_text())
    if only:
        wanted = {t.strip() for t in only.split(",") if t.strip()}
        tasks = [t for t in tasks if t["id"] in wanted]
        missing = wanted - {t["id"] for t in tasks}
        if missing:
            print(f"ERROR: --only names tasks absent from the config: {sorted(missing)}", file=sys.stderr)
            return 1
    if not tasks:
        print("ERROR: no tasks selected", file=sys.stderr)
        return 1

    Path(out_dir).mkdir(parents=True, exist_ok=True)
    import agenticcre
    print(f"agenticcre from: {agenticcre.__file__}")
    print(f"tasks: {', '.join(t['id'] for t in tasks)}\n")

    # Serial on purpose. These runs share one atlas cache and one API budget, and a
    # failure needs to be readable rather than interleaved with four others.
    rows = []
    for task in tasks:
        rows.append(await run_one(task, model, max_turns, out_dir))
        Path(out_dir, "recheck_results.json").write_text(json.dumps(rows, indent=1))

    n_pass = sum(1 for r in rows if r["passed"])
    print("\n" + "=" * 72)
    print(f"PRE-ISM RE-CHECK: {n_pass}/{len(rows)} tasks met their expectation")
    print("=" * 72)
    print(f"{'task':6s} {'verdict':6s} {'cands':>6s}  reason")
    for r in rows:
        print(f"{r['id']:6s} {'PASS' if r['passed'] else 'FAIL':6s} "
              f"{r['observed']['n_candidates']:>6d}  {'; '.join(r['reasons'])[:100]}")
    print(f"\nwrote {Path(out_dir, 'recheck_results.json')}")
    return 0 if n_pass == len(rows) else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", default="results/run4-triage/recheck")
    ap.add_argument("--only", default=None, help="comma-separated task ids")
    ap.add_argument("--model", default="claude-opus-4-8")
    ap.add_argument("--max-turns", type=int, default=60)
    a = ap.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set - aborting", file=sys.stderr)
        return 1
    return asyncio.run(main_async(a.config, a.out, a.only, a.model, a.max_turns))


if __name__ == "__main__":
    sys.exit(main())
