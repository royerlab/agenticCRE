#!/usr/bin/env python3
"""
Analyze seed exploration results.

Generates:
  1. Specificity trajectories (all conditions overlaid)
  2. Final specificity bar chart (grouped by type)
  3. Early trajectory zoom (rounds 1-20)
  4. Hamming distance matrix between final sequences
  5. Specificity vs target activity scatter
  6. Target and off-target activity traces
  + Markdown summary table and CSV

Usage:
    # Single results directory
    python scripts/seed_exploration/04_analyze_seed_exploration.py \
        --results-dir results/seed-exploration-mhb \
        --celltype "midbrain hindbrain boundary"

    # Combine multiple results directories
    python scripts/seed_exploration/04_analyze_seed_exploration.py \
        --results-dirs results/seed-exploration-mhb results/seed-exploration-mhb-extended-seeds \
        --celltype "midbrain hindbrain boundary" \
        --output-dir results/seed-exploration-mhb-combined/figures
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

# Color palette
COLOR_RANDOM = "#2196F3"
COLOR_ENDOGENOUS = "#E53935"


def parse_args():
    parser = argparse.ArgumentParser(description="Analyze seed exploration results")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--results-dir",
        default=None,
        help="Single results directory",
    )
    group.add_argument(
        "--results-dirs",
        nargs="+",
        default=None,
        help="Multiple results directories to combine",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Output directory for figures (default: {results-dir}/figures)",
    )
    parser.add_argument(
        "--celltype",
        default=None,
        help="Cell type name for plot titles (auto-detected from dir name or summary CSV if not provided)",
    )
    return parser.parse_args()


def clean_celltype_for_title(celltype):
    """Format cell type for display in plot titles."""
    return celltype.replace("_", " ").title()


def infer_celltype(results_dirs):
    """Try to infer cell type from directory name or summary CSV."""
    for d in results_dirs:
        # Try summary CSV first
        summary = Path(d) / "figures" / "seed_exploration_summary.csv"
        if not summary.exists():
            summary = Path(d) / "seed_exploration_summary.csv"
        # Try from directory name
        dirname = Path(d).name
        match = re.match(r"seed-exploration-(.+?)(?:-extended.*)?$", dirname)
        if match:
            return match.group(1).replace("-", " ").replace("_", " ")
    return "unknown"


def discover_conditions(results_dirs):
    """Discover all condition directories across one or more results dirs."""
    conditions = []
    seen_names = set()

    for results_dir in results_dirs:
        results_path = Path(results_dir)
        if not results_path.exists():
            print(f"  WARNING: {results_dir} does not exist, skipping")
            continue

        source_label = results_path.name

        for d in sorted(results_path.iterdir()):
            if not d.is_dir() or d.name in ("logs", "figures"):
                continue

            # Find the CSV file
            csvs = list(d.glob("evolved_promoter_*_single.csv"))
            if not csvs:
                print(f"  WARN: No CSV in {d.name} ({source_label}), skipping")
                continue

            csv_path = csvs[0]

            # Generate unique name if combining dirs
            name = d.name
            if name in seen_names:
                name = f"{name}_{source_label}"
            seen_names.add(name)

            if d.name.startswith("random_seed"):
                seed_match = re.search(r"seed(\d+)", d.name)
                seed = int(seed_match.group(1)) if seed_match else -1
                cond_type = "random"
                label = f"seed={seed}"
            elif d.name.startswith("endogenous_"):
                gene = d.name.replace("endogenous_", "")
                cond_type = "endogenous"
                label = gene
            else:
                cond_type = "unknown"
                label = d.name

            conditions.append({
                "name": name,
                "dir_name": d.name,
                "type": cond_type,
                "label": label,
                "csv_path": str(csv_path),
                "source_dir": str(results_dir),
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


def plot_trajectories(conditions, output_dir, celltype_title):
    """Plot 1: All specificity trajectories overlaid."""
    fig, ax = plt.subplots(figsize=(12, 7))

    for cond in conditions:
        df = cond["trajectory"]
        color = COLOR_RANDOM if cond["type"] == "random" else COLOR_ENDOGENOUS
        alpha = 0.7 if "seed=42" not in cond["label"] else 1.0
        lw = 2.5 if "seed=42" in cond["label"] else 1.8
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
    ax.set_title(f"Seed Exploration: {celltype_title} Specificity Trajectories", fontsize=14)
    ax.legend(fontsize=9, loc="lower right", ncol=2)
    ax.grid(True, alpha=0.3)
    ax.axhline(y=0, color="gray", linestyle=":", alpha=0.5)

    # Add type legend
    from matplotlib.lines import Line2D
    custom_lines = [
        Line2D([0], [0], color=COLOR_RANDOM, lw=2),
        Line2D([0], [0], color=COLOR_ENDOGENOUS, lw=2, linestyle="--"),
    ]
    legend2 = ax.legend(custom_lines, ["Random seed", "Endogenous"], loc="upper left", fontsize=11)
    ax.add_artist(legend2)
    ax.legend(fontsize=9, loc="lower right", ncol=2)

    plt.tight_layout()
    outpath = os.path.join(output_dir, "01_specificity_trajectories.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def plot_final_bar(conditions, output_dir, celltype_title):
    """Plot 2: Final specificity bar chart grouped by type."""
    random_conds = [c for c in conditions if c["type"] == "random"]
    endo_conds = [c for c in conditions if c["type"] == "endogenous"]

    fig, ax = plt.subplots(figsize=(max(10, len(conditions) * 0.8 + 2), 6))

    all_conds = random_conds + endo_conds
    x = np.arange(len(all_conds))
    colors = [COLOR_RANDOM] * len(random_conds) + [COLOR_ENDOGENOUS] * len(endo_conds)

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
    ax.set_title(f"{celltype_title}: Final Specificity by Starting Sequence", fontsize=14)
    ax.grid(True, axis="y", alpha=0.3)

    # Add separator line between random and endogenous
    if len(random_conds) > 0 and len(endo_conds) > 0:
        sep_x = len(random_conds) - 0.5
        ax.axvline(x=sep_x, color="gray", linestyle="--", alpha=0.5)
        ax.text(sep_x - 0.3, ax.get_ylim()[1] * 0.95, "Random", ha="right", fontsize=10, color=COLOR_RANDOM)
        ax.text(sep_x + 0.3, ax.get_ylim()[1] * 0.95, "Endogenous", ha="left", fontsize=10, color=COLOR_ENDOGENOUS)

    plt.tight_layout()
    outpath = os.path.join(output_dir, "02_final_specificity_bar.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def plot_early_zoom(conditions, output_dir, celltype_title, max_round=20):
    """Plot 3: Early trajectory zoom (rounds 1-20)."""
    fig, ax = plt.subplots(figsize=(10, 6))

    for cond in conditions:
        df = cond["trajectory"]
        early = df[df["Round"] <= max_round]

        color = COLOR_RANDOM if cond["type"] == "random" else COLOR_ENDOGENOUS
        alpha = 0.7 if "seed=42" not in cond["label"] else 1.0
        lw = 2.5 if "seed=42" in cond["label"] else 1.8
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
    ax.set_title(f"{celltype_title}: Early Trajectory (Rounds 1-{max_round})", fontsize=14)
    ax.legend(fontsize=9, loc="lower right")
    ax.grid(True, alpha=0.3)
    ax.set_xlim(0.5, max_round + 0.5)

    plt.tight_layout()
    outpath = os.path.join(output_dir, "03_early_trajectory_zoom.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def plot_hamming_matrix(conditions, output_dir, celltype_title):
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

    fig, ax = plt.subplots(figsize=(max(9, n * 0.9), max(8, n * 0.8)))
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
            ax.text(j, i, str(val), ha="center", va="center", fontsize=8,
                   color=text_color, fontweight="bold")

    ax.set_title(f"{celltype_title}: Hamming Distance Between Final Sequences (200bp)", fontsize=13)
    fig.colorbar(im, ax=ax, label="Hamming distance", shrink=0.8)

    plt.tight_layout()
    outpath = os.path.join(output_dir, "04_hamming_distance_matrix.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")

    return matrix


def plot_specificity_vs_target(conditions, output_dir, celltype_title):
    """Plot 5: Scatter of final specificity vs target activity."""
    fig, ax = plt.subplots(figsize=(8, 6))

    for cond in conditions:
        color = COLOR_RANDOM if cond["type"] == "random" else COLOR_ENDOGENOUS
        marker = "o" if cond["type"] == "random" else "s"
        ax.scatter(
            cond["target_mean"],
            cond["final_specificity"],
            color=color,
            marker=marker,
            s=80,
            alpha=0.8,
            edgecolors="white",
            linewidths=0.5,
            zorder=5,
        )
        ax.annotate(
            cond["label"],
            (cond["target_mean"], cond["final_specificity"]),
            textcoords="offset points",
            xytext=(8, 4),
            fontsize=8,
            alpha=0.8,
        )

    ax.set_xlabel("Final Target Mean Activity", fontsize=13)
    ax.set_ylabel("Final Specificity", fontsize=13)
    ax.set_title(f"{celltype_title}: Specificity vs Target Activity", fontsize=14)
    ax.grid(True, alpha=0.3)

    # Type legend
    from matplotlib.lines import Line2D
    legend_elements = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=COLOR_RANDOM,
               markersize=10, label="Random seed"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor=COLOR_ENDOGENOUS,
               markersize=10, label="Endogenous"),
    ]
    ax.legend(handles=legend_elements, fontsize=10, loc="best")

    plt.tight_layout()
    outpath = os.path.join(output_dir, "05_specificity_vs_target_activity.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def plot_target_vs_offtarget_traces(conditions, output_dir, celltype_title):
    """Plot 6: Target and off-target activity traces for all conditions."""
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10), sharex=True)

    for cond in conditions:
        df = cond["trajectory"]
        color = COLOR_RANDOM if cond["type"] == "random" else COLOR_ENDOGENOUS
        alpha = 0.6 if "seed=42" not in cond["label"] else 1.0
        lw = 2.0 if "seed=42" in cond["label"] else 1.5
        ls = "-" if cond["type"] == "random" else "--"

        ax1.plot(
            df["Round"], df["Target_Mean"],
            color=color, alpha=alpha, linewidth=lw, linestyle=ls,
            label=cond["label"],
        )
        ax2.plot(
            df["Round"], df["Background_Mean"],
            color=color, alpha=alpha, linewidth=lw, linestyle=ls,
            label=cond["label"],
        )

    ax1.set_ylabel("Target Mean Activity", fontsize=13)
    ax1.set_title(f"{celltype_title}: Target Activity Traces", fontsize=14)
    ax1.legend(fontsize=8, loc="lower right", ncol=2)
    ax1.grid(True, alpha=0.3)

    ax2.set_xlabel("Round", fontsize=13)
    ax2.set_ylabel("Background Mean Activity", fontsize=13)
    ax2.set_title(f"{celltype_title}: Off-Target (Background) Activity Traces", fontsize=14)
    ax2.legend(fontsize=8, loc="upper right", ncol=2)
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    outpath = os.path.join(output_dir, "06_target_vs_offtarget_traces.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def print_summary_table(conditions, celltype_title, hamming_matrix=None):
    """Print markdown summary table."""
    print("\n" + "=" * 90)
    print(f"SUMMARY TABLE — {celltype_title}")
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
        print(f"\nRandom seeds (n={len(random_conds)}): mean={np.mean(specs):.3f}, std={np.std(specs):.3f}, "
              f"range=[{np.min(specs):.3f}, {np.max(specs):.3f}]")

    if endo_conds:
        specs = [c["final_specificity"] for c in endo_conds]
        print(f"Endogenous (n={len(endo_conds)}):   mean={np.mean(specs):.3f}, std={np.std(specs):.3f}, "
              f"range=[{np.min(specs):.3f}, {np.max(specs):.3f}]")

    if random_conds and endo_conds:
        best_random = max(c["final_specificity"] for c in random_conds)
        best_endo = max(c["final_specificity"] for c in endo_conds)
        print(f"\nBest random: {best_random:.3f}")
        print(f"Best endogenous: {best_endo:.3f}")
        diff = best_endo - best_random
        print(f"Difference: {diff:+.3f} ({'endogenous wins' if diff > 0 else 'random wins'})")


def save_summary_csv(conditions, output_dir, celltype=None):
    """Save summary as CSV."""
    rows = []
    for cond in conditions:
        rows.append({
            "condition": cond["name"],
            "type": cond["type"],
            "label": cond["label"],
            "celltype": celltype or "",
            "final_specificity": cond["final_specificity"],
            "final_round": cond["final_round"],
            "converged": cond["converged"],
            "convergence_round": cond["convergence_round"],
            "target_mean": cond["target_mean"],
            "background_mean": cond["background_mean"],
            "final_sequence": cond["final_sequence"],
            "source_dir": cond.get("source_dir", ""),
        })

    df = pd.DataFrame(rows)
    outpath = os.path.join(output_dir, "seed_exploration_summary.csv")
    df.to_csv(outpath, index=False)
    print(f"  Saved: {outpath}")
    return df


def main():
    args = parse_args()

    # Determine results directories
    if args.results_dirs:
        results_dirs = args.results_dirs
    elif args.results_dir:
        results_dirs = [args.results_dir]
    else:
        results_dirs = ["results/seed-exploration-mhb"]

    # Determine output directory
    if args.output_dir:
        output_dir = args.output_dir
    elif len(results_dirs) == 1:
        output_dir = os.path.join(results_dirs[0], "figures")
    else:
        output_dir = os.path.join(results_dirs[0], "figures_combined")

    os.makedirs(output_dir, exist_ok=True)

    # Determine cell type label
    celltype = args.celltype or infer_celltype(results_dirs)
    celltype_title = clean_celltype_for_title(celltype)

    print("=" * 60)
    print(f"Seed Exploration Analysis: {celltype_title}")
    print("=" * 60)
    print(f"Results dirs: {results_dirs}")
    print(f"Output dir:   {output_dir}")
    print(f"Cell type:    {celltype}")

    # Step 1: Discover conditions
    print("\n--- Discovering conditions ---")
    conditions = discover_conditions(results_dirs)
    if not conditions:
        print("ERROR: No conditions found. Check results directories.")
        sys.exit(1)

    for c in conditions:
        print(f"  {c['name']} ({c['type']}): {c['csv_path']}")

    # Step 2: Load trajectories
    print("\n--- Loading trajectories ---")
    conditions = load_all_trajectories(conditions)
    print(f"  Loaded {len(conditions)} trajectories")

    # Step 3: Generate plots
    print("\n--- Generating plots ---")
    plot_trajectories(conditions, output_dir, celltype_title)
    plot_final_bar(conditions, output_dir, celltype_title)
    plot_early_zoom(conditions, output_dir, celltype_title)
    hamming = plot_hamming_matrix(conditions, output_dir, celltype_title)
    plot_specificity_vs_target(conditions, output_dir, celltype_title)
    plot_target_vs_offtarget_traces(conditions, output_dir, celltype_title)

    # Step 4: Summary
    print_summary_table(conditions, celltype_title, hamming)
    save_summary_csv(conditions, output_dir, celltype)

    # Step 5: Baseline control check
    print("\n--- Baseline Control Check ---")
    baseline = [c for c in conditions if c["dir_name"] == "random_seed42"]
    if baseline:
        bl = baseline[0]
        # Look for reference in reproduce dirs (try both hyphen and underscore variants)
        celltype_clean = re.sub(r"[^a-z0-9]+", "_", celltype.lower()).strip("_")
        celltype_hyphen = celltype_clean.replace("_", "-")
        reproduce_patterns = [
            Path(f"results/reproduce-{celltype_hyphen}"),
            Path(f"results/reproduce-{celltype_clean}"),
            Path("results/reproduce-mhb"),
        ]
        ref_found = False
        for reproduce_dir in reproduce_patterns:
            reproduce_csvs = list(reproduce_dir.glob("evolved_promoter_*_single.csv")) if reproduce_dir.exists() else []
            if reproduce_csvs:
                ref_df = pd.read_csv(reproduce_csvs[0])
                ref_final = float(ref_df["Specificity"].iloc[-1])
                pct_diff = abs(bl["final_specificity"] - ref_final) / abs(ref_final) * 100
                print(f"  Seed 42 baseline: {bl['final_specificity']:.4f}")
                print(f"  Reference ({reproduce_dir}): {ref_final:.4f}")
                print(f"  Difference: {pct_diff:.1f}%")
                if pct_diff < 1:
                    print("  MATCH: Internal control passed (<1% difference)")
                elif pct_diff < 5:
                    print("  CLOSE: Within 5% of reference")
                else:
                    print(f"  WARNING: {pct_diff:.1f}% from reference")
                ref_found = True
                break
        if not ref_found:
            print("  No reference CSV found for baseline comparison")
    else:
        print("  No seed=42 baseline condition found")

    print("\nDone.")


if __name__ == "__main__":
    main()
