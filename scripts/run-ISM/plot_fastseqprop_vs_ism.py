#!/usr/bin/env python3
"""
Plot FastSeqProp vs ISM trajectory comparisons for MHB and adaxial cell.

Generates:
1. Figure 1 (2x2): Wall-time-based comparison (MHB left, adaxial right)
   - Top row: Target mean & background mean vs wall time
   - Bottom row: Specificity score vs wall time
2. Figure 2 (2x2): Iteration-based comparison (same layout)
3. Figure 3: Summary bar chart (final score, edits, wall time)

Usage:
    python scripts/run-ISM/plot_fastseqprop_vs_ism.py
"""

import matplotlib
matplotlib.use('Agg')

import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import json
import os
import sys
from pathlib import Path

# ── File paths ──────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).parent.parent.parent
OBJ_FUNCTIONS_ROOT = Path(
    "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-obj-functions"
)

TRAJECTORIES = {
    "mhb_ism": OBJ_FUNCTIONS_ROOT / "results" / "mhb_log_gap" / "trajectory.csv",
    "mhb_fsp": REPO_ROOT / "results" / "fastseqprop_mhb" / "trajectory.csv",
    "adaxial_ism": REPO_ROOT / "results" / "adaxial_log_gap" / "trajectory.csv",
    "adaxial_fsp": REPO_ROOT / "results" / "fastseqprop_adaxial" / "trajectory.csv",
}

SUMMARIES = {
    "mhb_fsp": REPO_ROOT / "results" / "fastseqprop_mhb" / "summary.json",
    "adaxial_fsp": REPO_ROOT / "results" / "fastseqprop_adaxial" / "summary.json",
    "adaxial_ism": REPO_ROOT / "results" / "adaxial_log_gap" / "summary.json",
}

OUT_DIR = REPO_ROOT / "results"


def load_trajectory(path, label):
    """Load trajectory CSV and normalize columns to lowercase."""
    df = pd.read_csv(path)
    df.columns = [c.lower() for c in df.columns]
    print(f"  {label}: {len(df)} rows, columns={list(df.columns)}")
    return df


def normalize_ism(df):
    """Normalize ISM trajectory to common schema.

    ISM columns: round, specificity, target_mean, background_mean, time_elapsed
    Returns: iteration, score, target_mean, background_mean, time_elapsed

    Round 0 is the UNMUTATED seed, which the producer writes so a consumer can
    see the true starting point. It is not a step of the search, and
    plot_summary_bars takes an idxmax over `score`, so on a declining
    trajectory the seed would be reported as the ISM arm's best. FastSeqProp
    goes through normalize_fsp and has no `round` column.
    """
    if "round" in df.columns:
        df = df[pd.to_numeric(df["round"], errors="coerce") != 0]
    return pd.DataFrame({
        'iteration': df['round'],
        'score': df['specificity'],
        'target_mean': df['target_mean'],
        'background_mean': df['background_mean'],
        'time_elapsed': df['time_elapsed'],
    })


def normalize_fsp(df):
    """Normalize FastSeqProp trajectory to common schema.

    FSP columns: step, hard_score, target_mean, background_mean, time_elapsed
    Returns: iteration, score, target_mean, background_mean, time_elapsed
    """
    return pd.DataFrame({
        'iteration': df['step'],
        'score': df['hard_score'],
        'target_mean': df['target_mean'],
        'background_mean': df['background_mean'],
        'time_elapsed': df['time_elapsed'],
    })


def plot_walltime_comparison(data, output_path):
    """Figure 1: Wall-time-based 2x2 comparison."""
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle(
        "FastSeqProp vs ISM: Wall-Time Comparison (log_gap objective)",
        fontsize=15, fontweight="bold", y=0.98,
    )

    celltypes = [
        ("MHB @ 16hpf", "mhb"),
        ("Adaxial Cell @ 16hpf", "adaxial"),
    ]

    colors = {"ism": "#1f77b4", "fsp": "#d62728"}
    labels = {"ism": "ISM (greedy)", "fsp": "FastSeqProp (gradient)"}
    linestyles = {"ism": "-", "fsp": "-"}

    for col_idx, (ct_label, ct_key) in enumerate(celltypes):
        ism_df = data.get(f"{ct_key}_ism")
        fsp_df = data.get(f"{ct_key}_fsp")

        # Top row: Target mean & background mean
        ax_top = axes[0, col_idx]
        if ism_df is not None:
            t = ism_df['time_elapsed'] / 60  # minutes
            ax_top.plot(t, ism_df['target_mean'], color=colors['ism'],
                        ls='-', lw=2, label=f"{labels['ism']} — target")
            ax_top.plot(t, ism_df['background_mean'], color=colors['ism'],
                        ls=':', lw=2, label=f"{labels['ism']} — background")
        if fsp_df is not None:
            t = fsp_df['time_elapsed'] / 60
            ax_top.plot(t, fsp_df['target_mean'], color=colors['fsp'],
                        ls='-', lw=2, label=f"{labels['fsp']} — target")
            ax_top.plot(t, fsp_df['background_mean'], color=colors['fsp'],
                        ls=':', lw=2, label=f"{labels['fsp']} — background")

        ax_top.set_title(f"{ct_label}", fontsize=12, fontweight="bold")
        ax_top.set_ylabel("Predicted Activity", fontsize=11)
        ax_top.legend(fontsize=8, loc="best")

        # Bottom row: Score vs wall time
        ax_bot = axes[1, col_idx]
        if ism_df is not None:
            t = ism_df['time_elapsed'] / 60
            ax_bot.plot(t, ism_df['score'], color=colors['ism'],
                        ls='-', lw=2, label=labels['ism'])
        if fsp_df is not None:
            t = fsp_df['time_elapsed'] / 60
            ax_bot.plot(t, fsp_df['score'], color=colors['fsp'],
                        ls='-', lw=2, label=labels['fsp'])

        ax_bot.set_xlabel("Wall Time (minutes)", fontsize=11)
        ax_bot.set_ylabel("Log-Gap Score", fontsize=11)
        ax_bot.legend(fontsize=9, loc="best")

    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(output_path, dpi=200, bbox_inches="tight", facecolor="white")
    print(f"Saved wall-time comparison -> {output_path}")
    plt.close(fig)


def plot_iteration_comparison(data, output_path):
    """Figure 2: Iteration-based 2x2 comparison."""
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle(
        "FastSeqProp vs ISM: Iteration-Based Comparison (log_gap objective)",
        fontsize=15, fontweight="bold", y=0.98,
    )

    celltypes = [
        ("MHB @ 16hpf", "mhb"),
        ("Adaxial Cell @ 16hpf", "adaxial"),
    ]

    colors = {"ism": "#1f77b4", "fsp": "#d62728"}
    labels = {"ism": "ISM (greedy)", "fsp": "FastSeqProp (gradient)"}

    for col_idx, (ct_label, ct_key) in enumerate(celltypes):
        ism_df = data.get(f"{ct_key}_ism")
        fsp_df = data.get(f"{ct_key}_fsp")

        # Top row: Target mean & background mean
        ax_top = axes[0, col_idx]
        if ism_df is not None:
            ax_top.plot(ism_df['iteration'], ism_df['target_mean'],
                        color=colors['ism'], ls='-', lw=2,
                        label=f"{labels['ism']} — target")
            ax_top.plot(ism_df['iteration'], ism_df['background_mean'],
                        color=colors['ism'], ls=':', lw=2,
                        label=f"{labels['ism']} — background")
        if fsp_df is not None:
            ax_top.plot(fsp_df['iteration'], fsp_df['target_mean'],
                        color=colors['fsp'], ls='-', lw=2,
                        label=f"{labels['fsp']} — target")
            ax_top.plot(fsp_df['iteration'], fsp_df['background_mean'],
                        color=colors['fsp'], ls=':', lw=2,
                        label=f"{labels['fsp']} — background")

        ax_top.set_title(f"{ct_label}", fontsize=12, fontweight="bold")
        ax_top.set_ylabel("Predicted Activity", fontsize=11)
        ax_top.legend(fontsize=8, loc="best")

        # Bottom row: Score vs iteration
        ax_bot = axes[1, col_idx]
        if ism_df is not None:
            ax_bot.plot(ism_df['iteration'], ism_df['score'],
                        color=colors['ism'], ls='-', lw=2, label=labels['ism'])
        if fsp_df is not None:
            ax_bot.plot(fsp_df['iteration'], fsp_df['score'],
                        color=colors['fsp'], ls='-', lw=2, label=labels['fsp'])

        ax_bot.set_xlabel("Iteration (ISM round / FSP step)", fontsize=11)
        ax_bot.set_ylabel("Log-Gap Score", fontsize=11)
        ax_bot.legend(fontsize=9, loc="best")

    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(output_path, dpi=200, bbox_inches="tight", facecolor="white")
    print(f"Saved iteration comparison -> {output_path}")
    plt.close(fig)


def plot_summary_bars(data, output_path):
    """Figure 3: Summary bar chart with final score, edits, wall time."""
    # Collect final metrics for each trajectory
    metrics = {}
    for key, df in data.items():
        if df is None:
            continue
        best_idx = df['score'].idxmax()
        metrics[key] = {
            'score': df.loc[best_idx, 'score'],
            'target_mean': df.loc[best_idx, 'target_mean'],
            'background_mean': df.loc[best_idx, 'background_mean'],
            'wall_time_min': df['time_elapsed'].iloc[-1] / 60,
        }

    if len(metrics) == 0:
        print("No data available for summary bars.")
        return

    # Also load n_edits from summary.json where available
    for key, path in SUMMARIES.items():
        if path.exists() and key in metrics:
            with open(path) as f:
                s = json.load(f)
            metrics[key]['n_edits'] = s.get('n_edits', None)

    # For MHB ISM, compute n_edits from trajectory if no summary
    for key in metrics:
        if 'n_edits' not in metrics[key]:
            metrics[key]['n_edits'] = None

    # Build arrays for plotting
    labels_map = {
        'mhb_ism': 'MHB\nISM',
        'mhb_fsp': 'MHB\nFastSeqProp',
        'adaxial_ism': 'Adaxial\nISM',
        'adaxial_fsp': 'Adaxial\nFastSeqProp',
    }
    # Maintain display order
    order = ['mhb_ism', 'mhb_fsp', 'adaxial_ism', 'adaxial_fsp']
    present = [k for k in order if k in metrics]

    bar_labels = [labels_map[k] for k in present]
    scores = [metrics[k]['score'] for k in present]
    wall_times = [metrics[k]['wall_time_min'] for k in present]
    bar_colors = []
    for k in present:
        if 'ism' in k:
            bar_colors.append('#1f77b4')
        else:
            bar_colors.append('#d62728')

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle(
        "FastSeqProp vs ISM: Summary",
        fontsize=14, fontweight="bold", y=1.02,
    )

    x = np.arange(len(present))
    width = 0.6

    # Panel 1: Final log-gap score
    axes[0].bar(x, scores, width, color=bar_colors, edgecolor='black', linewidth=0.5)
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(bar_labels, fontsize=10)
    axes[0].set_ylabel("Best Log-Gap Score", fontsize=11)
    axes[0].set_title("Best Specificity Score", fontsize=12, fontweight="bold")
    for i, v in enumerate(scores):
        axes[0].text(i, v + 0.01 * max(scores), f"{v:.3f}", ha='center', fontsize=9)

    # Panel 2: Wall time
    axes[1].bar(x, wall_times, width, color=bar_colors, edgecolor='black', linewidth=0.5)
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(bar_labels, fontsize=10)
    axes[1].set_ylabel("Wall Time (minutes)", fontsize=11)
    axes[1].set_title("Total Wall Time", fontsize=12, fontweight="bold")
    for i, v in enumerate(wall_times):
        axes[1].text(i, v + 0.5, f"{v:.1f}", ha='center', fontsize=9)

    fig.tight_layout()
    fig.savefig(output_path, dpi=200, bbox_inches="tight", facecolor="white")
    print(f"Saved summary bar chart -> {output_path}")
    plt.close(fig)


def main():
    try:
        plt.style.use("seaborn-v0_8-whitegrid")
    except OSError:
        try:
            plt.style.use("seaborn-whitegrid")
        except OSError:
            pass

    print("Loading trajectories...")
    data = {}

    for key, path in TRAJECTORIES.items():
        if path.exists():
            df = load_trajectory(path, key)
            if 'round' in df.columns:
                data[key] = normalize_ism(df)
            elif 'step' in df.columns:
                data[key] = normalize_fsp(df)
            else:
                print(f"  WARNING: Unknown format for {key}, skipping")
        else:
            print(f"  {key}: NOT FOUND at {path}")

    if len(data) == 0:
        print("ERROR: No trajectory files found. Run the optimization jobs first.")
        sys.exit(1)

    print(f"\nLoaded {len(data)}/{len(TRAJECTORIES)} trajectories")

    # Generate figures
    print("\nGenerating figures...")
    plot_walltime_comparison(data, OUT_DIR / "fastseqprop_comparison_walltime.png")
    plot_iteration_comparison(data, OUT_DIR / "fastseqprop_comparison_iteration.png")
    plot_summary_bars(data, OUT_DIR / "fastseqprop_summary.png")

    # Print summary table
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"{'Trajectory':<25s} {'Best Score':>12s} {'Target':>10s} {'Background':>12s} {'Time (min)':>12s}")
    print("-" * 73)
    for key in ['mhb_ism', 'mhb_fsp', 'adaxial_ism', 'adaxial_fsp']:
        if key in data:
            df = data[key]
            best_idx = df['score'].idxmax()
            print(
                f"  {key:<23s} "
                f"{df.loc[best_idx, 'score']:>12.4f} "
                f"{df.loc[best_idx, 'target_mean']:>10.4f} "
                f"{df.loc[best_idx, 'background_mean']:>12.4f} "
                f"{df['time_elapsed'].iloc[-1] / 60:>12.1f}"
            )
        else:
            print(f"  {key:<23s} {'(missing)':>12s}")
    print("=" * 80)


if __name__ == "__main__":
    main()
