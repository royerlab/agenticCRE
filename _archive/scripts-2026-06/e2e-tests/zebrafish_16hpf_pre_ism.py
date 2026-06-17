#!/usr/bin/env python
"""
Zebrafish 16hpf pre-ISM dry-run for AgenticCREAgent.

Runs the agent end-to-end on the prompt:
    "Design a synthetic enhancer for zebrafish at 16hpf"

but stops BEFORE any optimization tool (decima_optimize, multi_init_optimize,
similarity_optimize, etc.) is called. The agent goes through:

  - planning,
  - cell-type discovery (decima_list_celltypes),
  - target/background filtering (decima_filter_tasks),
  - one baseline prediction (decima_predict on a random/seed sequence),

then writes a plan summary and exits. All reasoning steps + tool calls are
captured to:

    logs/agent_sessions/session_<timestamp>_<id>/
        ├── metadata.json
        ├── tool_calls.jsonl
        ├── reasoning_trace.json
        ├── transcript.md
        ├── methods_summary.md
        └── result_summary.txt

Run from the repo root:

    unset CLAUDECODE
    export ANTHROPIC_API_KEY=...
    python scripts/e2e-tests/zebrafish_16hpf_pre_ism.py
"""

import asyncio
import os
import sys
from pathlib import Path

if "CLAUDECODE" in os.environ:
    print("[setup] Clearing inherited CLAUDECODE")
    del os.environ["CLAUDECODE"]

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_REPO_ROOT / "src"))

LOG_DIR = str(_REPO_ROOT / "logs" / "agent_sessions")

GOAL = """\
Design a synthetic enhancer for zebrafish at 16hpf.

This is a DRY RUN — your job is to produce a complete design *plan*, not to run
the optimization itself. Follow these steps in order and STOP at the end of
step 5. Do NOT call any optimization tool (decima_optimize,
multi_init_optimize, similarity_optimize, coda_optimize, ledidi_edit,
ledidi_optimize, decima_optimize_seeds, etc.).

1. Briefly state the design problem in your own words and outline your
   intended workflow.

2. Call decima_list_celltypes(timepoint="16hpf") to see what cell types are
   available at this stage. Pick a representative target cell type for the
   demonstration (e.g., midbrain-hindbrain boundary, adaxial cell, or
   notochord — your choice, justify it briefly).

3. Call decima_filter_tasks with your chosen target_celltype and
   timepoint="16hpf" to confirm the target/background task indices.

4. Generate a random 200bp DNA sequence (just inline in your reasoning, no
   tool needed) and call decima_predict on it to establish a baseline
   activity profile. Note the initial target vs. background scores.

5. Output a structured design plan that names:
   - the chosen target cell type and why,
   - the optimization strategy you would use next (objective_mode, max_iterations,
     number of seeds),
   - the validation steps you would run after ISM (motif scan, decima_predict on
     final sequence, off-target check),
   - then explicitly state: "STOPPING — pre-ISM dry-run complete."

Do not actually run the optimization. Stopping here is the goal.
"""


async def main() -> int:
    print("\n" + "=" * 70)
    print("Zebrafish 16hpf — Pre-ISM Dry Run")
    print("=" * 70)
    print(f"Log dir: {LOG_DIR}")
    print(f"Node:    {os.environ.get('SLURMD_NODENAME', 'login (no SLURMD_NODENAME)')}")

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set — aborting", file=sys.stderr)
        return 1

    print(f"\nGoal (first 200 chars):\n  {GOAL[:200].strip()}...")
    print()

    from agenticcre.agent import AgenticCREAgent

    result = await AgenticCREAgent.run(
        goal=GOAL,
        organism="zebrafish",
        model="claude-sonnet-4-5",
        max_turns=20,
        log_dir=LOG_DIR,
        verbose=True,
    )

    print("\n" + "=" * 70)
    print("DRY RUN COMPLETE")
    print("=" * 70)
    print(f"Status:     {result.status}")
    print(f"Tool calls: {len(result.tool_calls)}")
    for i, call in enumerate(result.tool_calls, 1):
        print(f"  {i}. {call.get('tool_name')}")
    if result.metadata.get("total_cost_usd") is not None:
        print(f"Cost:       ${result.metadata['total_cost_usd']:.4f}")
    if result.metadata.get("num_turns") is not None:
        print(f"Turns used: {result.metadata['num_turns']}")

    session_dirs = sorted(Path(LOG_DIR).glob("session_*"))
    if session_dirs:
        latest = session_dirs[-1]
        print(f"\nSession logs at: {latest}")
        for f in sorted(latest.iterdir()):
            print(f"  {f.name} ({f.stat().st_size} bytes)")

    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
