#!/usr/bin/env python3
"""Figure 1: ISM Trajectory Plot — all 9 objectives.

2x2 panels:
  A (top-left):     target expression over ISM rounds
  B (top-right):    mean background expression over ISM rounds
  C (bottom-left):  specificity ratio (target / background)
  D (bottom-right): specificity gap (target - background)

Markers:
  - "x" at termination for early-stopped runs (bent_min_gap, bent_offtarget_gap)
  - Vertical dashed gray line at round 50 for two-phase switch
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import (
    PALETTE,
    load_all_trajectories,
    save_fig,
    setup_style,
)

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np


def main():
    setup_style()
    trajs = load_all_trajectories()

    fig, axes = plt.subplots(2, 2, figsize=(13, 9), sharex=True)
    axes[0, 1].sharey(axes[0, 0])
    ax_tgt, ax_bg = axes[0]
    ax_ratio, ax_gap = axes[1]

    # Desired legend order: log-gap first (winner), then others
    order = [
        "Log-gap", "Simple", "Similarity-weighted", "Min-gap",
        "Hybrid ratio", "Two-phase", "Bent min-gap", "Bent mean-gap",
        "Bent offtarget-gap",
    ]

    all_axes = [ax_tgt, ax_bg, ax_ratio, ax_gap]

    for label in order:
        df = trajs[label]
        color, ls = PALETTE[label]
        rounds = df["round"].values
        tgt = df["target_mean"].values
        bg = df["background_mean"].values
        ratio = tgt / (bg + 0.01)
        gap = tgt - bg

        lw = 2.2 if label == "Log-gap" else 1.4

        ax_tgt.plot(rounds, tgt, color=color, ls=ls, lw=lw, label=label)
        ax_bg.plot(rounds, bg, color=color, ls=ls, lw=lw, label=label)
        ax_ratio.plot(rounds, ratio, color=color, ls=ls, lw=lw, label=label)
        ax_gap.plot(rounds, gap, color=color, ls=ls, lw=lw, label=label)

        # Mark termination for early-stopped runs
        if label in ("Bent min-gap", "Bent offtarget-gap"):
            last = len(rounds) - 1
            for ax, vals in zip(all_axes, [tgt, bg, ratio, gap]):
                ax.plot(rounds[last], vals[last],
                        "x", color=color, ms=10, mew=2.5, zorder=5)

    # Phase-switch line for two-phase at round 50
    for ax in all_axes:
        ax.axvline(50, color="gray", ls="--", lw=0.8, alpha=0.6)
    ax_tgt.text(51, ax_tgt.get_ylim()[1] * 0.05, "phase\nswitch",
                fontsize=7, color="gray", va="bottom")

    # --- Panel labels ---
    ax_tgt.set_ylabel("Predicted Target Expression")
    ax_tgt.set_title("A. Target (MHB)")

    ax_bg.set_ylabel("Mean Background Expression")
    ax_bg.set_title("B. Off-Target Mean")

    ax_ratio.set_xlabel("ISM Round")
    ax_ratio.set_ylabel("Target / Mean BG")
    ax_ratio.set_title("C. Specificity Ratio")

    ax_gap.set_xlabel("ISM Round")
    ax_gap.set_ylabel("Target \u2212 Mean BG")
    ax_gap.set_title("D. Specificity Gap")

    # --- Legend outside plot ---
    handles, labels = ax_tgt.get_legend_handles_labels()
    handles.append(Line2D([], [], marker="x", color="gray", ls="none",
                          ms=8, mew=2, label="Early termination"))
    labels.append("Early termination")
    fig.legend(handles, labels, loc="lower center", ncol=5,
               frameon=True, fontsize=8, bbox_to_anchor=(0.5, -0.03))

    fig.suptitle("ISM Optimization Trajectories \u2014 MHB @ 16 hpf (8 Objectives)",
                 fontsize=14, y=1.0)
    fig.tight_layout(rect=[0, 0.03, 1, 0.97])

    save_fig(fig, "trajectory_all_objectives")
    plt.close(fig)
    print("Done: Figure 1 (trajectories)")


if __name__ == "__main__":
    main()
