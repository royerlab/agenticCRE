#!/usr/bin/env python3
"""Figure 2: Objective Function Behavior Schematics.

2x2 conceptual figure (no real data). Each panel shows objective score
as a function of target expression T for 3 fixed background levels.

Panels:
  1. Simple gap:  score = T - bg
  2. Ratio:       score = T / (bg + 0.1)
  3. Log-gap:     score = log(T+0.1) - log(bg+0.1)
  4. Min-gap:     score = T - max_bg  (with max_bg ≈ T-0.1 reference)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import save_fig, setup_style

import matplotlib.pyplot as plt
import numpy as np


def main():
    setup_style()

    T = np.linspace(0.01, 6, 200)
    bg_levels = [0.5, 1.5, 3.0]
    bg_colors = ["#2ca02c", "#ff7f0e", "#d62728"]
    bg_labels = ["bg = 0.5", "bg = 1.5", "bg = 3.0"]

    fig, axes = plt.subplots(2, 2, figsize=(9, 7), sharex=True)
    titles = [
        "A. Simple Gap:  T − bg",
        "B. Ratio:  T / (bg + 0.1)",
        "C. Log-gap:  log(T+0.1) − log(bg+0.1)",
        "D. Min-gap:  T − max(bg)",
    ]

    for idx, ax in enumerate(axes.flat):
        ax.set_title(titles[idx], fontsize=10, fontweight="bold")
        ax.axhline(0, color="gray", lw=0.5, alpha=0.5)
        ax.set_xlim(0, 6)

    # Panel A: Simple gap
    ax = axes[0, 0]
    for bg, c, lab in zip(bg_levels, bg_colors, bg_labels):
        score = T - bg
        ax.plot(T, score, color=c, lw=1.8, label=lab)
    ax.set_ylabel("Objective Score")
    ax.annotate("Parallel lines →\nequal reward for\nhigh & low T",
                xy=(4.5, 2.5), fontsize=7, color="gray",
                ha="center", style="italic")
    ax.legend(fontsize=7, loc="upper left")

    # Panel B: Ratio
    ax = axes[0, 1]
    for bg, c, lab in zip(bg_levels, bg_colors, bg_labels):
        score = T / (bg + 0.1)
        ax.plot(T, score, color=c, lw=1.8, label=lab)
    ax.set_ylabel("Objective Score")
    ax.annotate("Hyperbolic → favors\nlow-expression regime",
                xy=(1.5, 8), fontsize=7, color="gray",
                ha="center", style="italic")
    ax.set_ylim(-0.5, 12)

    # Panel C: Log-gap
    ax = axes[1, 0]
    for bg, c, lab in zip(bg_levels, bg_colors, bg_labels):
        score = np.log(T + 0.1) - np.log(bg + 0.1)
        ax.plot(T, score, color=c, lw=1.8, label=lab)
    ax.set_xlabel("Target Expression (T)")
    ax.set_ylabel("Objective Score")
    ax.annotate("Concave → diminishing\nreturns at high T",
                xy=(4.5, 2.2), fontsize=7, color="gray",
                ha="center", style="italic")

    # Panel D: Min-gap
    ax = axes[1, 1]
    # For min-gap, score = T - max_bg.  Show with fixed max_bg = bg_levels
    # but also show the "flat landscape" when max_bg tracks T
    for bg, c, lab in zip(bg_levels, bg_colors, bg_labels):
        score = T - bg
        ax.plot(T, score, color=c, lw=1.8, label=lab)
    # Reference line: max_bg ≈ T - 0.1 (collapse scenario)
    collapse_score = np.full_like(T, 0.1)
    ax.plot(T, collapse_score, color="gray", lw=1.5, ls="--",
            label="max_bg ≈ T − 0.1")
    ax.set_xlabel("Target Expression (T)")
    ax.set_ylabel("Objective Score")
    ax.annotate("Flat landscape when\nmax_bg tracks target",
                xy=(3.5, 0.4), fontsize=7, color="gray",
                ha="center", style="italic")
    ax.legend(fontsize=7, loc="upper left")

    fig.suptitle("Objective Function Behavior (Conceptual)",
                 fontsize=13, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.95])

    save_fig(fig, "objective_function_schematics")
    plt.close(fig)
    print("Done: Figure 2 (objective schematics)")


if __name__ == "__main__":
    main()
