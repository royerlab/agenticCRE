#!/usr/bin/env python3
"""Figure 5: Radar Plot — Multi-Metric Comparison.

Small multiples (2x4 grid) of radar charts, one per objective.
5 axes (normalized 0–1):
  1. Target expression
  2. Specificity ratio
  3. Clean profile (24 - # off-targets >50% target)
  4. Optimization stability (hardcoded)
  5. Raw gap (target - bg)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import (
    PALETTE,
    PROFILE_COL_MAP,
    load_all_trajectories,
    load_summary,
    save_fig,
    setup_style,
)

import matplotlib.pyplot as plt
import numpy as np


# Stability scores (hardcoded from domain knowledge)
STABILITY = {
    "Log-gap": 1.0,
    "Simple": 0.8,
    "Two-phase": 0.6,
    "Bent mean-gap": 0.7,
    "Similarity-weighted": 0.7,
    "Hybrid ratio": 0.4,
    "Min-gap": 0.2,
    "Bent min-gap": 0.0,
}

OBJECTIVES = [
    "Log-gap", "Simple", "Similarity-weighted", "Min-gap",
    "Hybrid ratio", "Two-phase", "Bent min-gap", "Bent mean-gap",
]

AXES_LABELS = [
    "Target\nExpression",
    "Specificity\nRatio",
    "Clean\nProfile",
    "Optimization\nStability",
    "Raw\nGap",
]


def radar_chart(ax, values, color, label):
    """Draw a single radar chart on a polar axes."""
    n = len(values)
    angles = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
    values_plot = values + [values[0]]
    angles += [angles[0]]

    ax.plot(angles, values_plot, color=color, lw=2)
    ax.fill(angles, values_plot, color=color, alpha=0.25)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(AXES_LABELS, fontsize=6)
    ax.set_ylim(0, 1)
    ax.set_yticks([0.25, 0.5, 0.75, 1.0])
    ax.set_yticklabels(["", "0.5", "", "1.0"], fontsize=5, color="gray")
    ax.set_title(label, fontsize=10, fontweight="bold", color=color, pad=12)


def main():
    setup_style()

    trajs = load_all_trajectories()
    summary = load_summary()

    # Collect raw metrics for normalization
    raw = {}
    for obj in OBJECTIVES:
        col = PROFILE_COL_MAP.get(obj)
        profiled = col is not None and col in summary

        if profiled:
            s = summary[col]
            target = s["target"]
            ratio = s["ratio"]
            clean = 24 - s["n_offtargets_above_50pct"]
            gap = s["gap"]
        else:
            df = trajs[obj]
            last = df.iloc[-1]
            target = last["target_mean"]
            bg = last["background_mean"]
            ratio = target / (bg + 0.01)
            clean = np.nan  # unknown
            gap = target - bg

        raw[obj] = {
            "target": target,
            "ratio": ratio,
            "clean": clean,
            "stability": STABILITY[obj],
            "gap": gap,
        }

    # Normalize each metric to [0, 1] across all objectives
    metrics = ["target", "ratio", "clean", "stability", "gap"]
    max_vals = {}
    for m in metrics:
        vals = [raw[o][m] for o in OBJECTIVES if not np.isnan(raw[o].get(m, np.nan))]
        max_vals[m] = max(vals) if vals else 1

    # Build normalized values
    norm = {}
    for obj in OBJECTIVES:
        vals = []
        for m in metrics:
            v = raw[obj][m]
            if np.isnan(v):
                vals.append(0)  # unknown → 0
            else:
                vals.append(min(v / max_vals[m], 1.0))
        norm[obj] = vals

    # Plot 2x4 grid
    fig, axes = plt.subplots(
        2, 4, figsize=(14, 7),
        subplot_kw={"projection": "polar"},
    )

    for idx, obj in enumerate(OBJECTIVES):
        row, col_idx = divmod(idx, 4)
        ax = axes[row, col_idx]
        color = PALETTE[obj][0]
        radar_chart(ax, norm[obj], color, obj)

    fig.suptitle(
        "Multi-Metric Radar Comparison — MHB @ 16 hpf",
        fontsize=14, fontweight="bold", y=1.02,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.96])

    save_fig(fig, "radar_objective_comparison")
    plt.close(fig)
    print("Done: Figure 5 (radar comparison)")


if __name__ == "__main__":
    main()
