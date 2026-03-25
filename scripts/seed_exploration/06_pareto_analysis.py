#!/usr/bin/env python3
"""
Pareto front analysis of seed exploration results.

Explores whether ISM-designed sequences exhibit Pareto optimality trade-offs:
  - Target expression vs Specificity
  - Target expression vs Off-target suppression
  - Log-gap vs Target expression

Generates:
  1. Target vs Background scatter with iso-specificity lines + Pareto front
  2. Trajectory paths through Target × Background space
  3. Multi-metric Pareto: Target vs gap, log_gap, ratio
  4. Cross-cell-type comparison (normalized)
  5. Pareto dominance statistics

Usage:
    python scripts/seed_exploration/06_pareto_analysis.py

    # Custom output directory
    python scripts/seed_exploration/06_pareto_analysis.py \
        --output-dir results/pareto-analysis
"""

import argparse
import os
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

COLOR_RANDOM = "#2196F3"
COLOR_ENDOGENOUS = "#E53935"
COLOR_MHB = "#1565C0"
COLOR_ADAXIAL = "#E65100"

# Results directories (relative to repo root)
RESULTS_DIRS = {
    "mhb": [
        "results/seed-exploration-mhb",
        "results/seed-exploration-midbrain_hindbrain_boundary-extended-seeds",
    ],
    "adaxial": [
        "results/seed-exploration-adaxial_cell",
    ],
}


def parse_args():
    parser = argparse.ArgumentParser(description="Pareto front analysis of seed exploration")
    parser.add_argument(
        "--output-dir",
        default="results/pareto-analysis",
        help="Output directory for figures (default: results/pareto-analysis)",
    )
    parser.add_argument(
        "--repo-root",
        default=None,
        help="Repository root (auto-detected if not provided)",
    )
    return parser.parse_args()


def find_repo_root():
    """Find repository root by looking for .git directory."""
    path = Path(__file__).resolve()
    for parent in [path] + list(path.parents):
        if (parent / ".git").exists():
            return parent
    return Path.cwd()


def discover_conditions(results_dir):
    """Discover all condition directories in a results dir."""
    conditions = []
    results_path = Path(results_dir)
    if not results_path.exists():
        return conditions

    for d in sorted(results_path.iterdir()):
        if not d.is_dir() or d.name in ("logs", "figures", "figures_combined"):
            continue

        csvs = list(d.glob("evolved_promoter_*_single.csv"))
        if not csvs:
            continue

        csv_path = csvs[0]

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
            "name": d.name,
            "type": cond_type,
            "label": label,
            "csv_path": str(csv_path),
        })

    return conditions


def load_all_data(repo_root):
    """Load all trajectory data for all cell types."""
    all_data = {}

    for celltype, dirs in RESULTS_DIRS.items():
        conditions = []
        for rel_dir in dirs:
            abs_dir = repo_root / rel_dir
            conditions.extend(discover_conditions(abs_dir))

        # Deduplicate by name
        seen = set()
        unique = []
        for c in conditions:
            if c["name"] not in seen:
                seen.add(c["name"])
                unique.append(c)
        conditions = unique

        # Load trajectories
        for cond in conditions:
            try:
                df = pd.read_csv(cond["csv_path"])
                cond["trajectory"] = df
                cond["final_round"] = int(df["Round"].iloc[-1])
                cond["final_specificity"] = float(df["Specificity"].iloc[-1])
                cond["target_mean"] = float(df["Target_Mean"].iloc[-1])
                cond["background_mean"] = float(df["Background_Mean"].iloc[-1])
                cond["final_sequence"] = df["Current_Element"].iloc[-1]

                # Derived metrics
                t, b = cond["target_mean"], cond["background_mean"]
                cond["log_gap"] = np.log(t / b) if b > 0 else float("inf")
                cond["ratio"] = t / b if b > 0 else float("inf")
                cond["fold_change_target"] = t / float(df["Target_Mean"].iloc[0])

                # Per-round derived metrics
                df["log_gap"] = np.log(df["Target_Mean"] / df["Background_Mean"].clip(lower=1e-6))
                df["ratio"] = df["Target_Mean"] / df["Background_Mean"].clip(lower=1e-6)
                cond["trajectory"] = df

            except Exception as e:
                print(f"  ERROR loading {cond['name']}: {e}")
                cond["trajectory"] = None

        all_data[celltype] = [c for c in conditions if c["trajectory"] is not None]
        print(f"  {celltype}: loaded {len(all_data[celltype])} conditions")

    return all_data


def compute_pareto_front(points, maximize_x=True, maximize_y=True):
    """
    Compute 2D Pareto front indices.

    Args:
        points: Nx2 array of (x, y) values
        maximize_x: True if higher x is better
        maximize_y: True if higher y is better

    Returns:
        Array of indices on the Pareto front, sorted by x
    """
    n = len(points)
    is_pareto = np.ones(n, dtype=bool)

    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            # Check if j dominates i
            xi, yi = points[i]
            xj, yj = points[j]

            if maximize_x and maximize_y:
                if xj >= xi and yj >= yi and (xj > xi or yj > yi):
                    is_pareto[i] = False
                    break
            elif maximize_x and not maximize_y:
                if xj >= xi and yj <= yi and (xj > xi or yj < yi):
                    is_pareto[i] = False
                    break
            elif not maximize_x and maximize_y:
                if xj <= xi and yj >= yi and (xj < xi or yj > yi):
                    is_pareto[i] = False
                    break
            else:
                if xj <= xi and yj <= yi and (xj < xi or yj < yi):
                    is_pareto[i] = False
                    break

    pareto_idx = np.where(is_pareto)[0]
    # Sort by x for line plotting
    pareto_idx = pareto_idx[np.argsort(points[pareto_idx, 0])]
    return pareto_idx


# ---------------------------------------------------------------------------
# Plot functions
# ---------------------------------------------------------------------------


def plot_target_vs_background(conditions, output_dir, celltype_title, celltype_key):
    """
    Plot 1: Target vs Background scatter with iso-specificity lines and Pareto front.

    In this space:
      - X = Target_Mean (want HIGH)
      - Y = Background_Mean (want LOW)
      - Pareto front = upper-left boundary (high target, low background)
      - Iso-specificity = diagonal lines (Target - Background = constant)
    """
    fig, ax = plt.subplots(figsize=(10, 8))

    targets = np.array([c["target_mean"] for c in conditions])
    backgrounds = np.array([c["background_mean"] for c in conditions])

    # Iso-specificity lines
    spec_values = np.arange(0, np.max(targets) + 1, 0.5)
    t_range = np.linspace(min(targets) * 0.8, max(targets) * 1.1, 100)
    for sv in spec_values:
        bg_line = t_range - sv
        valid = bg_line >= 0
        if any(valid):
            ax.plot(t_range[valid], bg_line[valid], color="gray", alpha=0.15,
                    linestyle=":", linewidth=0.8)
            # Label some lines
            if sv > 0 and sv % 1.0 == 0:
                label_x = min(max(targets) * 1.05, t_range[valid][-1])
                label_y = label_x - sv
                if label_y > 0 and label_y < max(backgrounds) * 1.2:
                    ax.text(label_x, label_y, f"gap={sv:.0f}", fontsize=7,
                            color="gray", alpha=0.5, ha="left", va="bottom")

    # Pareto front (maximize target, minimize background)
    points = np.column_stack([targets, backgrounds])
    pareto_idx = compute_pareto_front(points, maximize_x=True, maximize_y=False)

    if len(pareto_idx) > 1:
        sorted_pareto = pareto_idx[np.argsort(targets[pareto_idx])]
        ax.plot(targets[sorted_pareto], backgrounds[sorted_pareto],
                color="#4CAF50", linewidth=2.5, alpha=0.6, linestyle="-",
                zorder=3, label="Pareto front")
        # Fill the dominated region
        ax.fill_between(
            targets[sorted_pareto], backgrounds[sorted_pareto],
            max(backgrounds) * 1.1,
            alpha=0.05, color="#4CAF50",
        )

    # Scatter points
    for i, cond in enumerate(conditions):
        color = COLOR_RANDOM if cond["type"] == "random" else COLOR_ENDOGENOUS
        marker = "o" if cond["type"] == "random" else "s"
        edge = "#4CAF50" if i in pareto_idx else "white"
        edge_lw = 2.0 if i in pareto_idx else 0.5

        ax.scatter(
            cond["target_mean"], cond["background_mean"],
            color=color, marker=marker, s=100, alpha=0.85,
            edgecolors=edge, linewidths=edge_lw, zorder=5,
        )
        # Label
        offset_x, offset_y = 8, -8
        ax.annotate(
            cond["label"],
            (cond["target_mean"], cond["background_mean"]),
            textcoords="offset points", xytext=(offset_x, offset_y),
            fontsize=8, alpha=0.8,
        )

    # Arrow indicating Pareto-optimal direction
    ax.annotate(
        "Pareto optimal\n(high target,\nlow off-target)",
        xy=(max(targets) * 0.95, min(backgrounds) * 0.9),
        fontsize=9, fontweight="bold", color="#4CAF50", alpha=0.7,
        ha="center", va="center",
        bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#4CAF50", alpha=0.8),
    )

    ax.set_xlabel("Target Mean Expression", fontsize=13)
    ax.set_ylabel("Background Mean Expression (off-target)", fontsize=13)
    ax.set_title(f"{celltype_title}: Target vs Off-Target Expression\n(Pareto front = high target, low off-target)",
                 fontsize=14)

    # Legend
    legend_elements = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=COLOR_RANDOM,
               markersize=10, label="Random seed"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor=COLOR_ENDOGENOUS,
               markersize=10, label="Endogenous"),
        Line2D([0], [0], color="#4CAF50", linewidth=2.5, label="Pareto front"),
    ]
    ax.legend(handles=legend_elements, fontsize=10, loc="upper left")
    ax.grid(True, alpha=0.2)

    plt.tight_layout()
    outpath = os.path.join(output_dir, f"01_pareto_target_vs_background_{celltype_key}.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")

    return pareto_idx


def plot_trajectories_2d(conditions, output_dir, celltype_title, celltype_key):
    """
    Plot 2: Trajectory paths through Target × Background space.

    Shows how each seed navigates the expression landscape over 100 rounds.
    """
    fig, ax = plt.subplots(figsize=(10, 8))

    # Iso-specificity reference
    all_targets = np.concatenate([c["trajectory"]["Target_Mean"].values for c in conditions])
    t_range = np.linspace(0, max(all_targets) * 1.1, 100)
    for sv in [0.5, 1.0, 2.0, 3.0, 5.0]:
        bg_line = t_range - sv
        valid = bg_line >= 0
        if any(valid):
            ax.plot(t_range[valid], bg_line[valid], color="gray", alpha=0.1,
                    linestyle=":", linewidth=0.8)

    for cond in conditions:
        df = cond["trajectory"]
        color = COLOR_RANDOM if cond["type"] == "random" else COLOR_ENDOGENOUS
        alpha = 0.6

        # Plot trajectory as line with arrow
        ax.plot(
            df["Target_Mean"], df["Background_Mean"],
            color=color, alpha=alpha, linewidth=1.2, zorder=3,
        )

        # Start marker (round 1)
        ax.scatter(
            df["Target_Mean"].iloc[0], df["Background_Mean"].iloc[0],
            color=color, marker="^", s=30, alpha=0.4, zorder=4,
        )

        # End marker (final round) — larger
        marker = "o" if cond["type"] == "random" else "s"
        ax.scatter(
            df["Target_Mean"].iloc[-1], df["Background_Mean"].iloc[-1],
            color=color, marker=marker, s=80, alpha=0.9,
            edgecolors="white", linewidths=0.5, zorder=5,
        )

        # Label end point
        ax.annotate(
            cond["label"],
            (df["Target_Mean"].iloc[-1], df["Background_Mean"].iloc[-1]),
            textcoords="offset points", xytext=(6, -6),
            fontsize=7, alpha=0.7,
        )

    ax.set_xlabel("Target Mean Expression", fontsize=13)
    ax.set_ylabel("Background Mean Expression", fontsize=13)
    ax.set_title(
        f"{celltype_title}: Optimization Trajectories in Expression Space\n"
        f"(triangle=start, circle/square=final)",
        fontsize=13,
    )

    legend_elements = [
        Line2D([0], [0], marker="^", color="w", markerfacecolor=COLOR_RANDOM,
               markersize=8, label="Start (random)"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=COLOR_RANDOM,
               markersize=10, label="Final (random)"),
        Line2D([0], [0], marker="^", color="w", markerfacecolor=COLOR_ENDOGENOUS,
               markersize=8, label="Start (endogenous)"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor=COLOR_ENDOGENOUS,
               markersize=10, label="Final (endogenous)"),
    ]
    ax.legend(handles=legend_elements, fontsize=9, loc="upper left")
    ax.grid(True, alpha=0.2)

    plt.tight_layout()
    outpath = os.path.join(output_dir, f"02_trajectory_paths_{celltype_key}.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def plot_multi_metric_pareto(conditions, output_dir, celltype_title, celltype_key):
    """
    Plot 3: Target expression vs multiple specificity metrics.

    Three subplots:
      a) Target vs Gap (Specificity = Target - Background)
      b) Target vs Log-gap (log(Target/Background))
      c) Target vs Ratio (Target/Background)
    """
    fig, axes = plt.subplots(1, 3, figsize=(18, 6))

    metrics = [
        ("final_specificity", "Specificity (gap)", "Gap = T - B"),
        ("log_gap", "Log-gap", "log(T / B)"),
        ("ratio", "Fold enrichment", "T / B"),
    ]

    for ax, (metric_key, ylabel, metric_label) in zip(axes, metrics):
        targets = np.array([c["target_mean"] for c in conditions])
        metric_vals = np.array([c[metric_key] for c in conditions])

        # Pareto front (maximize both)
        points = np.column_stack([targets, metric_vals])
        pareto_idx = compute_pareto_front(points, maximize_x=True, maximize_y=True)

        if len(pareto_idx) > 1:
            sorted_pareto = pareto_idx[np.argsort(targets[pareto_idx])]
            ax.plot(targets[sorted_pareto], metric_vals[sorted_pareto],
                    color="#4CAF50", linewidth=2, alpha=0.5, linestyle="-", zorder=3)

        # Scatter
        for i, cond in enumerate(conditions):
            color = COLOR_RANDOM if cond["type"] == "random" else COLOR_ENDOGENOUS
            marker = "o" if cond["type"] == "random" else "s"
            edge = "#4CAF50" if i in pareto_idx else "white"
            edge_lw = 2.0 if i in pareto_idx else 0.5

            ax.scatter(
                cond["target_mean"], cond[metric_key],
                color=color, marker=marker, s=80, alpha=0.8,
                edgecolors=edge, linewidths=edge_lw, zorder=5,
            )
            ax.annotate(
                cond["label"],
                (cond["target_mean"], cond[metric_key]),
                textcoords="offset points", xytext=(6, 4),
                fontsize=7, alpha=0.7,
            )

        # Correlation
        r = np.corrcoef(targets, metric_vals)[0, 1]
        ax.text(
            0.05, 0.95, f"r = {r:.3f}",
            transform=ax.transAxes, fontsize=11, fontweight="bold",
            va="top", ha="left",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="lightyellow", alpha=0.8),
        )

        ax.set_xlabel("Target Expression", fontsize=11)
        ax.set_ylabel(ylabel, fontsize=11)
        ax.set_title(metric_label, fontsize=12)
        ax.grid(True, alpha=0.2)

    fig.suptitle(f"{celltype_title}: Target Expression vs Specificity Metrics", fontsize=14, y=1.02)

    # Shared legend
    legend_elements = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=COLOR_RANDOM,
               markersize=8, label="Random"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor=COLOR_ENDOGENOUS,
               markersize=8, label="Endogenous"),
        Line2D([0], [0], color="#4CAF50", linewidth=2, label="Pareto front"),
    ]
    fig.legend(handles=legend_elements, loc="lower center", ncol=3, fontsize=10,
               bbox_to_anchor=(0.5, -0.05))

    plt.tight_layout()
    outpath = os.path.join(output_dir, f"03_multi_metric_pareto_{celltype_key}.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def plot_cross_celltype(all_data, output_dir):
    """
    Plot 4: Cross-cell-type comparison in normalized space.

    Normalizes Target and Background to [0,1] within each cell type,
    then overlays both to see if the trade-off structure is universal.
    """
    fig, axes = plt.subplots(1, 2, figsize=(16, 7))

    celltype_colors = {"mhb": COLOR_MHB, "adaxial": COLOR_ADAXIAL}
    celltype_labels = {"mhb": "MHB (moderate difficulty)", "adaxial": "Adaxial (easy)"}

    # Left: raw values
    ax = axes[0]
    for celltype, conditions in all_data.items():
        color = celltype_colors[celltype]
        for cond in conditions:
            marker = "o" if cond["type"] == "random" else "s"
            ax.scatter(
                cond["target_mean"], cond["background_mean"],
                color=color, marker=marker, s=60, alpha=0.7,
                edgecolors="white", linewidths=0.5,
            )
    ax.set_xlabel("Target Expression", fontsize=12)
    ax.set_ylabel("Background Expression", fontsize=12)
    ax.set_title("Raw Expression Values", fontsize=13)
    ax.grid(True, alpha=0.2)

    # Diagonal reference (T=B, specificity=0)
    lim = max(ax.get_xlim()[1], ax.get_ylim()[1])
    ax.plot([0, lim], [0, lim], "k--", alpha=0.2, label="T = B (zero specificity)")
    ax.legend(fontsize=9)

    # Right: normalized
    ax = axes[1]
    for celltype, conditions in all_data.items():
        color = celltype_colors[celltype]
        targets = np.array([c["target_mean"] for c in conditions])
        backgrounds = np.array([c["background_mean"] for c in conditions])

        # Min-max normalize within cell type
        t_norm = (targets - targets.min()) / (targets.max() - targets.min() + 1e-8)
        b_norm = (backgrounds - backgrounds.min()) / (backgrounds.max() - backgrounds.min() + 1e-8)

        for i, cond in enumerate(conditions):
            marker = "o" if cond["type"] == "random" else "s"
            ax.scatter(
                t_norm[i], b_norm[i],
                color=color, marker=marker, s=60, alpha=0.7,
                edgecolors="white", linewidths=0.5,
            )

    ax.set_xlabel("Normalized Target Expression", fontsize=12)
    ax.set_ylabel("Normalized Background Expression", fontsize=12)
    ax.set_title("Min-Max Normalized (within cell type)", fontsize=13)
    ax.grid(True, alpha=0.2)
    ax.plot([0, 1], [0, 1], "k--", alpha=0.2)

    # Shared legend
    legend_elements = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=COLOR_MHB,
               markersize=10, label="MHB random"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor=COLOR_MHB,
               markersize=10, label="MHB endogenous"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=COLOR_ADAXIAL,
               markersize=10, label="Adaxial random"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor=COLOR_ADAXIAL,
               markersize=10, label="Adaxial endogenous"),
    ]
    fig.legend(handles=legend_elements, loc="lower center", ncol=4, fontsize=10,
               bbox_to_anchor=(0.5, -0.02))

    fig.suptitle("Cross-Cell-Type Expression Landscape", fontsize=14, y=1.02)

    plt.tight_layout()
    outpath = os.path.join(output_dir, "04_cross_celltype_comparison.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def plot_trajectory_angle_analysis(conditions, output_dir, celltype_title, celltype_key):
    """
    Plot 5: How does each trajectory navigate the Target × Background space?

    Decomposes optimization into:
      - Target-increasing component (vertical in T-B space)
      - Background-decreasing component (leftward in T-B space)
      - Net direction (angle of trajectory)
    """
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    # Left: angle of final trajectory segment (last 20 rounds)
    ax = axes[0]
    angles = []
    labels = []
    colors = []

    for cond in conditions:
        df = cond["trajectory"]
        if len(df) < 20:
            continue

        # Compute direction of last 20 rounds
        dt = float(df["Target_Mean"].iloc[-1] - df["Target_Mean"].iloc[-20])
        db = float(df["Background_Mean"].iloc[-1] - df["Background_Mean"].iloc[-20])

        # Angle: 0° = pure target increase, 90° = pure background increase
        # Negative angle = background decreasing (good!)
        angle = np.degrees(np.arctan2(db, dt))
        angles.append(angle)
        labels.append(cond["label"])
        colors.append(COLOR_RANDOM if cond["type"] == "random" else COLOR_ENDOGENOUS)

    y_pos = np.arange(len(angles))
    bars = ax.barh(y_pos, angles, color=colors, alpha=0.7, edgecolor="white")
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=9)
    ax.axvline(x=0, color="black", linewidth=0.5)
    ax.axvline(x=45, color="red", alpha=0.3, linestyle="--", label="T=B line (45°)")
    ax.set_xlabel("Trajectory angle (degrees)\n← target dominant | background dominant →", fontsize=11)
    ax.set_title("Late-stage optimization direction\n(last 20 rounds)", fontsize=12)
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.2, axis="x")

    # Right: cumulative target gain vs background gain
    ax = axes[1]
    for cond in conditions:
        df = cond["trajectory"]
        color = COLOR_RANDOM if cond["type"] == "random" else COLOR_ENDOGENOUS

        target_gain = df["Target_Mean"] - df["Target_Mean"].iloc[0]
        bg_gain = df["Background_Mean"] - df["Background_Mean"].iloc[0]

        ax.plot(target_gain, bg_gain, color=color, alpha=0.5, linewidth=1.2)
        ax.scatter(target_gain.iloc[-1], bg_gain.iloc[-1],
                   color=color, s=50, alpha=0.8, zorder=5)

    # Reference lines
    max_val = max(
        max(abs(c["target_mean"] - c["trajectory"]["Target_Mean"].iloc[0]) for c in conditions),
        max(abs(c["background_mean"] - c["trajectory"]["Background_Mean"].iloc[0]) for c in conditions),
    )
    ax.plot([0, max_val], [0, max_val], "k--", alpha=0.2, label="Equal gain (no specificity)")
    ax.plot([0, max_val], [0, 0], "g--", alpha=0.3, label="Target-only gain (ideal)")

    ax.set_xlabel("Cumulative Target Gain", fontsize=12)
    ax.set_ylabel("Cumulative Background Gain", fontsize=12)
    ax.set_title("Target vs Background gain from start", fontsize=12)
    ax.legend(fontsize=9, loc="upper left")
    ax.grid(True, alpha=0.2)

    fig.suptitle(f"{celltype_title}: Optimization Strategy Decomposition", fontsize=14, y=1.02)
    plt.tight_layout()

    outpath = os.path.join(output_dir, f"05_trajectory_angle_{celltype_key}.png")
    fig.savefig(outpath, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {outpath}")


def print_pareto_stats(conditions, celltype_title, pareto_idx):
    """Print Pareto dominance statistics."""
    n = len(conditions)
    n_pareto = len(pareto_idx)

    print(f"\n{'='*70}")
    print(f"PARETO ANALYSIS: {celltype_title}")
    print(f"{'='*70}")
    print(f"Total conditions: {n}")
    print(f"Pareto-optimal:   {n_pareto} ({100*n_pareto/n:.0f}%)")
    print(f"Dominated:        {n - n_pareto}")

    print(f"\nPareto-optimal designs:")
    print(f"{'Label':<25s} {'Target':>8s} {'Background':>11s} {'Gap':>8s} {'Log-gap':>8s} {'Ratio':>8s}")
    print("-" * 70)
    for idx in pareto_idx:
        c = conditions[idx]
        print(f"{c['label']:<25s} {c['target_mean']:8.3f} {c['background_mean']:11.3f} "
              f"{c['final_specificity']:8.3f} {c['log_gap']:8.3f} {c['ratio']:8.2f}")

    # Correlation matrix
    print(f"\nCorrelation matrix (final values):")
    targets = [c["target_mean"] for c in conditions]
    backgrounds = [c["background_mean"] for c in conditions]
    gaps = [c["final_specificity"] for c in conditions]
    log_gaps = [c["log_gap"] for c in conditions]
    ratios = [c["ratio"] for c in conditions]

    metrics = {"Target": targets, "Background": backgrounds, "Gap": gaps,
               "Log-gap": log_gaps, "Ratio": ratios}
    names = list(metrics.keys())
    values = list(metrics.values())

    print(f"{'':>12s}", end="")
    for name in names:
        print(f"{name:>12s}", end="")
    print()

    for i, name_i in enumerate(names):
        print(f"{name_i:>12s}", end="")
        for j, name_j in enumerate(names):
            r = np.corrcoef(values[i], values[j])[0, 1]
            print(f"{r:12.3f}", end="")
        print()

    # Is there a real trade-off?
    r_target_gap = np.corrcoef(targets, gaps)[0, 1]
    r_target_bg = np.corrcoef(targets, backgrounds)[0, 1]
    r_target_loggap = np.corrcoef(targets, log_gaps)[0, 1]

    print(f"\nTrade-off assessment:")
    if r_target_gap > 0.7:
        print(f"  Target vs Gap: r={r_target_gap:.3f} — POSITIVE (no trade-off; higher target → higher specificity)")
    elif r_target_gap < -0.3:
        print(f"  Target vs Gap: r={r_target_gap:.3f} — NEGATIVE (trade-off exists)")
    else:
        print(f"  Target vs Gap: r={r_target_gap:.3f} — WEAK (partial trade-off)")

    if r_target_bg > 0.7:
        print(f"  Target vs Background: r={r_target_bg:.3f} — POSITIVE (target and off-target co-increase)")
    else:
        print(f"  Target vs Background: r={r_target_bg:.3f} — DECOUPLED (different optimization strategies)")

    if r_target_loggap > 0.5:
        print(f"  Target vs Log-gap: r={r_target_loggap:.3f} — POSITIVE (no trade-off on log scale)")
    elif r_target_loggap < -0.3:
        print(f"  Target vs Log-gap: r={r_target_loggap:.3f} — NEGATIVE (log-scale trade-off exists)")
    else:
        print(f"  Target vs Log-gap: r={r_target_loggap:.3f} — WEAK (some trade-off structure)")


def main():
    args = parse_args()
    repo_root = Path(args.repo_root) if args.repo_root else find_repo_root()
    output_dir = repo_root / args.output_dir

    os.makedirs(output_dir, exist_ok=True)

    print("=" * 60)
    print("Pareto Front Analysis: Seed Exploration")
    print("=" * 60)
    print(f"Repo root:  {repo_root}")
    print(f"Output dir: {output_dir}")

    # Load data
    print("\n--- Loading data ---")
    all_data = load_all_data(repo_root)

    # Per-cell-type analysis
    celltype_titles = {"mhb": "MHB (Midbrain-Hindbrain Boundary)", "adaxial": "Adaxial Cell"}

    for celltype_key, conditions in all_data.items():
        if not conditions:
            print(f"\n  Skipping {celltype_key}: no data")
            continue

        celltype_title = celltype_titles.get(celltype_key, celltype_key.title())
        print(f"\n{'='*60}")
        print(f"Analyzing: {celltype_title} ({len(conditions)} conditions)")
        print(f"{'='*60}")

        # Plot 1: Target vs Background with Pareto front
        pareto_idx = plot_target_vs_background(conditions, str(output_dir), celltype_title, celltype_key)

        # Plot 2: Trajectory paths
        plot_trajectories_2d(conditions, str(output_dir), celltype_title, celltype_key)

        # Plot 3: Multi-metric Pareto
        plot_multi_metric_pareto(conditions, str(output_dir), celltype_title, celltype_key)

        # Plot 5: Trajectory angle analysis
        plot_trajectory_angle_analysis(conditions, str(output_dir), celltype_title, celltype_key)

        # Stats
        print_pareto_stats(conditions, celltype_title, pareto_idx)

    # Plot 4: Cross-cell-type comparison
    if len([v for v in all_data.values() if v]) > 1:
        print(f"\n--- Cross-cell-type comparison ---")
        plot_cross_celltype(all_data, str(output_dir))

    print(f"\nAll figures saved to: {output_dir}")
    print("Done.")


if __name__ == "__main__":
    main()
