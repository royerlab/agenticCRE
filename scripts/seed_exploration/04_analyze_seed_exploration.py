#!/usr/bin/env python3
"""
Analyze seed exploration results for midbrain_hindbrain_boundary.

Generates:
  1. Specificity trajectories (all 8 conditions overlaid)
  2. Final specificity bar chart (grouped by type)
  3. Early trajectory zoom (rounds 1-20)
  4. Hamming distance matrix between final sequences
  5. Markdown summary table

Usage:
    python scripts/seed_exploration/04_analyze_seed_exploration.py \
        [--results-dir results/seed-exploration-mhb]
"""

import argparse
import os
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

RANDOM_CONDITIONS = {
    "random_seed42": {"seed": 42, "label": "seed=42 (baseline)"},
    "random_seed0": {"seed": 0, "label": "seed=0"},
    "random_seed1": {"seed": 1, "label": "seed=1"},
    "random_seed123": {"seed": 123, "label": "seed=123"},
    "random_seed999": {"seed": 999, "label": "seed=999"},
}

# Endogenous conditions discovered dynamically from directory names


def parse_args():
    parser = argparse.ArgumentParser(description="Analyze seed exploration results")
    parser.add_argument(
        "--results-dir",
        default="results/seed-exploration-mhb",
        help="Base results directory",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Output directory for figures (default: {results-dir}/figures)",
    )
    return parser.parse_args()


def discover_conditions(results_dir):
    """Discover all condition directories and classify them."""
    conditions = []
    results_path = Path(results_dir)

    for d in sorted(results_path.iterdir()):
        if not d.is_dir() or d.name in ("logs", "figures"):
            continue

        # Find the CSV file
        csvs = list(d.glob("evolved_promoter_*_single.csv"))
        if not csvs:
            print(f"  WARN: No CSV in {d.name}, skipping")
            continue

        csv_path = csvs[0]

        if d.name.startswith("random_seed"):
            seed_match = re.search(r"seed(\d+)", d.name)
            seed = int(seed_match.group(1)) if seed_match else -1
            cond_type = "random"
            label = f"seed={seed}" + (" (baseline)" if seed == 42 else "")
        elif d.name.startswith("endogenous_"):
            gene = d.name.replace("endogenous_", "")
            cond_type = "endogenous"
            label = gene
        else:
            cond_type = "unknown"
            label = d.name

        conditions.append({
            "name": d.name,
            "type": cond_type,
            "label": label,
            "csv_path": str(csv_path),
        })

    return conditions


def load_trajectory(csv_path):
    """Load evolution trajectory from CSV."""
    df = pd.read_csv(csv_path)
    return df


def load_all_trajectories(conditions):
    """Load all trajectories and attach metadata."""
    for cond in conditions:
        try:
            df = load_trajectory(cond["csv_path"])
            cond["trajectory"] = df
            cond["final_specificity"] = float(df["Specificity"].iloc[-1])
            cond["final_round"] = int(df["Round"].iloc[-1])
            cond["final_sequence"] = df["Current_Element"].iloc[-1]
            cond["target_mean"] = float(df["Target_Mean"].iloc[-1])
            cond["background_mean"] = float(df["Background_Mean"].iloc[-1])

            # Detect convergence
            converged_rows = df[df["Convergence_Status"] == "converged"]
            cond["converged"] = len(converged_rows) > 0
            cond["convergence_round"] = (
                int(converged_rows["Round"].iloc[0]) if cond["converged"] else None
            )
        except Exception as e:
            print(f"  ERROR loading {cond['name']}: {e}")
            cond["trajectory"] = None

    return [c for c in conditions if c["trajectory"] is not None]


def plot_trajectories(conditions, output_dir):
    """Plot 1: All specificity trajectories overlaid."""
    fig, ax = plt.subplots(figsize=(12, 7))

    for cond in conditions:
        df = cond["trajectory"]
        color = "#2196F3" if cond["type"] == "random" else "#E53935"
        alpha = 0.7 if cond["name"] != "random_seed42" else 1.0
        lw = 2.5 if cond["name"] == "random_seed42" else 1.8
        ls = "-" if cond["type"] == "random" else "--"

        ax.plot(
            df["Round"],
            df["Specificity"],
            color=color,
            alpha=alpha,
            linewidth=lw,
            linestyle=ls,
            label=f"{cond['label']} ({cond['final_specificity']:.2f})",
        )

        # Mark convergence point
        if cond["converged"]:
            conv_round = cond["convergence_round"]
            conv_spec = df[df["Round"] == conv_round]["Specificity"].iloc[0]
            ax.scatter([conv_round], [conv_spec], color=color, s=60, zorder=5,
                      marker="x", linewidths=2)

    ax.set_xlabel("Round", fontsize=13)
    ax.set_ylabel("Specificity (target - background)", fontsize=13)
    ax.set_title("Seed Exploration: midbrain_hindbrain_boundary Specificity Trajectories", fontsize=14)
    ax.legend(fontsize=9, loc="lower right", ncol=2)
    ax.grid(True, alpha=0.3)
    ax.axhline(y=0, color="gray", linestyle=":", alpha=0.5)

    # Add type legend
    from matplotlib.lines import Line2D
    custom_lines = [
        Line2D([0], [0], color="#2196F3", lw=2),
        Line2D([0], [0], color="#E53935", lw=2, linestyle="--"),
    ]
    legend2 = ax.legend(custom_lines, ["Random seed", "Endogenous"], loc="upper left", fontsize=11)
    ax.add_artist(legend2)
    ax.legend(fontsize=9, loc="lower right", ncol=2)

    plt.tight_layout()
    outpath = os.path.join(output_dir, "01_specificity_trajectories.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def plot_final_bar(conditions, output_dir):
    """Plot 2: Final specificity bar chart grouped by type."""
    random_conds = [c for c in conditions if c["type"] == "random"]
    endo_conds = [c for c in conditions if c["type"] == "endogenous"]

    fig, ax = plt.subplots(figsize=(10, 6))

    all_conds = random_conds + endo_conds
    x = np.arange(len(all_conds))
    colors = ["#2196F3"] * len(random_conds) + ["#E53935"] * len(endo_conds)

    bars = ax.bar(
        x,
        [c["final_specificity"] for c in all_conds],
        color=colors,
        alpha=0.8,
        edgecolor="white",
        linewidth=0.5,
    )

    # Add value labels
    for bar, cond in zip(bars, all_conds):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.05,
            f"{cond['final_specificity']:.2f}",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
        )

    ax.set_xticks(x)
    ax.set_xticklabels([c["label"] for c in all_conds], rotation=35, ha="right", fontsize=10)
    ax.set_ylabel("Final Specificity", fontsize=13)
    ax.set_title("Final Specificity by Starting Sequence", fontsize=14)
    ax.grid(True, axis="y", alpha=0.3)

    # Add separator line between random and endogenous
    if len(random_conds) > 0 and len(endo_conds) > 0:
        sep_x = len(random_conds) - 0.5
        ax.axvline(x=sep_x, color="gray", linestyle="--", alpha=0.5)
        ax.text(sep_x - 0.3, ax.get_ylim()[1] * 0.95, "Random", ha="right", fontsize=10, color="#2196F3")
        ax.text(sep_x + 0.3, ax.get_ylim()[1] * 0.95, "Endogenous", ha="left", fontsize=10, color="#E53935")

    plt.tight_layout()
    outpath = os.path.join(output_dir, "02_final_specificity_bar.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def plot_early_zoom(conditions, output_dir, max_round=20):
    """Plot 3: Early trajectory zoom (rounds 1-20)."""
    fig, ax = plt.subplots(figsize=(10, 6))

    for cond in conditions:
        df = cond["trajectory"]
        early = df[df["Round"] <= max_round]

        color = "#2196F3" if cond["type"] == "random" else "#E53935"
        alpha = 0.7 if cond["name"] != "random_seed42" else 1.0
        lw = 2.5 if cond["name"] == "random_seed42" else 1.8
        ls = "-" if cond["type"] == "random" else "--"
        marker = "o" if cond["type"] == "random" else "s"

        ax.plot(
            early["Round"],
            early["Specificity"],
            color=color,
            alpha=alpha,
            linewidth=lw,
            linestyle=ls,
            marker=marker,
            markersize=4,
            label=cond["label"],
        )

    ax.set_xlabel("Round", fontsize=13)
    ax.set_ylabel("Specificity", fontsize=13)
    ax.set_title(f"Early Trajectory (Rounds 1-{max_round}): Takeoff Diagnostic", fontsize=14)
    ax.legend(fontsize=9, loc="lower right")
    ax.grid(True, alpha=0.3)
    ax.set_xlim(0.5, max_round + 0.5)

    plt.tight_layout()
    outpath = os.path.join(output_dir, "03_early_trajectory_zoom.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def plot_hamming_matrix(conditions, output_dir):
    """Plot 4: Hamming distance matrix between all final sequences."""
    n = len(conditions)
    names = [c["label"] for c in conditions]
    seqs = [c["final_sequence"] for c in conditions]

    # Compute pairwise Hamming distances
    matrix = np.zeros((n, n), dtype=int)
    for i in range(n):
        for j in range(i + 1, n):
            dist = sum(1 for a, b in zip(seqs[i], seqs[j]) if a != b)
            matrix[i, j] = dist
            matrix[j, i] = dist

    fig, ax = plt.subplots(figsize=(9, 8))
    im = ax.imshow(matrix, cmap="YlOrRd", interpolation="nearest")

    ax.set_xticks(range(n))
    ax.set_yticks(range(n))
    ax.set_xticklabels(names, rotation=45, ha="right", fontsize=9)
    ax.set_yticklabels(names, fontsize=9)

    # Annotate cells
    for i in range(n):
        for j in range(n):
            val = matrix[i, j]
            text_color = "white" if val > matrix.max() * 0.6 else "black"
            ax.text(j, i, str(val), ha="center", va="center", fontsize=9,
                   color=text_color, fontweight="bold")

    ax.set_title("Hamming Distance Between Final Sequences (200bp)", fontsize=13)
    fig.colorbar(im, ax=ax, label="Hamming distance", shrink=0.8)

    plt.tight_layout()
    outpath = os.path.join(output_dir, "04_hamming_distance_matrix.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")

    return matrix


def print_summary_table(conditions, hamming_matrix=None):
    """Print markdown summary table."""
    print("\n" + "=" * 90)
    print("SUMMARY TABLE")
    print("=" * 90)

    header = "| # | Condition | Type | Final Specificity | Conv. Round | Target Mean | Bg Mean |"
    sep    = "|---|-----------|------|-------------------|-------------|-------------|---------|"
    print(header)
    print(sep)

    for i, cond in enumerate(conditions):
        conv = str(cond["convergence_round"]) if cond["converged"] else f"{cond['final_round']}*"
        print(
            f"| {i} | {cond['label']:20s} | {cond['type']:11s} | "
            f"{cond['final_specificity']:17.4f} | {conv:11s} | "
            f"{cond['target_mean']:11.4f} | {cond['background_mean']:7.4f} |"
        )

    print(f"\n* = did not converge (ran all {conditions[0]['final_round'] if conditions else '?'} rounds)")

    # Stats
    random_conds = [c for c in conditions if c["type"] == "random"]
    endo_conds = [c for c in conditions if c["type"] == "endogenous"]

    if random_conds:
        specs = [c["final_specificity"] for c in random_conds]
        print(f"\nRandom seeds: mean={np.mean(specs):.3f}, std={np.std(specs):.3f}, "
              f"range=[{np.min(specs):.3f}, {np.max(specs):.3f}]")

    if endo_conds:
        specs = [c["final_specificity"] for c in endo_conds]
        print(f"Endogenous:   mean={np.mean(specs):.3f}, std={np.std(specs):.3f}, "
              f"range=[{np.min(specs):.3f}, {np.max(specs):.3f}]")

    if random_conds and endo_conds:
        best_random = max(c["final_specificity"] for c in random_conds)
        best_endo = max(c["final_specificity"] for c in endo_conds)
        print(f"\nBest random: {best_random:.3f}")
        print(f"Best endogenous: {best_endo:.3f}")
        diff = best_endo - best_random
        print(f"Difference: {diff:+.3f} ({'endogenous wins' if diff > 0 else 'random wins'})")


def save_summary_csv(conditions, output_dir):
    """Save summary as CSV."""
    rows = []
    for cond in conditions:
        rows.append({
            "condition": cond["name"],
            "type": cond["type"],
            "label": cond["label"],
            "final_specificity": cond["final_specificity"],
            "final_round": cond["final_round"],
            "converged": cond["converged"],
            "convergence_round": cond["convergence_round"],
            "target_mean": cond["target_mean"],
            "background_mean": cond["background_mean"],
            "final_sequence": cond["final_sequence"],
        })

    df = pd.DataFrame(rows)
    outpath = os.path.join(output_dir, "seed_exploration_summary.csv")
    df.to_csv(outpath, index=False)
    print(f"  Saved: {outpath}")
    return df


def main():
    args = parse_args()
    results_dir = args.results_dir
    output_dir = args.output_dir or os.path.join(results_dir, "figures")
    os.makedirs(output_dir, exist_ok=True)

    print("=" * 60)
    print("Seed Exploration Analysis: midbrain_hindbrain_boundary")
    print("=" * 60)
    print(f"Results dir: {results_dir}")
    print(f"Output dir:  {output_dir}")

    # Step 1: Discover conditions
    print("\n--- Discovering conditions ---")
    conditions = discover_conditions(results_dir)
    if not conditions:
        print("ERROR: No conditions found. Check results directory.")
        sys.exit(1)

    for c in conditions:
        print(f"  {c['name']} ({c['type']}): {c['csv_path']}")

    # Step 2: Load trajectories
    print("\n--- Loading trajectories ---")
    conditions = load_all_trajectories(conditions)
    print(f"  Loaded {len(conditions)} trajectories")

    # Step 3: Generate plots
    print("\n--- Generating plots ---")
    plot_trajectories(conditions, output_dir)
    plot_final_bar(conditions, output_dir)
    plot_early_zoom(conditions, output_dir)
    hamming = plot_hamming_matrix(conditions, output_dir)

    # Step 4: Summary
    print_summary_table(conditions, hamming)
    save_summary_csv(conditions, output_dir)

    # Step 5: Baseline control check
    print("\n--- Baseline Control Check ---")
    baseline = [c for c in conditions if c["name"] == "random_seed42"]
    if baseline:
        bl = baseline[0]
        reproduce_dir = Path("results/reproduce-mhb")
        reproduce_csvs = list(reproduce_dir.glob("evolved_promoter_*_single.csv"))
        if reproduce_csvs:
            ref_df = pd.read_csv(reproduce_csvs[0])
            ref_final = float(ref_df["Specificity"].iloc[-1])
            pct_diff = abs(bl["final_specificity"] - ref_final) / abs(ref_final) * 100
            print(f"  Seed 42 baseline: {bl['final_specificity']:.4f}")
            print(f"  reproduce-mhb ref: {ref_final:.4f}")
            print(f"  Difference: {pct_diff:.1f}%")
            if pct_diff < 1:
                print("  MATCH: Internal control passed (<1% difference)")
            elif pct_diff < 5:
                print("  CLOSE: Within 5% of reference")
            else:
                print(f"  WARNING: {pct_diff:.1f}% from reference")
        else:
            print("  No reproduce-mhb reference CSV found for comparison")
    else:
        print("  No seed=42 baseline condition found")

    print("\nDone.")


if __name__ == "__main__":
    main()
