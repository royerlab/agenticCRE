#!/usr/bin/env python3
"""
Analyze benchmark results: Similarity-Weighted vs Simple Objective.

Loads trajectory CSVs from results/benchmark_similarity/ and produces:
1. Per-celltype trajectory plots (score, target_mean, background_mean, specificity gap)
2. Summary statistics table
3. Cross-celltype heatmap (celltypes x settings, colored by final specificity)

Usage:
    python scripts/run-ISM/analyze_benchmark_results.py
    python scripts/run-ISM/analyze_benchmark_results.py --results-dir results/benchmark_similarity
"""

import argparse
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend for HPC
import numpy as np
import pandas as pd

# ============================================================================
# Configuration
# ============================================================================

BENCHMARK_CELLTYPES = [
    "midbrain_hindbrain_boundary",
    "notochord",
    "head_mesenchyme",
    "otic_placode",
    "myotome",
]

CELLTYPE_LABELS = {
    "midbrain_hindbrain_boundary": "MHB (low)",
    "notochord": "Notochord (low)",
    "head_mesenchyme": "Head Mes. (med)",
    "otic_placode": "Otic (med)",
    "myotome": "Myotome (high)",
}

SETTINGS = ["A", "B", "C", "D"]

SETTING_LABELS = {
    "A": "Simple",
    "B": "SW p=1.0",
    "C": "SW p=2.0",
    "D": "SW p=2.0 λ=1.5",
}

SETTING_COLORS = {
    "A": "#1f77b4",  # blue
    "B": "#ff7f0e",  # orange
    "C": "#2ca02c",  # green
    "D": "#d62728",  # red
}


# ============================================================================
# Data Loading
# ============================================================================

def load_all_results(results_dir: Path) -> dict:
    """Load all benchmark results into structured dict."""
    data = {}

    for celltype in BENCHMARK_CELLTYPES:
        data[celltype] = {}
        for setting in SETTINGS:
            run_dir = results_dir / f"{celltype}_{setting}"

            if not run_dir.exists():
                print(f"  MISSING: {run_dir}")
                continue

            # Load trajectory
            traj_path = run_dir / "trajectory.csv"
            if traj_path.exists():
                traj = pd.read_csv(traj_path)
            else:
                print(f"  MISSING trajectory: {traj_path}")
                continue

            # Load summary
            summary_path = run_dir / "summary.json"
            summary = None
            if summary_path.exists():
                with open(summary_path) as f:
                    summary = json.load(f)

            data[celltype][setting] = {
                "trajectory": traj,
                "summary": summary,
                "run_dir": run_dir,
            }

    return data


# ============================================================================
# Plotting Functions
# ============================================================================

def plot_celltype_trajectories(data: dict, output_dir: Path):
    """Plot per-celltype comparison of settings (4-panel figure per celltype)."""
    for celltype in BENCHMARK_CELLTYPES:
        if celltype not in data or not data[celltype]:
            continue

        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        fig.suptitle(f"Optimization Trajectories: {CELLTYPE_LABELS.get(celltype, celltype)}",
                     fontsize=14, fontweight='bold')

        metrics = [
            ("specificity", "Score (Objective Value)"),
            ("target_mean", "Target Mean Activity"),
            ("background_mean", "Background Mean Activity"),
        ]

        for ax_idx, (metric, ylabel) in enumerate(metrics):
            ax = axes.flat[ax_idx]

            for setting in SETTINGS:
                if setting not in data[celltype]:
                    continue
                traj = data[celltype][setting]["trajectory"]
                if metric in traj.columns:
                    ax.plot(traj["round"], traj[metric],
                            label=SETTING_LABELS[setting],
                            color=SETTING_COLORS[setting],
                            linewidth=1.5)

            ax.set_xlabel("Iteration")
            ax.set_ylabel(ylabel)
            ax.legend(fontsize=8)
            ax.grid(True, alpha=0.3)

        # 4th panel: raw specificity gap (target - background)
        ax = axes.flat[3]
        for setting in SETTINGS:
            if setting not in data[celltype]:
                continue
            traj = data[celltype][setting]["trajectory"]
            if "target_mean" in traj.columns and "background_mean" in traj.columns:
                gap = traj["target_mean"] - traj["background_mean"]
                ax.plot(traj["round"], gap,
                        label=SETTING_LABELS[setting],
                        color=SETTING_COLORS[setting],
                        linewidth=1.5)

        ax.set_xlabel("Iteration")
        ax.set_ylabel("Raw Specificity Gap\n(target - background)")
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)

        plt.tight_layout()
        fig_path = output_dir / f"trajectories_{celltype}.png"
        fig.savefig(fig_path, dpi=150, bbox_inches='tight')
        plt.close(fig)
        print(f"  Saved: {fig_path}")


def create_summary_table(data: dict, output_dir: Path) -> pd.DataFrame:
    """Create summary statistics table."""
    rows = []

    for celltype in BENCHMARK_CELLTYPES:
        if celltype not in data:
            continue
        for setting in SETTINGS:
            if setting not in data[celltype]:
                continue

            traj = data[celltype][setting]["trajectory"]
            summary = data[celltype][setting].get("summary", {})

            # Get final values from trajectory
            final_row = traj.iloc[-1] if len(traj) > 0 else {}

            rows.append({
                "celltype": celltype,
                "celltype_label": CELLTYPE_LABELS.get(celltype, celltype),
                "setting": setting,
                "setting_label": SETTING_LABELS[setting],
                "final_score": final_row.get("specificity", np.nan),
                "final_target": final_row.get("target_mean", np.nan),
                "final_background": final_row.get("background_mean", np.nan),
                "final_gap": (final_row.get("target_mean", 0) -
                             final_row.get("background_mean", 0)),
                "num_iterations": len(traj),
                "converged": bool(final_row.get("converged", False)),
                "elapsed_min": summary.get("elapsed_seconds", 0) / 60 if summary else np.nan,
            })

    df = pd.DataFrame(rows)

    # Save table
    table_path = output_dir / "summary_table.csv"
    df.to_csv(table_path, index=False)
    print(f"  Saved: {table_path}")

    # Print summary
    print()
    print("=" * 90)
    print("BENCHMARK SUMMARY")
    print("=" * 90)

    # Pivot: show final_gap for each celltype x setting
    if len(df) > 0:
        pivot = df.pivot_table(
            index="celltype_label",
            columns="setting_label",
            values="final_gap",
            aggfunc="first"
        )
        print()
        print("Final Specificity Gap (target - background):")
        print(pivot.to_string(float_format="%.4f"))
        print()

        # Compute improvement % over baseline (setting A)
        for celltype in BENCHMARK_CELLTYPES:
            ct_label = CELLTYPE_LABELS.get(celltype, celltype)
            baseline = df[(df["celltype"] == celltype) & (df["setting"] == "A")]["final_gap"].values
            if len(baseline) == 0:
                continue
            baseline_val = baseline[0]

            improvements = []
            for setting in ["B", "C", "D"]:
                val = df[(df["celltype"] == celltype) & (df["setting"] == setting)]["final_gap"].values
                if len(val) > 0 and baseline_val != 0:
                    pct = (val[0] - baseline_val) / abs(baseline_val) * 100
                    improvements.append(f"{SETTING_LABELS[setting]}: {pct:+.1f}%")

            if improvements:
                print(f"  {ct_label}: {', '.join(improvements)}")

    print()

    return df


def plot_heatmap(data: dict, output_dir: Path):
    """Plot cross-celltype heatmap of final specificity gap."""
    # Build matrix
    matrix = []
    ct_labels = []
    for celltype in BENCHMARK_CELLTYPES:
        if celltype not in data:
            continue
        row = []
        for setting in SETTINGS:
            if setting in data[celltype]:
                traj = data[celltype][setting]["trajectory"]
                if len(traj) > 0:
                    final = traj.iloc[-1]
                    gap = final.get("target_mean", 0) - final.get("background_mean", 0)
                    row.append(gap)
                else:
                    row.append(np.nan)
            else:
                row.append(np.nan)
        matrix.append(row)
        ct_labels.append(CELLTYPE_LABELS.get(celltype, celltype))

    if not matrix:
        print("  No data for heatmap")
        return

    matrix = np.array(matrix)
    setting_labels = [SETTING_LABELS[s] for s in SETTINGS]

    fig, ax = plt.subplots(figsize=(8, 6))
    im = ax.imshow(matrix, cmap='RdYlGn', aspect='auto')

    ax.set_xticks(range(len(setting_labels)))
    ax.set_xticklabels(setting_labels, rotation=45, ha='right')
    ax.set_yticks(range(len(ct_labels)))
    ax.set_yticklabels(ct_labels)

    # Annotate cells
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            val = matrix[i, j]
            if not np.isnan(val):
                ax.text(j, i, f"{val:.2f}", ha='center', va='center',
                       fontsize=10, fontweight='bold',
                       color='white' if val < matrix[~np.isnan(matrix)].mean() else 'black')

    plt.colorbar(im, label="Specificity Gap (target - background)")
    ax.set_title("Final Specificity Gap: Celltypes x Settings", fontweight='bold')

    plt.tight_layout()
    fig_path = output_dir / "heatmap_specificity.png"
    fig.savefig(fig_path, dpi=150, bbox_inches='tight')
    plt.close(fig)
    print(f"  Saved: {fig_path}")


# ============================================================================
# Main
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Analyze benchmark results for similarity-weighted objective"
    )
    parser.add_argument(
        "--results-dir",
        type=str,
        default=None,
        help="Path to benchmark results directory"
    )
    args = parser.parse_args()

    repo_root = Path(__file__).parent.parent.parent
    results_dir = Path(args.results_dir) if args.results_dir else repo_root / "results" / "benchmark_similarity"

    if not results_dir.exists():
        print(f"Results directory not found: {results_dir}")
        print("Run the benchmark first: sbatch scripts/run-ISM/submit_benchmark_similarity.sh")
        sys.exit(1)

    # Create output directory for figures
    output_dir = results_dir / "analysis"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("BENCHMARK ANALYSIS: Similarity-Weighted vs Simple Objective")
    print("=" * 80)
    print()

    # Load data
    print("Loading results...")
    data = load_all_results(results_dir)

    n_loaded = sum(len(settings) for settings in data.values())
    print(f"  Loaded {n_loaded}/{len(BENCHMARK_CELLTYPES) * len(SETTINGS)} runs")
    print()

    if n_loaded == 0:
        print("No results found. Exiting.")
        sys.exit(1)

    # Generate plots
    print("Generating trajectory plots...")
    plot_celltype_trajectories(data, output_dir)
    print()

    # Summary table
    print("Creating summary table...")
    summary_df = create_summary_table(data, output_dir)

    # Heatmap
    print("Generating heatmap...")
    plot_heatmap(data, output_dir)
    print()

    print("=" * 80)
    print(f"Analysis complete. Output: {output_dir}")
    print("=" * 80)


if __name__ == "__main__":
    main()
