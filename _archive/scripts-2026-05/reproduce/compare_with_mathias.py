#!/usr/bin/env python3
"""
Compare our reproduction results with Mathias' original adaxial_cell run.

Loads both CSVs, plots specificity trajectories, and flags any divergences.

Usage:
    python scripts/reproduce/compare_with_mathias.py [--ours PATH] [--mathias PATH]
"""

import argparse
import os
import sys

import numpy as np
import pandas as pd

# Paths
# Output from 00_evolve_combined.py uses this naming convention:
DEFAULT_OURS = "results/reproduce-adaxial-cell/evolved_promoter_Human_Decima_0_seed42_adaxial_cell_16hpf_single.csv"
DEFAULT_MATHIAS = (
    "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/design/"
    "evolved_25ct_20250619/evolved_25ct_20250619_220840/"
    "evolved_promoter_Human_Decima_0_seed42_adaxial_cell_16hpf_single.csv"
)


def load_mathias_csv(path: str) -> pd.DataFrame:
    """Load Mathias' CSV (columns: Round, Position, Base, Specificity, ...)."""
    df = pd.read_csv(path)
    # Normalize column names to lowercase
    df.columns = [c.strip() for c in df.columns]
    return df


def load_our_csv(path: str) -> pd.DataFrame:
    """Load our CSV (columns: round, position, base, specificity, ...)."""
    df = pd.read_csv(path)
    df.columns = [c.strip() for c in df.columns]
    return df


def compare_starting_sequences(ours: pd.DataFrame, mathias: pd.DataFrame):
    """Check if starting sequences (Round 1) diverge."""
    print("\n=== Starting Sequence Comparison ===")

    # Get element column names (handle case differences)
    our_seq_col = "Current_Element" if "Current_Element" in ours.columns else "sequence"
    mathias_seq_col = "Current_Element"

    our_r1 = ours.iloc[0]
    mathias_r1 = mathias.iloc[0]

    our_seq = our_r1[our_seq_col]
    mathias_seq = mathias_r1[mathias_seq_col]

    # Round 1 sequences should differ by at most 1 position
    # (same starting seq, but each applied the best round-1 mutation)
    mismatches = [i for i in range(min(len(our_seq), len(mathias_seq)))
                  if our_seq[i] != mathias_seq[i]]

    print(f"  Our Round 1 sequence:     {our_seq[:50]}...")
    print(f"  Mathias Round 1 sequence: {mathias_seq[:50]}...")
    print(f"  Length: ours={len(our_seq)}, mathias={len(mathias_seq)}")
    print(f"  Mismatches: {len(mismatches)}")

    if len(mismatches) == 0:
        print("  MATCH: Round 1 sequences are identical")
        print("  (Same starting sequence AND same best mutation)")
    elif len(mismatches) <= 2:
        print(f"  CLOSE: {len(mismatches)} mismatches (likely different round-1 mutation)")
        for i in mismatches:
            print(f"    Position {i}: ours='{our_seq[i]}', mathias='{mathias_seq[i]}'")
    else:
        print(f"  DIVERGENT: {len(mismatches)} mismatches - starting sequences may differ")


def compare_trajectories(ours: pd.DataFrame, mathias: pd.DataFrame):
    """Compare specificity trajectories round-by-round."""
    print("\n=== Specificity Trajectory Comparison ===")

    # Get specificity columns
    our_spec_col = "Specificity" if "Specificity" in ours.columns else "specificity"
    mathias_spec_col = "Specificity"

    our_spec = ours[our_spec_col].values.astype(float)
    mathias_spec = mathias[mathias_spec_col].values.astype(float)

    min_rounds = min(len(our_spec), len(mathias_spec))

    print(f"  Our rounds: {len(our_spec)}")
    print(f"  Mathias rounds: {len(mathias_spec)}")
    print(f"  Comparing first {min_rounds} rounds")

    # Per-round differences
    diffs = our_spec[:min_rounds] - mathias_spec[:min_rounds]
    abs_diffs = np.abs(diffs)

    print(f"\n  Per-round specificity difference:")
    print(f"    Mean abs diff:  {np.mean(abs_diffs):.4f}")
    print(f"    Max abs diff:   {np.max(abs_diffs):.4f}")
    print(f"    Max diff round: {np.argmax(abs_diffs) + 1}")

    # Key milestones
    milestones = [1, 5, 10, 20, 40, 60, 80]
    print(f"\n  {'Round':>6} | {'Ours':>10} | {'Mathias':>10} | {'Diff':>10}")
    print(f"  {'-'*6}-+-{'-'*10}-+-{'-'*10}-+-{'-'*10}")
    for r in milestones:
        if r <= min_rounds:
            o = our_spec[r - 1]
            m = mathias_spec[r - 1]
            print(f"  {r:>6} | {o:>10.4f} | {m:>10.4f} | {o - m:>+10.4f}")

    # Find first divergence point (where diff > 0.01)
    divergence_idx = None
    for i in range(min_rounds):
        if abs_diffs[i] > 0.01:
            divergence_idx = i
            break

    if divergence_idx is not None:
        print(f"\n  First divergence (|diff| > 0.01): Round {divergence_idx + 1}")
        print(f"    Ours: {our_spec[divergence_idx]:.4f}, "
              f"Mathias: {mathias_spec[divergence_idx]:.4f}")
    else:
        print(f"\n  No divergence > 0.01 in first {min_rounds} rounds")


def compare_final_results(ours: pd.DataFrame, mathias: pd.DataFrame):
    """Compare final optimized sequences and scores."""
    print("\n=== Final Results Comparison ===")

    # Get column names
    our_spec_col = "Specificity" if "Specificity" in ours.columns else "specificity"
    our_seq_col = "Current_Element" if "Current_Element" in ours.columns else "sequence"

    our_final = ours.iloc[-1]
    mathias_final = mathias.iloc[-1]

    our_specificity = float(our_final[our_spec_col])
    mathias_specificity = float(mathias_final["Specificity"])

    print(f"  Our final specificity:     {our_specificity:.4f}")
    print(f"  Mathias final specificity: {mathias_specificity:.4f}")
    print(f"  Absolute difference:       {abs(our_specificity - mathias_specificity):.4f}")

    pct_diff = abs(our_specificity - mathias_specificity) / abs(mathias_specificity) * 100
    print(f"  Percent difference:        {pct_diff:.2f}%")

    # Sequence comparison
    our_seq = our_final[our_seq_col]
    mathias_seq = mathias_final["Current_Element"]

    hamming = sum(1 for a, b in zip(our_seq, mathias_seq) if a != b)
    identity = 1.0 - hamming / min(len(our_seq), len(mathias_seq))

    print(f"\n  Final sequence Hamming distance: {hamming}/{min(len(our_seq), len(mathias_seq))}")
    print(f"  Sequence identity: {identity:.1%}")

    # Target/background means
    our_tgt_col = "Target_Mean" if "Target_Mean" in ours.columns else "target_mean"
    our_bg_col = "Background_Mean" if "Background_Mean" in ours.columns else "background_mean"

    print(f"\n  Our target mean:     {float(our_final[our_tgt_col]):.4f}")
    print(f"  Mathias target mean: {float(mathias_final['Target_Mean']):.4f}")
    print(f"  Our bg mean:         {float(our_final[our_bg_col]):.4f}")
    print(f"  Mathias bg mean:     {float(mathias_final['Background_Mean']):.4f}")

    # Verdict
    print("\n=== VERDICT ===")
    if pct_diff < 1:
        print(f"  EXCELLENT: Within 1% ({pct_diff:.2f}%) - near-exact reproduction")
    elif pct_diff < 5:
        print(f"  GOOD: Within 5% ({pct_diff:.2f}%) - successful reproduction")
    elif pct_diff < 10:
        print(f"  PARTIAL: Within 10% ({pct_diff:.2f}%) - close but investigate divergence")
    else:
        print(f"  FAILED: {pct_diff:.2f}% difference - significant divergence")

    return pct_diff


def try_plot(ours: pd.DataFrame, mathias: pd.DataFrame, output_dir: str):
    """Create comparison plots."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("\n  (matplotlib not available, skipping plots)")
        return

    our_spec_col = "Specificity" if "Specificity" in ours.columns else "specificity"
    our_tgt_col = "Target_Mean" if "Target_Mean" in ours.columns else "target_mean"
    our_bg_col = "Background_Mean" if "Background_Mean" in ours.columns else "background_mean"

    our_rounds = range(1, len(ours) + 1)
    mathias_rounds = range(1, len(mathias) + 1)

    # --- Plot 1: Specificity + per-round diff (original) ---
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    ax = axes[0]
    ax.plot(our_rounds, ours[our_spec_col].astype(float), "b-", label="Ours", linewidth=2)
    ax.plot(mathias_rounds, mathias["Specificity"].astype(float), "r--", label="Mathias", linewidth=2)
    ax.set_xlabel("Round")
    ax.set_ylabel("Specificity (target_mean - bg_mean)")
    ax.set_title("Specificity Trajectory")
    ax.legend()
    ax.grid(True, alpha=0.3)

    ax = axes[1]
    min_rounds = min(len(ours), len(mathias))
    diffs = ours[our_spec_col].values[:min_rounds].astype(float) - mathias["Specificity"].values[:min_rounds].astype(float)
    ax.bar(range(1, min_rounds + 1), diffs, color="steelblue", alpha=0.7)
    ax.axhline(y=0, color="black", linewidth=0.5)
    ax.set_xlabel("Round")
    ax.set_ylabel("Specificity Difference (Ours - Mathias)")
    ax.set_title("Per-Round Difference")
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plot_path = os.path.join(output_dir, "comparison_plot.png")
    plt.savefig(plot_path, dpi=150)
    print(f"\n  Plot saved: {plot_path}")
    plt.close()

    # --- Plot 2: Target vs Background activity (our run) ---
    fig, ax = plt.subplots(figsize=(10, 6))

    ax.plot(our_rounds, ours[our_tgt_col].astype(float), "b-", label="Target Mean (adaxial cell)", linewidth=2)
    ax.plot(our_rounds, ours[our_bg_col].astype(float), "r-", label="Background Mean (other cell types)", linewidth=2)
    ax.fill_between(
        list(our_rounds),
        ours[our_bg_col].astype(float),
        ours[our_tgt_col].astype(float),
        alpha=0.15, color="green", label="Specificity gap",
    )
    ax.set_xlabel("Round")
    ax.set_ylabel("Predicted Activity")
    ax.set_title("Target vs Background Activity (Our Reproduction)")
    ax.legend()
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plot_path = os.path.join(output_dir, "target_vs_background.png")
    plt.savefig(plot_path, dpi=150)
    print(f"  Plot saved: {plot_path}")
    plt.close()

    # --- Plot 3: Target & Background overlaid (ours vs Mathias) ---
    fig, ax = plt.subplots(figsize=(10, 6))

    ax.plot(our_rounds, ours[our_tgt_col].astype(float), "b-", label="Ours: Target Mean", linewidth=3, alpha=0.6)
    ax.plot(our_rounds, ours[our_bg_col].astype(float), "b--", label="Ours: Background Mean", linewidth=2.5, alpha=0.6)
    ax.plot(mathias_rounds, mathias["Target_Mean"].astype(float), "r-", label="Mathias: Target Mean", linewidth=3, alpha=0.5)
    ax.plot(mathias_rounds, mathias["Background_Mean"].astype(float), "r--", label="Mathias: Background Mean", linewidth=2.5, alpha=0.5)
    ax.set_xlabel("Round")
    ax.set_ylabel("Predicted Activity")
    ax.set_title("Target & Background Activity: Ours vs Mathias")
    ax.legend()
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plot_path = os.path.join(output_dir, "target_background_overlay.png")
    plt.savefig(plot_path, dpi=150)
    print(f"  Plot saved: {plot_path}")
    plt.close()


def save_report(ours: pd.DataFrame, mathias: pd.DataFrame, output_dir: str, pct_diff: float):
    """Save a text comparison report."""
    report_path = os.path.join(output_dir, "comparison_report.txt")

    our_spec_col = "Specificity" if "Specificity" in ours.columns else "specificity"
    our_seq_col = "Current_Element" if "Current_Element" in ours.columns else "sequence"

    with open(report_path, "w") as f:
        f.write("Reproduction Comparison Report\n")
        f.write(f"{'='*60}\n\n")
        f.write(f"Date: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Target: adaxial cell @ 16hpf\n\n")

        f.write(f"Our specificity:     {float(ours.iloc[-1][our_spec_col]):.4f}\n")
        f.write(f"Mathias specificity: {float(mathias.iloc[-1]['Specificity']):.4f}\n")
        f.write(f"Percent difference:  {pct_diff:.2f}%\n")
        f.write(f"Our rounds:          {len(ours)}\n")
        f.write(f"Mathias rounds:      {len(mathias)}\n\n")

        our_seq = ours.iloc[-1][our_seq_col]
        mathias_seq = mathias.iloc[-1]["Current_Element"]
        hamming = sum(1 for a, b in zip(our_seq, mathias_seq) if a != b)
        f.write(f"Final sequence Hamming distance: {hamming}\n")
        f.write(f"Our final sequence:     {our_seq}\n")
        f.write(f"Mathias final sequence: {mathias_seq}\n")

    print(f"  Report saved: {report_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Compare reproduction with Mathias' original run"
    )
    parser.add_argument(
        "--ours", default=DEFAULT_OURS,
        help="Path to our optimization CSV",
    )
    parser.add_argument(
        "--mathias", default=DEFAULT_MATHIAS,
        help="Path to Mathias' CSV",
    )
    parser.add_argument(
        "--output-dir", default=None,
        help="Directory for comparison outputs (default: same dir as --ours)",
    )
    args = parser.parse_args()

    output_dir = args.output_dir or os.path.dirname(args.ours) or "."

    # Load data
    print("Loading CSVs...")
    if not os.path.exists(args.ours):
        print(f"ERROR: Our CSV not found: {args.ours}")
        sys.exit(1)
    if not os.path.exists(args.mathias):
        print(f"ERROR: Mathias' CSV not found: {args.mathias}")
        sys.exit(1)

    ours = load_our_csv(args.ours)
    mathias = load_mathias_csv(args.mathias)

    print(f"  Our data: {len(ours)} rounds")
    print(f"  Mathias data: {len(mathias)} rounds")

    # Run comparisons
    compare_starting_sequences(ours, mathias)
    compare_trajectories(ours, mathias)
    pct_diff = compare_final_results(ours, mathias)

    # Plots and report
    try_plot(ours, mathias, output_dir)
    save_report(ours, mathias, output_dir, pct_diff)

    print("\nDone.")


if __name__ == "__main__":
    main()
