#!/usr/bin/env python3
"""Figure 3: Cell-Type Specificity Diagnosis.

3-panel figure using per-celltype profile data (6 profiled objectives):

Panel A — Strip plot: 25 celltypes as jittered dots per objective,
          MHB target as large star. Sorted by specificity ratio.
Panel B — Cumulative off-target count: x = threshold (% of target),
          y = # off-targets exceeding threshold.
Panel C — Heatmap of top offenders: rows = top 10 celltypes,
          columns = objectives, color = expression as % of target.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import (
    PALETTE,
    PROFILED_OBJECTIVES,
    PROFILE_COL_MAP,
    load_profile,
    load_summary,
    save_fig,
    setup_style,
)

import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import numpy as np
import pandas as pd


def main():
    setup_style()

    profile = load_profile()
    summary = load_summary()

    # Sort objectives by specificity ratio (descending)
    obj_order = sorted(
        PROFILED_OBJECTIVES,
        key=lambda o: summary[PROFILE_COL_MAP[o]]["ratio"],
        reverse=True,
    )

    fig = plt.figure(figsize=(16, 5.5))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.1, 1, 1.2], wspace=0.35)

    # ---------------------------------------------------------------
    # Panel A: Strip plot
    # ---------------------------------------------------------------
    ax_a = fig.add_subplot(gs[0])

    for i, obj in enumerate(obj_order):
        col = PROFILE_COL_MAP[obj]
        color, _ = PALETTE[obj]
        vals = profile[col].values
        is_tgt = profile["is_target"].values

        # Jitter
        rng = np.random.RandomState(42)
        jitter = rng.uniform(-0.2, 0.2, size=len(vals))

        # Off-target dots
        ax_a.scatter(
            np.full(np.sum(~is_tgt), i) + jitter[~is_tgt],
            vals[~is_tgt],
            color=color, alpha=0.5, s=25, edgecolors="none", zorder=3,
        )
        # Target star
        ax_a.scatter(
            [i], vals[is_tgt],
            color=color, marker="*", s=200, edgecolors="black",
            linewidths=0.5, zorder=5,
        )

    # Horizontal line at target level for log-gap (reference)
    tgt_val = summary["log_gap"]["target"]
    ax_a.axhline(tgt_val, color="gray", ls="--", lw=0.8, alpha=0.5)
    ax_a.text(len(obj_order) - 0.5, tgt_val + 0.1,
              f"Log-gap target = {tgt_val:.2f}", fontsize=7, color="gray",
              ha="right")

    ax_a.set_xticks(range(len(obj_order)))
    ax_a.set_xticklabels(obj_order, rotation=35, ha="right", fontsize=8)
    ax_a.set_ylabel("Predicted Expression")
    ax_a.set_title("A. Per-Celltype Predictions", fontweight="bold")

    # ---------------------------------------------------------------
    # Panel B: Cumulative off-target count
    # ---------------------------------------------------------------
    ax_b = fig.add_subplot(gs[1])

    thresholds = np.linspace(0, 1.0, 200)  # fraction of target

    for obj in obj_order:
        col = PROFILE_COL_MAP[obj]
        color, ls = PALETTE[obj]

        tgt = profile.loc[profile["is_target"], col].values[0]
        bg_vals = profile.loc[~profile["is_target"], col].values

        counts = []
        for t in thresholds:
            counts.append(np.sum(bg_vals > t * tgt))

        ax_b.plot(thresholds * 100, counts, color=color, ls=ls, lw=1.6,
                  label=obj)

    ax_b.set_xlabel("Threshold (% of Target)")
    ax_b.set_ylabel("# Off-Targets Exceeding Threshold")
    ax_b.set_title("B. Cumulative Off-Target Count", fontweight="bold")
    ax_b.set_xlim(0, 100)
    ax_b.set_ylim(-0.5, 24.5)
    ax_b.legend(fontsize=7, loc="upper right")

    # ---------------------------------------------------------------
    # Panel C: Heatmap of top offenders
    # ---------------------------------------------------------------
    ax_c = fig.add_subplot(gs[2])

    # Find top 10 celltypes by mean expression across all profiled objectives
    cols = [PROFILE_COL_MAP[o] for o in obj_order]
    offtarget = profile[~profile["is_target"]].copy()
    offtarget["mean_expr"] = offtarget[cols].mean(axis=1)
    top10 = offtarget.nlargest(10, "mean_expr")

    # Build heatmap matrix: expression as % of target
    heat = np.zeros((len(top10), len(obj_order)))
    for j, obj in enumerate(obj_order):
        col = PROFILE_COL_MAP[obj]
        tgt = profile.loc[profile["is_target"], col].values[0]
        heat[:, j] = (top10[col].values / tgt) * 100

    # Custom colormap: white -> yellow -> red, with >100% in dark red
    cmap = plt.cm.YlOrRd
    norm = mcolors.TwoSlopeNorm(vmin=0, vcenter=50, vmax=150)

    im = ax_c.imshow(heat, aspect="auto", cmap=cmap, norm=norm)
    cbar = fig.colorbar(im, ax=ax_c, shrink=0.8, pad=0.02)
    cbar.set_label("% of Target", fontsize=9)

    # Labels
    ax_c.set_xticks(range(len(obj_order)))
    ax_c.set_xticklabels(obj_order, rotation=35, ha="right", fontsize=8)
    ct_labels = top10["celltype"].values
    # Truncate long names
    ct_labels = [c[:20] + "..." if len(c) > 23 else c for c in ct_labels]
    ax_c.set_yticks(range(len(ct_labels)))
    ax_c.set_yticklabels(ct_labels, fontsize=8)
    ax_c.set_title("C. Top 10 Off-Target Celltypes", fontweight="bold")

    # Mark cells where off-target > target (>100%)
    for i in range(heat.shape[0]):
        for j in range(heat.shape[1]):
            if heat[i, j] > 100:
                ax_c.text(j, i, "x", ha="center", va="center",
                          fontsize=10, fontweight="bold", color="white")

    fig.suptitle(
        "Cell-Type Specificity Diagnosis — MHB @ 16 hpf",
        fontsize=13, fontweight="bold", y=1.02,
    )

    save_fig(fig, "celltype_specificity_diagnosis")
    plt.close(fig)
    print("Done: Figure 3 (celltype diagnosis)")


if __name__ == "__main__":
    main()
