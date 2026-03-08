#!/usr/bin/env python
"""
Verify EBFP cargo fix: compare SDK decima_optimize against baseline.

Runs decima_optimize with the new EBFP default and compares per-round
specificity/position/base against the seed-exploration baseline CSV.

Usage:
    # Quick 5-iteration check (submit as SLURM job)
    python scripts/verify_ebfp_fix.py --iterations 5

    # Full 100-iteration reproduction
    python scripts/verify_ebfp_fix.py --iterations 100
"""

import argparse
import csv
import os
import sys
import time

# Ensure src is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

BASELINE_CSV = (
    "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/"
    "results/seed-exploration-adaxial_cell/random_seed42/"
    "evolved_promoter_Human_Decima_0_seed42_adaxial_cell_16hpf_single.csv"
)

RESULTS_DIR = (
    "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-sdk-migrate/"
    "results/verify_ebfp_fix"
)


def load_baseline(path, max_rows=None):
    """Load baseline CSV into list of dicts."""
    rows = []
    with open(path) as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            if max_rows and i >= max_rows:
                break
            rows.append(row)
    return rows


def compare_results(baseline_rows, sdk_csv_path, n_iters):
    """Compare SDK results against baseline round-by-round."""
    sdk_rows = []
    with open(sdk_csv_path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            sdk_rows.append(row)

    print()
    print("=" * 80)
    print("ROUND-BY-ROUND COMPARISON (SDK vs Baseline)")
    print("=" * 80)
    print(f"{'Round':>5}  {'SDK Pos':>7} {'BL Pos':>7} {'Match':>5}  "
          f"{'SDK Base':>8} {'BL Base':>8} {'Match':>5}  "
          f"{'SDK Spec':>10} {'BL Spec':>10} {'Ratio':>6}")
    print("-" * 80)

    matches_pos = 0
    matches_base = 0
    total = min(len(sdk_rows), len(baseline_rows), n_iters)

    for i in range(total):
        sdk = sdk_rows[i]
        bl = baseline_rows[i]

        # Handle column name differences (SDK uses lowercase)
        sdk_pos = sdk.get("position", sdk.get("Position", "?"))
        bl_pos = bl.get("Position", bl.get("position", "?"))
        sdk_base = sdk.get("base", sdk.get("Base", "?"))
        bl_base = bl.get("Base", bl.get("base", "?"))
        sdk_spec = float(sdk.get("specificity", sdk.get("Specificity", 0)))
        bl_spec = float(bl.get("Specificity", bl.get("specificity", 0)))

        pos_match = str(sdk_pos) == str(bl_pos)
        base_match = str(sdk_base) == str(bl_base)
        if pos_match:
            matches_pos += 1
        if base_match:
            matches_base += 1

        ratio = sdk_spec / bl_spec if bl_spec > 0 else 0

        print(f"{i+1:>5}  {sdk_pos:>7} {bl_pos:>7} {'OK' if pos_match else 'DIFF':>5}  "
              f"{sdk_base:>8} {bl_base:>8} {'OK' if base_match else 'DIFF':>5}  "
              f"{sdk_spec:>10.6f} {bl_spec:>10.6f} {ratio:>6.3f}")

    print("-" * 80)
    print(f"Position matches: {matches_pos}/{total}")
    print(f"Base matches: {matches_base}/{total}")

    if total > 0:
        sdk_final_spec = float(sdk_rows[total-1].get("specificity", sdk_rows[total-1].get("Specificity", 0)))
        bl_final_spec = float(baseline_rows[total-1].get("Specificity", baseline_rows[total-1].get("specificity", 0)))
        print(f"\nFinal specificity (round {total}):")
        print(f"  SDK:      {sdk_final_spec:.6f}")
        print(f"  Baseline: {bl_final_spec:.6f}")
        print(f"  Ratio:    {sdk_final_spec/bl_final_spec:.4f}x" if bl_final_spec > 0 else "  Baseline is 0")

    # Timing comparison
    if total > 0:
        sdk_time = sdk_rows[total-1].get("time_elapsed", sdk_rows[total-1].get("Time_Elapsed", ""))
        bl_time = baseline_rows[total-1].get("Time_Elapsed", baseline_rows[total-1].get("time_elapsed", ""))
        # Parse time (remove 's' suffix if present)
        try:
            sdk_secs = float(str(sdk_time).rstrip("s"))
            bl_secs = float(str(bl_time).rstrip("s"))
            print(f"\nTiming (round {total}):")
            print(f"  SDK:      {sdk_secs:.1f}s ({sdk_secs/total:.1f}s/iter)")
            print(f"  Baseline: {bl_secs:.1f}s ({bl_secs/total:.1f}s/iter)")
            print(f"  Speed ratio: {sdk_secs/bl_secs:.2f}x" if bl_secs > 0 else "  Baseline is 0")
        except (ValueError, TypeError):
            pass

    # Overall verdict
    print()
    if matches_pos == total and matches_base == total:
        print("VERDICT: PERFECT MATCH - SDK reproduces baseline exactly")
    elif matches_pos >= total * 0.8:
        print("VERDICT: CLOSE MATCH - Minor deviations (may be floating point)")
    else:
        print("VERDICT: MISMATCH - SDK does NOT reproduce baseline")

    return matches_pos == total and matches_base == total


def main():
    parser = argparse.ArgumentParser(description="Verify EBFP cargo fix")
    parser.add_argument("--iterations", "-n", type=int, default=5,
                        help="Number of iterations to run (default: 5)")
    args = parser.parse_args()

    n_iters = args.iterations

    print("=" * 80)
    print(f"EBFP CARGO FIX VERIFICATION ({n_iters} iterations)")
    print("=" * 80)

    # Verify GPU
    import torch
    if not torch.cuda.is_available():
        print("ERROR: No GPU available. Submit as SLURM job.")
        sys.exit(1)
    print(f"GPU: {torch.cuda.get_device_name(0)}")
    print(f"CUDA memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.1f} GB")

    # Load baseline
    if not os.path.exists(BASELINE_CSV):
        print(f"ERROR: Baseline CSV not found: {BASELINE_CSV}")
        sys.exit(1)
    baseline_rows = load_baseline(BASELINE_CSV, max_rows=n_iters)
    print(f"Baseline CSV: {BASELINE_CSV} ({len(baseline_rows)} rows loaded)")

    # Create output directory
    os.makedirs(RESULTS_DIR, exist_ok=True)
    csv_path = os.path.join(RESULTS_DIR, f"verify_ebfp_{n_iters}iter.csv")
    print(f"Output CSV: {csv_path}")

    # Run optimization with new EBFP default
    print()
    print(f"Running decima_optimize (adaxial cell, 16hpf, {n_iters} iterations)...")
    print("cargo_seq = EBFP_CARGO_SEQ (717bp, new default)")
    print()

    from agenticcre.sdk.tools.decima_tools import decima_optimize, EBFP_CARGO_SEQ
    print(f"EBFP cargo length: {len(EBFP_CARGO_SEQ)} bp")

    start_time = time.time()
    result = decima_optimize(
        target_celltype="adaxial cell",
        timepoint="16hpf",
        max_iterations=n_iters,
        element_length=200,
        # cargo_seq uses EBFP_CARGO_SEQ default automatically
        output_csv=csv_path,
        verbose=True,
    )
    elapsed = time.time() - start_time

    print()
    print("=" * 80)
    print("OPTIMIZATION RESULTS")
    print("=" * 80)

    if "error" in result:
        print(f"ERROR: {result['error']}")
        print(f"Full result: {result}")
        return 1

    print(f"Best score:      {result['best_score']:.6f}")
    print(f"Start score:     {result.get('start_score', 0):.6f}")
    print(f"Improvement:     {result.get('improvement', 0):.6f}")
    print(f"Iterations:      {result.get('num_iterations', 0)}")
    print(f"Target mean:     {result.get('target_mean', 0):.6f}")
    print(f"Background mean: {result.get('background_mean', 0):.6f}")
    print(f"Total time:      {elapsed:.1f}s ({elapsed/n_iters:.1f}s/iter)")

    # Compare against baseline
    if os.path.exists(csv_path):
        perfect = compare_results(baseline_rows, csv_path, n_iters)
    else:
        print(f"\nERROR: Output CSV not created at {csv_path}")
        perfect = False

    # Summary for 100-iter runs
    if n_iters >= 50:
        print()
        print("=" * 80)
        print("BASELINE COMPARISON (full run)")
        print("=" * 80)
        baseline_spec = 9.698
        print(f"  SDK final specificity:      {result['best_score']:.3f}")
        print(f"  Baseline final specificity:  {baseline_spec:.3f}")
        within_1pct = abs(result['best_score'] - baseline_spec) / baseline_spec < 0.01
        print(f"  Within 1%: {'YES' if within_1pct else 'NO'}")
        print(f"  Speed: {elapsed/n_iters:.1f}s/iter (target: <100s/iter)")

    return 0 if perfect else 1


if __name__ == "__main__":
    sys.exit(main())
