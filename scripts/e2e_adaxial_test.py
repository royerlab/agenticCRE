#!/usr/bin/env python
"""
E2E test: Design adaxial cell enhancer at 16hpf via AgenticCREAgent.

Replicates the seed-exploration baseline (random seed 42, 100 iterations)
through the full SDK pipeline to verify:
1. MCP servers connect and tools execute
2. decima_optimize runs on GPU and produces a CSV
3. Results are comparable to baseline (specificity ~9.7)

Baseline (from seed-exploration):
  Seed: gReLu random seed 42
  Target: adaxial_cell at 16hpf
  Iterations: 100
  Final specificity: ~9.70
  Final target_mean: ~10.85
  Final background_mean: ~1.15

Usage:
    srun --partition=gpu --gres=gpu:1 --mem=32G --time=2:00:00 --pty bash
    module load anaconda && module load data.science && conda activate gReLu
    cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-sdk-migrate
    python scripts/e2e_adaxial_test.py
"""

import asyncio
import os
import sys
import time

os.environ.pop("CLAUDECODE", None)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

RESULTS_DIR = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-sdk-migrate/results/e2e_sdk_test"


async def main():
    print("=" * 60)
    print("E2E Test: Adaxial Cell Enhancer via AgenticCREAgent")
    print("=" * 60)

    # Verify GPU
    import torch
    if not torch.cuda.is_available():
        print("ERROR: No GPU available. Run on a GPU node.")
        sys.exit(1)
    print(f"GPU: {torch.cuda.get_device_name(0)}")

    # Verify API key
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY not set.")
        sys.exit(1)
    print("API key: set")

    # Create results directory
    os.makedirs(RESULTS_DIR, exist_ok=True)
    csv_path = os.path.join(RESULTS_DIR, "e2e_adaxial_seed42_100iter.csv")
    print(f"Output CSV: {csv_path}")
    print()

    from agenticcre.agent import AgenticCREAgent

    goal = (
        f"Design an adaxial cell-specific enhancer at 16hpf using decima_optimize. "
        f"Use these exact parameters:\n"
        f"- target_celltype: 'adaxial_cell'\n"
        f"- timepoint: '16hpf'\n"
        f"- max_iterations: 100\n"
        f"- element_length: 200\n"
        f"- output_csv: '{csv_path}'\n"
        f"\n"
        f"Do NOT provide a start_sequence (let it generate a random 200bp sequence). "
        f"Do NOT provide a cargo_seq (the EBFP default matches the training constructs). "
        f"After optimization, report the final specificity score, target_mean, "
        f"background_mean, and the designed sequence."
    )

    print("Goal:", goal[:100], "...")
    print()
    print("Starting agent...")
    start_time = time.time()

    try:
        result = await AgenticCREAgent.run(
            goal,
            organism="zebrafish",
            model="claude-sonnet-4-5",
            max_turns=10,
            log_dir=RESULTS_DIR,
            verbose=True,
        )

        elapsed = time.time() - start_time
        print()
        print("=" * 60)
        print("RESULTS")
        print("=" * 60)
        print(f"Status: {result.status}")
        print(f"Elapsed: {elapsed:.0f}s ({elapsed/60:.1f} min)")
        print(f"Tool calls: {len(result.tool_calls)}")

        if result.tool_calls:
            print("\nTool call sequence:")
            for tc in result.tool_calls:
                name = tc.get("tool_name", "?")
                print(f"  - {name}")

        if result.designed_sequence:
            print(f"\nDesigned sequence ({len(result.designed_sequence)} bp):")
            print(f"  {result.designed_sequence}")

        if result.scores:
            print(f"\nScores:")
            for k, v in result.scores.items():
                print(f"  {k}: {v}")

        if result.reasoning and result.reasoning.steps:
            print(f"\nReasoning trace: {len(result.reasoning.steps)} steps")
            for step in result.reasoning.steps:
                print(f"  {step.summary_line()}")

        cost = result.metadata.get("total_cost_usd")
        if cost:
            print(f"\nCost: ${cost:.4f}")

        # Check if CSV was created
        if os.path.exists(csv_path):
            import subprocess
            line_count = int(subprocess.check_output(["wc", "-l", csv_path]).split()[0])
            print(f"\nCSV file: {csv_path} ({line_count} lines)")

            # Show last few lines
            with open(csv_path) as f:
                lines = f.readlines()
            if len(lines) > 2:
                print("  Last iteration:")
                print(f"  {lines[-1].strip()}")
        else:
            print(f"\nCSV file NOT created at {csv_path}")

        # Compare to baseline
        print()
        print("=" * 60)
        print("COMPARISON TO BASELINE (seed-exploration random_seed42)")
        print("=" * 60)
        baseline_spec = 9.698
        baseline_target = 10.846
        baseline_bg = 1.148
        spec = result.scores.get("specificity", 0)
        print(f"  Baseline specificity: {baseline_spec:.3f}")
        print(f"  SDK result specificity: {spec:.3f}")
        if spec > 0:
            ratio = spec / baseline_spec
            print(f"  Ratio: {ratio:.2f}x")

        print("\nE2E test complete.")

    except Exception as e:
        elapsed = time.time() - start_time
        print(f"\nFAILED after {elapsed:.0f}s: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
