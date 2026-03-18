#!/usr/bin/env python
"""
MHB enhancer design E2E script.

Runs AgenticCREAgent to design a midbrain-hindbrain boundary (MHB)-specific
enhancer at 16hpf using 100 rounds of ISM from multiple random seeds.

Logs are written to <repo>/logs/agent_sessions/ (shared NFS).

Run via SLURM:
    sbatch scripts/e2e-tests/run_mhb_e2e.sh
"""

import asyncio
import sys
import os
from pathlib import Path

# Clear CLAUDECODE before anything else
if "CLAUDECODE" in os.environ:
    print(f"[setup] Clearing inherited CLAUDECODE")
    del os.environ["CLAUDECODE"]

# Paths
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_REPO_ROOT / "src"))

LOG_DIR = str(_REPO_ROOT / "logs" / "agent_sessions")

GOAL = """\
Design a midbrain-hindbrain boundary (MHB)-specific enhancer at 16hpf using \
iterative optimization. Follow these steps:

1. Call decima_filter_tasks to confirm MHB is available at 16hpf and get its task index.

2. Run ALL THREE seeds in parallel using a single call to decima_optimize_seeds:
   - target_celltype="midbrain-hindbrain boundary"
   - timepoint="16hpf", objective_mode="log_gap"
   - seeds=[
       {"max_iterations": 100},   # primary seed (random start)
       {"max_iterations": 50},    # comparison seed 2 (random start)
       {"max_iterations": 50},    # comparison seed 3 (random start)
     ]
   This submits 3 SLURM GPU jobs simultaneously. Wait for all to finish.

3. From the returned results_ranked_by_score, identify the BEST sequence
   (highest final_score). Note the seed comparison table (initial_score,
   final_score, improvement for each seed).

4. Run motif analysis (find_motifs or jaspar_scan) on the best sequence to
   identify what transcription factor binding sites were created/enriched.

5. Run a final validation prediction (decima_predict) on the best sequence to
   confirm MHB specificity and check off-target expression.

6. Present a comprehensive design report including:
   - Seed comparison table (seed_index, max_iterations, initial_score,
     final_score, improvement) for all 3 seeds
   - Best sequence (full 200bp)
   - Motif summary
   - Validation prediction across all cell types
   - Conclusion: is this sequence suitable for MHB-specific expression?
"""


async def main():
    print("\n" + "=" * 70)
    print("MHB Enhancer Design — AgenticCREAgent E2E")
    print("=" * 70)
    print(f"Log dir: {LOG_DIR}")
    print(f"Node: {os.environ.get('SLURMD_NODENAME', 'unknown')}")
    print()

    # No GPU needed on coordinator — ISM seeds run as child SLURM GPU jobs
    try:
        import torch
        if torch.cuda.is_available():
            print(f"GPU: {torch.cuda.get_device_name(0)} (coordinator has GPU — direct mode)")
        else:
            print("GPU: none on coordinator (expected — seeds will be submitted as SLURM jobs)")
    except ImportError:
        print("WARNING: torch not importable")

    # Verify API key
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set — aborting")
        sys.exit(1)

    print(f"\nGoal (truncated): {GOAL[:200]}...")
    print()

    from agenticcre.agent import AgenticCREAgent

    result = await AgenticCREAgent.run(
        goal=GOAL,
        organism="zebrafish",
        model="claude-sonnet-4-5",
        max_turns=30,
        log_dir=LOG_DIR,
        verbose=True,
    )

    print("\n" + "=" * 70)
    print("DESIGN COMPLETE")
    print("=" * 70)
    print(f"Status:       {result.status}")
    print(f"Tool calls:   {len(result.tool_calls)}")
    if result.designed_sequence:
        print(f"Best sequence ({len(result.designed_sequence)} bp):")
        print(f"  {result.designed_sequence}")
    if result.scores:
        print(f"Scores:       {result.scores}")
    if result.metadata.get("total_cost_usd"):
        print(f"Cost:         ${result.metadata['total_cost_usd']:.4f}")
    if result.metadata.get("num_turns"):
        print(f"Turns used:   {result.metadata['num_turns']}")

    # Show log files
    session_dirs = sorted(Path(LOG_DIR).glob("session_*"))
    if session_dirs:
        latest = session_dirs[-1]
        print(f"\nSession logs at: {latest}")
        for f in sorted(latest.iterdir()):
            print(f"  {f.name} ({f.stat().st_size} bytes)")

    print()
    return result


if __name__ == "__main__":
    asyncio.run(main())
