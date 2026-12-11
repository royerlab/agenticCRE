#!/usr/bin/env python3
"""Figure 4: Pareto Frontier — Expression vs Specificity.

Scatter plot:
  x = target expression (final round)
  y = specificity ratio (target / mean background)
  marker size ∝ # off-targets below 50% of target  (bigger = cleaner)
  Pareto frontier connecting non-dominated points
  Shaded dominated region
  Star at "ideal corner" (top-right)

Shows all 8 viable objectives (excluding bent_offtarget_gap which
collapsed too early). Profiled objectives get full-color markers;
non-profiled ones (hybrid_ratio, bent_min_gap) get gray outlines.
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


def pareto_front(xs, ys):
    """Return indices of Pareto-optimal points (maximize both x and y)."""
    points = list(zip(xs, ys, range(len(xs))))
    points.sort(key=lambda p: (-p[0], -p[1]))
    front = []
    max_y = -np.inf
    for x, y, idx in points:
        if y > max_y:
            front.append(idx)
            max_y = y
    return sorted(front)


def main():
    setup_style()

    trajs = load_all_trajectories()
    summary = load_summary()

    # Exclude bent_offtarget_gap (collapsed at round 25)
    objectives = [
        "Log-gap", "Simple", "Similarity-weighted", "Min-gap",
        "Hybrid ratio", "Two-phase", "Bent min-gap", "Bent mean-gap",
    ]

    xs, ys, sizes, colors, labels = [], [], [], [], []

    for obj in objectives:
        col = PROFILE_COL_MAP.get(obj)
        profiled = col is not None and col in summary

        if profiled:
            s = summary[col]
            target = s["target"]
            ratio = s["ratio"]
            # Clean profile: 24 - n_offtargets_above_50pct
            clean = 24 - s["n_offtargets_above_50pct"]
        else:
            # Use trajectory last round
            df = trajs[obj]
            last = df.iloc[-1]
            target = last["target_mean"]
            bg = last["background_mean"]
            ratio = target / (bg + 0.01)
            clean = None  # unknown

        xs.append(target)
        ys.append(ratio)
        sizes.append(clean if clean is not None else 8)  # default mid-size
        colors.append(PALETTE[obj][0])
        labels.append(obj)

    xs, ys = np.array(xs), np.array(ys)
    # Normalize marker sizes: map [0, 24] -> [50, 350]
    sizes_arr = np.array(sizes, dtype=float)
    marker_sizes = 50 + (sizes_arr / 24) * 300

    fig, ax = plt.subplots(figsize=(8, 6))

    # Pareto frontier
    front_idx = pareto_front(xs, ys)
    front_x = xs[front_idx]
    front_y = ys[front_idx]

    # Sort frontier points by x for line
    sort_order = np.argsort(front_x)
    fx = front_x[sort_order]
    fy = front_y[sort_order]

    # Shade dominated region (below/left of Pareto front)
    ax.fill_between(
        np.concatenate([[0], fx, [fx[-1]]]),
        np.concatenate([[0], fy, [0]]),
        alpha=0.08, color="gray", label="Dominated region",
    )
    ax.plot(fx, fy, "k-", lw=1.2, alpha=0.5, zorder=2)

    # Scatter points
    for i, obj in enumerate(labels):
        profiled = PROFILE_COL_MAP.get(obj) is not None
        edgecolor = colors[i] if profiled else "gray"
        facecolor = colors[i] if profiled else "none"
        ax.scatter(
            xs[i], ys[i],
            s=marker_sizes[i],
            c=facecolor if profiled else "white",
            edgecolors=edgecolor,
            linewidths=1.5 if not profiled else 0.5,
            zorder=4,
        )
        # Label
        offset_x, offset_y = 0.08, 0.1
        # Adjust label positions to avoid overlap
        if obj == "Log-gap":
            offset_x, offset_y = -0.05, 0.15
        elif obj == "Min-gap":
            offset_x, offset_y = 0.05, 0.12
        elif obj == "Two-phase":
            offset_x, offset_y = 0.08, -0.15
        ax.annotate(
            obj, (xs[i], ys[i]),
            xytext=(xs[i] + offset_x, ys[i] + offset_y),
            fontsize=8, color=colors[i],
            arrowprops=dict(arrowstyle="-", color=colors[i], lw=0.5),
            fontweight="bold" if obj == "Log-gap" else "normal",
        )

    # Ideal corner star
    ideal_x = max(xs) * 1.1
    ideal_y = max(ys) * 1.1
    ax.plot(ideal_x, ideal_y, "*", color="gold", ms=18, mec="black",
            mew=0.5, zorder=5)
    ax.annotate("Ideal", (ideal_x, ideal_y),
                xytext=(ideal_x - 0.3, ideal_y + 0.15),
                fontsize=9, color="goldenrod", fontweight="bold")

    ax.set_xlabel("Target Expression (Predicted)")
    ax.set_ylabel("Specificity Ratio (Target / Mean BG)")
    ax.set_title("Pareto Frontier: Expression vs Specificity — MHB @ 16 hpf",
                 fontsize=12, fontweight="bold")

    # Size legend
    for s_val, s_label in [(20, "20 clean"), (16, "16 clean"), (8, "8 clean")]:
        ms = 50 + (s_val / 24) * 300
        ax.scatter([], [], s=ms, c="lightgray", edgecolors="gray",
                   linewidths=0.5, label=f"{s_label}/24 off-targets")
    ax.legend(loc="upper left", fontsize=8, framealpha=0.9)

    ax.set_xlim(left=0)
    ax.set_ylim(bottom=0)

    save_fig(fig, "pareto_expression_vs_specificity")
    plt.close(fig)
    print("Done: Figure 4 (Pareto frontier)")


if __name__ == "__main__":
    main()
