#!/usr/bin/env python3
"""
Plot ISM trajectory comparisons for MHB enhancer design across 7 objective functions.

Generates two figures:
1. 2x2 comparison of all objectives (target, background, gap, ratio)
2. Focused view of hybrid ratio trajectory showing phase transition and oscillation
"""

import matplotlib
matplotlib.use('Agg')

import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import os

# ── File paths ──────────────────────────────────────────────────────────────
BASE_DIR = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-obj-functions"
SIMPLE_PATH = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/reproduce-mhb/evolved_promoter_Human_Decima_0_seed42_midbrain_hindbrain_boundary_16hpf_single.csv"
SIMILARITY_PATH = os.path.join(BASE_DIR, "results/mhb_similarity_weighted/trajectory.csv")
MINGAP_PATH = os.path.join(BASE_DIR, "results/mhb_min_gap/trajectory.csv")
HYBRID_PATH = os.path.join(BASE_DIR, "results/mhb_hybrid_ratio/trajectory.csv")
TWOPHASE_PATH = os.path.join(BASE_DIR, "results/mhb_two_phase/trajectory.csv")
BENT_MINGAP_PATH = os.path.join(BASE_DIR, "results/mhb_bent_min_gap/trajectory.csv")
LOGGAP_PATH = os.path.join(BASE_DIR, "results/mhb_log_gap/trajectory.csv")

OUT_COMPARISON = os.path.join(BASE_DIR, "results/mhb_trajectory_comparison.png")
OUT_HYBRID = os.path.join(BASE_DIR, "results/mhb_hybrid_ratio_trajectory.png")
OUT_OVERLAY = os.path.join(BASE_DIR, "results/mhb_target_vs_bg_overlay.png")


def load_trajectory(path, label):
    """Load a trajectory CSV and normalise column names to lowercase."""
    df = pd.read_csv(path)
    df.columns = [c.lower() for c in df.columns]
    print(f"  {label}: {len(df)} rows, columns={list(df.columns)}")
    return df


def main():
    # ── Load data ───────────────────────────────────────────────────────────
    print("Loading trajectories...")
    simple = load_trajectory(SIMPLE_PATH, "Simple baseline")
    similarity = load_trajectory(SIMILARITY_PATH, "Similarity-weighted")
    mingap = load_trajectory(MINGAP_PATH, "Min-gap")
    hybrid = load_trajectory(HYBRID_PATH, "Hybrid ratio")
    twophase = load_trajectory(TWOPHASE_PATH, "Two-phase")
    bent_mingap = load_trajectory(BENT_MINGAP_PATH, "Bent min-gap (CODA)")
    loggap = load_trajectory(LOGGAP_PATH, "Log-gap")

    trajectories = [
        ("Simple baseline", simple, "black", "-"),
        ("Similarity-weighted", similarity, "#1f77b4", "--"),
        ("Min-gap (Schema 3)", mingap, "#d62728", ":"),
        ("Hybrid ratio (Schema 5)", hybrid, "#2ca02c", "-."),
        ("Two-phase (simple\u2192ratio)", twophase, "#ff7f0e", "-"),
        ("Bent min-gap (CODA)", bent_mingap, "#9467bd", "-"),
        ("Log-gap", loggap, "#8c564b", "--"),
    ]

    # ── Style ───────────────────────────────────────────────────────────────
    try:
        plt.style.use("seaborn-v0_8-whitegrid")
    except OSError:
        try:
            plt.style.use("seaborn-whitegrid")
        except OSError:
            pass  # fall back to default

    # ── Figure 1: 2x2 comparison ───────────────────────────────────────────
    fig, axes = plt.subplots(2, 2, figsize=(14, 10), sharex=True)
    fig.suptitle("MHB Enhancer Design: Objective Function Comparison",
                 fontsize=15, fontweight="bold", y=0.98)

    EPSILON = 0.01
    LW = 1.8

    for label, df, color, ls in trajectories:
        rounds = df["round"].values
        target = df["target_mean"].values
        bg = df["background_mean"].values
        gap = target - bg
        ratio = target / (bg + EPSILON)

        # Top-left: Target Mean
        axes[0, 0].plot(rounds, target, color=color, ls=ls, lw=LW, label=label)
        # Top-right: Background Mean
        axes[0, 1].plot(rounds, bg, color=color, ls=ls, lw=LW, label=label)
        # Bottom-left: Raw Specificity Gap
        axes[1, 0].plot(rounds, gap, color=color, ls=ls, lw=LW, label=label)
        # Bottom-right: Target / Background Ratio
        axes[1, 1].plot(rounds, ratio, color=color, ls=ls, lw=LW, label=label)

    # Mark phase switch point for two-phase
    for ax in axes.flat:
        ax.axvline(x=50, color="#ff7f0e", ls=":", alpha=0.4, lw=1)

    # Share y-axis scale for top two panels (fair comparison)
    y_max = max(axes[0, 0].get_ylim()[1], axes[0, 1].get_ylim()[1])
    y_min = min(axes[0, 0].get_ylim()[0], axes[0, 1].get_ylim()[0])
    axes[0, 0].set_ylim(y_min, y_max)
    axes[0, 1].set_ylim(y_min, y_max)

    # Labels
    axes[0, 0].set_ylabel("Target Mean", fontsize=12)
    axes[0, 0].set_title("Target Mean vs Round", fontsize=12)

    axes[0, 1].set_ylabel("Background Mean", fontsize=12)
    axes[0, 1].set_title("Background Mean vs Round", fontsize=12)

    axes[1, 0].set_ylabel("Specificity Gap\n(target \u2212 background)", fontsize=12)
    axes[1, 0].set_title("Raw Specificity Gap vs Round", fontsize=12)
    axes[1, 0].set_xlabel("ISM Round", fontsize=12)

    axes[1, 1].set_ylabel("Target / Background Ratio", fontsize=12)
    axes[1, 1].set_title("Target / Background Ratio vs Round", fontsize=12)
    axes[1, 1].set_xlabel("ISM Round", fontsize=12)

    # Shared legend
    handles, labels_leg = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels_leg, loc="lower center", ncol=4, fontsize=9,
               frameon=True, fancybox=True, shadow=False,
               bbox_to_anchor=(0.5, -0.06))

    fig.tight_layout(rect=[0, 0.04, 1, 0.96])
    fig.savefig(OUT_COMPARISON, dpi=200, bbox_inches="tight", facecolor="white")
    print(f"\nSaved comparison figure -> {OUT_COMPARISON}")
    plt.close(fig)

    # ── Figure 2: Hybrid ratio focused view ─────────────────────────────────
    fig2, ax2 = plt.subplots(1, 3, figsize=(18, 5))
    fig2.suptitle("Hybrid Ratio (Schema 5) \u2014 MHB Enhancer Trajectory Detail",
                  fontsize=14, fontweight="bold", y=1.02)

    rounds_h = hybrid["round"].values
    target_h = hybrid["target_mean"].values
    bg_h = hybrid["background_mean"].values
    score_h = hybrid["specificity"].values  # hybrid ratio score

    color_main = "#2ca02c"
    color_accent = "#1a7a1a"

    # Panel 1: Target Mean
    ax2[0].plot(rounds_h, target_h, color=color_main, lw=2, marker="o",
                markersize=2.5, markerfacecolor=color_accent)
    ax2[0].set_xlabel("ISM Round", fontsize=12)
    ax2[0].set_ylabel("Target Mean", fontsize=12)
    ax2[0].set_title("Target Mean", fontsize=12, fontweight="bold")
    ax2[0].axvline(x=25, color="gray", ls="--", alpha=0.5, label="~Round 25")
    ax2[0].axvline(x=75, color="orange", ls="--", alpha=0.5, label="~Round 75")
    ax2[0].legend(fontsize=9)

    # Panel 2: Background Mean
    ax2[1].plot(rounds_h, bg_h, color="#d62728", lw=2, marker="o",
                markersize=2.5, markerfacecolor="#a01010")
    ax2[1].set_xlabel("ISM Round", fontsize=12)
    ax2[1].set_ylabel("Background Mean", fontsize=12)
    ax2[1].set_title("Background Mean", fontsize=12, fontweight="bold")
    ax2[1].axvline(x=25, color="gray", ls="--", alpha=0.5, label="~Round 25")
    ax2[1].axvline(x=75, color="orange", ls="--", alpha=0.5, label="~Round 75")
    ax2[1].legend(fontsize=9)

    # Panel 3: Hybrid Ratio Score
    ax2[2].plot(rounds_h, score_h, color="#1f77b4", lw=2, marker="o",
                markersize=2.5, markerfacecolor="#0a4a8a")
    ax2[2].set_xlabel("ISM Round", fontsize=12)
    ax2[2].set_ylabel("Hybrid Ratio Score", fontsize=12)
    ax2[2].set_title("Score (specificity column)", fontsize=12, fontweight="bold")
    ax2[2].axvline(x=25, color="gray", ls="--", alpha=0.5, label="~Round 25 (phase transition)")
    ax2[2].axvline(x=75, color="orange", ls="--", alpha=0.5, label="~Round 75 (oscillation onset)")
    ax2[2].legend(fontsize=9)

    # Shade oscillation region
    for a in ax2:
        a.axvspan(75, 100, alpha=0.08, color="orange", label=None)

    fig2.tight_layout()
    fig2.savefig(OUT_HYBRID, dpi=200, bbox_inches="tight", facecolor="white")
    print(f"Saved hybrid ratio figure -> {OUT_HYBRID}")
    plt.close(fig2)

    # ── Figure 3: Target vs Background overlay ─────────────────────────────
    # Single panel: solid = target, dotted = background, 4 colors
    fig3, ax3 = plt.subplots(1, 1, figsize=(12, 7))
    ax3.set_title("MHB Enhancer Design: Target vs Background Activity",
                  fontsize=14, fontweight="bold")

    colors = {
        "Simple baseline": "black",
        "Similarity-weighted": "#1f77b4",
        "Min-gap (Schema 3)": "#d62728",
        "Hybrid ratio (Schema 5)": "#2ca02c",
        "Two-phase (simple\u2192ratio)": "#ff7f0e",
        "Bent min-gap (CODA)": "#9467bd",
        "Log-gap": "#8c564b",
    }

    for label, df, color, _ in trajectories:
        rounds = df["round"].values
        target = df["target_mean"].values
        bg = df["background_mean"].values

        # Solid line for target
        ax3.plot(rounds, target, color=color, ls="-", lw=2.0,
                 label=f"{label} — target")
        # Dotted line for background
        ax3.plot(rounds, bg, color=color, ls=":", lw=2.0,
                 label=f"{label} — background")

    ax3.set_xlabel("ISM Round", fontsize=12)
    ax3.set_ylabel("Predicted Activity", fontsize=12)
    ax3.legend(fontsize=8, loc="upper left", ncol=2, frameon=True,
               fancybox=True, columnspacing=1.0)

    fig3.tight_layout()
    fig3.savefig(OUT_OVERLAY, dpi=200, bbox_inches="tight", facecolor="white")
    print(f"Saved overlay figure -> {OUT_OVERLAY}")
    plt.close(fig3)

    # ── Summary statistics ──────────────────────────────────────────────────
    print("\n--- Final-round summary (round 100) ---")
    for label, df, _, _ in trajectories:
        last = df[df["round"] == df["round"].max()].iloc[-1]
        t = last["target_mean"]
        b = last["background_mean"]
        gap = t - b
        ratio = t / (b + EPSILON)
        print(f"  {label:30s}  target={t:.4f}  bg={b:.4f}  gap={gap:.4f}  ratio={ratio:.2f}")


if __name__ == "__main__":
    main()
