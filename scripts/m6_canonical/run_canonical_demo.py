"""M6 — Canonical zebrafish E2E demo driver.

Runs ``AgenticCREAgent`` on a free-text MHB-enhancer prompt, captures
the full artifact bundle, and prints the reasoning trace as it unfolds.

Per the v1 success metric: launch a SLURM GPU job and monitor the
reasoning trace end-to-end, all the way right before the ISM. We
explicitly cap ``max_turns`` at a level that lets the agent reach
``decima_optimize`` but does not require the optimization to fully
complete (so the demo finishes in reasonable wall-time even if the agent
chooses many preliminary tools).

Usage:
    python -m scripts.m6_canonical.run_canonical_demo \\
        --output-dir /hpc/scratch/.../agenticcre/m6/run_<TIMESTAMP> \\
        --prompt "Design a midbrain-hindbrain-boundary enhancer at 16hpf with 3 seeds" \\
        --max-turns 20 \\
        --model claude-sonnet-4-5

Outputs (in --output-dir):
    metadata.json
    observation_log.jsonl       (live, populates per tool call)
    tool_calls.jsonl
    reasoning_trace.json
    transcript.md
    methods_summary.md
    qc_report.json              (if compute_qc_score is called)
    design_report.md            (if report_subagent is called)
    verification_report.md      (if verification_subagent is called)
    result_summary.txt
    trajectory*.csv             (if decima_optimize completes)
    final_design.fasta          (if optimization yields a sequence)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import traceback
from datetime import datetime
from pathlib import Path

from agenticcre.agent import AgenticCREAgent


DEFAULT_PROMPT = (
    "Design a midbrain-hindbrain-boundary (MHB) enhancer for zebrafish "
    "at 16 hours post fertilization. Target ~200bp. Use whichever objective "
    "and seed strategy you judge most appropriate, citing the domain context "
    "for your reasoning. After optimization, validate with motif scanning + "
    "Polygraph OOD + the QC framework, then call report_subagent and "
    "verification_subagent on the session directory."
)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--output-dir", required=True,
                   help="Where to write all artifacts. Will be created.")
    p.add_argument("--prompt", default=DEFAULT_PROMPT)
    p.add_argument("--organism", default="zebrafish")
    p.add_argument("--model", default="claude-sonnet-4-5")
    p.add_argument("--max-turns", type=int, default=20,
                   help="SDK max_turns. The default allows the agent to "
                        "reach decima_optimize without forcing a full ISM.")
    p.add_argument("--no-confirm", action="store_true", default=False,
                   help="Suppress the DESIGN_PLAN_CONFIRMATION gate. "
                        "Required in query() one-shot mode (e.g. SLURM "
                        "batch) because AskUserQuestion returns empty "
                        "and the agent stops before launching ISM.")
    p.add_argument("--no-clarify", action="store_true", default=False,
                   help="Suppress the CLARIFICATION_AT_START 4-question "
                        "gate (D-6). Same query()-mode rationale as "
                        "--no-confirm: AskUserQuestion returns empty in "
                        "batch context, so leaving the gate on stops the "
                        "agent before delegation.")
    p.add_argument("--verbose", action="store_true", default=True)
    return p.parse_args()


async def run(args: argparse.Namespace) -> int:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Print banner
    print("=" * 72, flush=True)
    print("M6 — Canonical zebrafish E2E demo", flush=True)
    print("=" * 72, flush=True)
    print(f"Output dir : {output_dir}", flush=True)
    print(f"Prompt     : {args.prompt[:120]}{'...' if len(args.prompt) > 120 else ''}",
          flush=True)
    print(f"Organism   : {args.organism}", flush=True)
    print(f"Model      : {args.model}", flush=True)
    print(f"Max turns  : {args.max_turns}", flush=True)
    print(f"Confirm gate: {'on' if not args.no_confirm else 'OFF (--no-confirm)'}",
          flush=True)
    print(f"Clarify gate: {'on' if not args.no_clarify else 'OFF (--no-clarify)'}",
          flush=True)
    print(f"Started at : {datetime.now().isoformat()}", flush=True)
    print("=" * 72, flush=True)
    print(flush=True)

    # Run the agent
    try:
        result = await AgenticCREAgent.run(
            goal=args.prompt,
            organism=args.organism,
            model=args.model,
            verbose=args.verbose,
            log_dir=str(output_dir),
            max_turns=args.max_turns,
            confirm_design_plan=not args.no_confirm,
            clarify_at_start=not args.no_clarify,
        )
    except Exception as e:
        print(f"\n!!! Agent run raised: {type(e).__name__}: {e}", file=sys.stderr,
              flush=True)
        traceback.print_exc()
        return 2

    # Final summary
    print(flush=True)
    print("=" * 72, flush=True)
    print("Run complete", flush=True)
    print("=" * 72, flush=True)
    print(f"Status            : {result.status}", flush=True)
    print(f"Success           : {result.success}", flush=True)
    print(f"Designed sequence : "
          f"{(result.designed_sequence[:50] + '...') if result.designed_sequence else 'None'}",
          flush=True)
    print(f"Tool calls        : {len(result.tool_calls)}", flush=True)
    print(f"Scores            : {json.dumps(result.scores, default=str)}", flush=True)
    print(f"Output dir        : {output_dir}", flush=True)

    # Find the live session_* dir created by FileLoggingHooks
    session_dirs = sorted(output_dir.glob("session_*"))
    if session_dirs:
        session = session_dirs[-1]
        print(f"Session dir       : {session}", flush=True)
        for f in ("observation_log.jsonl", "tool_calls.jsonl",
                  "qc_report.json", "design_report.md",
                  "verification_report.md"):
            p = session / f
            present = "yes" if p.exists() and p.stat().st_size > 0 else "no"
            size = p.stat().st_size if p.exists() else 0
            print(f"  {f:<28}  present={present:<3}  size={size}", flush=True)

        # Print observation log summary so we can see reasoning end-to-end
        obs_path = session / "observation_log.jsonl"
        if obs_path.exists():
            print(flush=True)
            print("--- observation log (one line per tool call) ---", flush=True)
            for line in obs_path.read_text().splitlines():
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                step = rec.get("step", "?")
                tool = rec.get("tool", "unknown")
                tier = rec.get("risk_tier", "?")
                ok = "OK" if rec.get("success") else "ER"
                dur = rec.get("duration_s")
                dur_s = f"{dur:.1f}s" if isinstance(dur, (int, float)) else "?"
                reasoning = (rec.get("reasoning") or "").replace("\n", " ")[:140]
                print(f"  step {step:>2} [{tier:<6}] {tool:<32} {ok} {dur_s:>7}",
                      flush=True)
                if reasoning:
                    print(f"           reasoning: {reasoning}", flush=True)

    return 0 if result.success else 1


def main() -> int:
    args = parse_args()
    return asyncio.run(run(args))


if __name__ == "__main__":
    sys.exit(main())
