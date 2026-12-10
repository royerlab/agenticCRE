#!/usr/bin/env python3
"""
Cross-Locus ISM — Publication-Quality Panel Figures for the project lead.

Generates 4 panels:
  A: Paired slope plot (scores across loci, colored by seed)
  B: Sequence divergence heatmap + target/offtarget trajectories
  C: Mutation position Venn/Euler diagram
  D: Score vs sequence identity scatter

Usage:
    python plot_cross_locus_panels.py [--results_dir ...] [--celltype MHB]
"""

import argparse
import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import ListedColormap
import matplotlib.gridspec as gridspec
import numpy as np
import pandas as pd
from matplotlib_venn import venn3


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

LOCI = ["MHB_default", "pIGLET14a", "pIGLET24b"]
LOCUS_XTICK = ["chr4\n(MHB_default)", "chr14\n(pIGLET14a)", "chr24\n(pIGLET24b)"]
LOCUS_COLORS = {
    "MHB_default": "#1f77b4",
    "pIGLET14a": "#ff7f0e",
    "pIGLET24b": "#2ca02c",
}
CELLTYPE_DIRS = {
    "MHB": "midbrain_hindbrain_boundary",
    "adaxial": "adaxial_cell",
}
CHR4_LOG_GAP_DIRS = {
    "MHB": "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/seed-exploration-log-gap-midbrain_hindbrain_boundary",
    "adaxial": "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/seed-exploration-log-gap-adaxial_cell",
}

# Seed colors — use a qualitative palette
SEED_COLORS_LIST = [
    "#e41a1c", "#377eb8", "#4daf4a", "#984ea3", "#ff7f00",
    "#a65628", "#f781bf", "#999999",
]

BASE_COLORMAP = {"A": "#2ca02c", "T": "#d62728", "C": "#1f77b4", "G": "#ff7f00"}
BASE_INDEX = {"A": 0, "T": 1, "C": 2, "G": 3}


# ---------------------------------------------------------------------------
# Data loading helpers
# ---------------------------------------------------------------------------

def load_metadata(ct, locus, condition, results_dir):
    """Load metadata for a given condition. Returns dict or None."""
    if locus == "MHB_default":
        path = Path(CHR4_LOG_GAP_DIRS[ct]) / condition / "summary.json"
        if path.exists():
            with open(path) as f:
                s = json.load(f)
            eps = s.get("ratio_epsilon", 0.1)
            return {
                "condition_name": s.get("condition", condition),
                "best_sequence": s["best_sequence"],
                "start_sequence": s.get("start_sequence"),
                "target_mean": s["target_mean"],
                "background_mean": s["background_mean"],
                "log_gap": float(np.log(s["target_mean"] + eps) - np.log(s["background_mean"] + eps)),
                "output_csv": str(Path(CHR4_LOG_GAP_DIRS[ct]) / condition / "trajectory.csv"),
            }
    else:
        path = Path(results_dir) / CELLTYPE_DIRS[ct] / locus / condition / "metadata.json"
        if path.exists():
            with open(path) as f:
                m = json.load(f)
            return m
    return None


def load_trajectory(csv_path):
    """Load optimization trajectory CSV, normalize columns."""
    if not csv_path or not os.path.exists(csv_path):
        return None
    df = pd.read_csv(csv_path)
    df.columns = df.columns.str.lower()
    # Normalize column names
    col_map = {
        "round": "round", "specificity": "specificity",
        "target_mean": "target_mean", "background_mean": "background_mean",
    }
    for old, new in col_map.items():
        if old not in df.columns:
            # Try capitalized
            cap = old[0].upper() + old[1:]
            if cap in df.columns:
                df.rename(columns={cap: new}, inplace=True)
    return df


def get_conditions(ct):
    """Return list of condition names for a cell type."""
    if ct == "MHB":
        return ["random_seed42", "random_seed0", "random_seed1", "random_seed123", "random_seed999",
                "endogenous_mbd3b", "endogenous_si:ch211-212k18.5", "endogenous_sox19a"]
    else:
        return ["random_seed42", "random_seed0", "random_seed1", "random_seed123", "random_seed999",
                "endogenous_acta1a", "endogenous_apobec2a", "endogenous_txlnba"]


def short_label(cond):
    return cond.replace("random_seed", "seed=").replace("endogenous_", "endo:")


def hamming(s1, s2):
    return sum(c1 != c2 for c1, c2 in zip(s1, s2))


def mutated_positions(start, final):
    return {i for i, (a, b) in enumerate(zip(start, final)) if a != b}


# ---------------------------------------------------------------------------
# Panel A: Paired slope plot
# ---------------------------------------------------------------------------

def plot_panel_a(ct, results_dir, ax):
    """Paired slope plot: each seed is a colored line across 3 loci."""
    conditions = get_conditions(ct)
    seed_colors = {c: SEED_COLORS_LIST[i] for i, c in enumerate(conditions)}

    x_positions = [0, 1, 2]

    for cond in conditions:
        scores = []
        for locus in LOCI:
            meta = load_metadata(ct, locus, cond, results_dir)
            if meta:
                scores.append(meta["log_gap"])
            else:
                scores.append(np.nan)

        label = short_label(cond)
        color = seed_colors[cond]
        ax.plot(x_positions, scores, "o-", color=color, label=label,
                linewidth=2, markersize=7, alpha=0.85, zorder=3)

    ax.set_xticks(x_positions)
    ax.set_xticklabels(LOCUS_XTICK, fontsize=10)
    ax.set_ylabel("Log-gap (eps=0.1)", fontsize=11)
    ax.set_title(f"{ct}", fontsize=13, fontweight="bold")
    ax.legend(fontsize=7, loc="best", ncol=2, framealpha=0.9)
    ax.grid(axis="y", alpha=0.3)
    ax.set_xlim(-0.3, 2.3)


# ---------------------------------------------------------------------------
# Panel B: Sequence heatmap + trajectory
# ---------------------------------------------------------------------------

def plot_panel_b(ct, seed_cond, results_dir, fig, gs_outer):
    """
    Top: 4-row sequence heatmap (start + 3 finals), mutations highlighted.
    Bottom: target and mean(off-target) trajectories for 3 loci.
    """
    gs_inner = gs_outer.subgridspec(2, 1, height_ratios=[1, 1.2], hspace=0.4)

    # --- Load data ---
    start_seq = None
    finals = {}
    trajs = {}
    for locus in LOCI:
        meta = load_metadata(ct, locus, seed_cond, results_dir)
        if meta is None:
            continue
        finals[locus] = meta["best_sequence"]
        if start_seq is None:
            start_seq = meta.get("start_sequence")
        csv_path = meta.get("output_csv")
        trajs[locus] = load_trajectory(csv_path)

    if start_seq is None or not finals:
        return

    seq_len = len(start_seq)

    # --- Top: Sequence heatmap ---
    ax_seq = fig.add_subplot(gs_inner[0])

    # Build matrix: 4 rows (start, chr4, chr14, chr24) x seq_len
    row_labels = ["Start", "chr4 final", "chr14 final", "chr24 final"]
    sequences = [start_seq] + [finals.get(l, start_seq) for l in LOCI]

    # Create numeric matrix for coloring
    cmap = ListedColormap(["#2ca02c", "#d62728", "#1f77b4", "#ff7f00"])  # A, T, C, G
    mat = np.zeros((4, seq_len), dtype=int)
    for r, seq in enumerate(sequences):
        for c, base in enumerate(seq):
            mat[r, c] = BASE_INDEX.get(base, 0)

    ax_seq.imshow(mat, aspect="auto", cmap=cmap, interpolation="nearest")

    # Highlight mutations: draw rectangles around bases that differ from start
    for r in range(1, 4):  # skip start row
        for c in range(seq_len):
            if sequences[r][c] != start_seq[c]:
                rect = plt.Rectangle((c - 0.5, r - 0.5), 1, 1,
                                     linewidth=1.2, edgecolor="black",
                                     facecolor="none", zorder=5)
                ax_seq.add_patch(rect)

    ax_seq.set_yticks(range(4))
    ax_seq.set_yticklabels(row_labels, fontsize=9)
    ax_seq.set_xlabel("Position (bp)", fontsize=9)
    ax_seq.set_title(f"{ct} — {short_label(seed_cond)}: Sequence Divergence", fontsize=11, fontweight="bold")

    # Add base color legend
    legend_patches = [mpatches.Patch(color=BASE_COLORMAP[b], label=b) for b in "ATCG"]
    legend_patches.append(mpatches.Patch(edgecolor="black", facecolor="none", linewidth=1.2, label="Mutation"))
    ax_seq.legend(handles=legend_patches, loc="upper right", fontsize=7, ncol=5,
                  framealpha=0.9, bbox_to_anchor=(1.0, 1.35))

    # --- Bottom: Target + off-target trajectories ---
    ax_traj = fig.add_subplot(gs_inner[1])

    for locus in LOCI:
        traj = trajs.get(locus)
        if traj is None:
            continue
        color = LOCUS_COLORS[locus]
        label_short = locus.replace("MHB_default", "chr4").replace("pIGLET14a", "chr14").replace("pIGLET24b", "chr24")

        if "target_mean" in traj.columns and "background_mean" in traj.columns:
            rounds = traj["round"] if "round" in traj.columns else range(len(traj))
            ax_traj.plot(rounds, traj["target_mean"], "-", color=color,
                         linewidth=2, label=f"{label_short} target", alpha=0.9)
            ax_traj.plot(rounds, traj["background_mean"], "--", color=color,
                         linewidth=1.5, label=f"{label_short} off-target", alpha=0.6)

    ax_traj.set_xlabel("ISM Round", fontsize=10)
    ax_traj.set_ylabel("Predicted Activity", fontsize=10)
    ax_traj.set_title("Target (solid) vs Mean Off-Target (dashed)", fontsize=10)
    ax_traj.legend(fontsize=7, ncol=3, loc="upper left", framealpha=0.9)
    ax_traj.grid(axis="y", alpha=0.3)


# ---------------------------------------------------------------------------
# Panel C: Mutation position Venn diagram
# ---------------------------------------------------------------------------

def plot_panel_c(ct, results_dir, ax):
    """3-circle Venn of mutated positions, aggregated across all seeds."""
    conditions = get_conditions(ct)

    # Aggregate mutated positions per locus across all seeds
    all_pos = {l: set() for l in LOCI}

    for cond in conditions:
        metas = {}
        for locus in LOCI:
            metas[locus] = load_metadata(ct, locus, cond, results_dir)

        start_seq = None
        for locus in LOCI:
            if metas[locus] and metas[locus].get("start_sequence"):
                start_seq = metas[locus]["start_sequence"]
                break
        if start_seq is None:
            continue

        for locus in LOCI:
            if metas[locus] and metas[locus].get("best_sequence"):
                # Tag positions with condition to count unique (condition, position) pairs
                pos = mutated_positions(start_seq, metas[locus]["best_sequence"])
                all_pos[locus].update((cond, p) for p in pos)

    # Convert to sets of (cond, pos) tuples
    set_chr4 = all_pos["MHB_default"]
    set_chr14 = all_pos["pIGLET14a"]
    set_chr24 = all_pos["pIGLET24b"]

    v = venn3(
        [set_chr4, set_chr14, set_chr24],
        set_labels=("chr4", "chr14", "chr24"),
        ax=ax,
        set_colors=(LOCUS_COLORS["MHB_default"], LOCUS_COLORS["pIGLET14a"], LOCUS_COLORS["pIGLET24b"]),
        alpha=0.6,
    )

    ax.set_title(f"{ct} — Mutated Positions\n(aggregated across 8 seeds)", fontsize=11, fontweight="bold")

    # Compute and annotate Jaccard
    shared_all = set_chr4 & set_chr14 & set_chr24
    union_all = set_chr4 | set_chr14 | set_chr24
    j3 = len(shared_all) / len(union_all) if union_all else 0
    ax.text(0.5, -0.08, f"3-way Jaccard = {j3:.3f}", transform=ax.transAxes,
            ha="center", fontsize=10, style="italic")


# ---------------------------------------------------------------------------
# Panel D: Score vs sequence identity scatter
# ---------------------------------------------------------------------------

def plot_panel_d(ct, results_dir, ax):
    """
    Each point = one (seed, locus_pair). X = sequence identity, Y = |score difference|.
    """
    conditions = get_conditions(ct)
    locus_pairs = [
        ("MHB_default", "pIGLET14a", "chr4↔chr14"),
        ("MHB_default", "pIGLET24b", "chr4↔chr24"),
        ("pIGLET14a", "pIGLET24b", "chr14↔chr24"),
    ]
    pair_markers = ["o", "s", "D"]
    pair_colors = ["#e41a1c", "#377eb8", "#4daf4a"]

    for (la, lb, pair_label), marker, color in zip(locus_pairs, pair_markers, pair_colors):
        identities = []
        score_diffs = []

        for cond in conditions:
            meta_a = load_metadata(ct, la, cond, results_dir)
            meta_b = load_metadata(ct, lb, cond, results_dir)
            if not meta_a or not meta_b:
                continue

            seq_a = meta_a["best_sequence"]
            seq_b = meta_b["best_sequence"]
            identity = 1 - hamming(seq_a, seq_b) / len(seq_a)
            score_diff = abs(meta_a["log_gap"] - meta_b["log_gap"])

            identities.append(identity)
            score_diffs.append(score_diff)

        ax.scatter(identities, score_diffs, marker=marker, color=color,
                   s=60, alpha=0.8, edgecolors="white", linewidth=0.5,
                   label=pair_label, zorder=3)

    # Reference line: random identity
    ax.axvline(0.50, color="gray", linestyle=":", alpha=0.5, label="Random (50%)")

    ax.set_xlabel("Sequence Identity", fontsize=11)
    ax.set_ylabel("|Log-gap Difference|", fontsize=11)
    ax.set_title(f"{ct} — Score vs Sequence Identity", fontsize=11, fontweight="bold")
    ax.legend(fontsize=8, loc="upper right", framealpha=0.9)
    ax.grid(alpha=0.3)
    ax.set_xlim(0.35, 0.75)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Cross-Locus Panel Figures")
    parser.add_argument("--results_dir",
                        default="/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus",
                        help="Root results directory (log-gap)")
    parser.add_argument("--celltype", default="both", choices=["MHB", "adaxial", "both"],
                        help="Which cell type to plot")
    parser.add_argument("--panel_b_seed", default="random_seed42",
                        help="Which seed to use for Panel B sequence heatmap")
    args = parser.parse_args()

    celltypes = ["MHB", "adaxial"] if args.celltype == "both" else [args.celltype]
    figures_dir = os.path.join(args.results_dir, "figures")
    os.makedirs(figures_dir, exist_ok=True)

    for ct in celltypes:
        print(f"\n=== Generating panels for {ct} ===")

        # --- Panel A: Slope plot ---
        fig_a, ax_a = plt.subplots(figsize=(7, 5))
        plot_panel_a(ct, args.results_dir, ax_a)
        fig_a.tight_layout()
        out_a = os.path.join(figures_dir, f"panel_A_slope_{ct.lower()}.png")
        fig_a.savefig(out_a, dpi=200, bbox_inches="tight")
        fig_a.savefig(out_a.replace(".png", ".pdf"), bbox_inches="tight")
        plt.close(fig_a)
        print(f"  Panel A: {out_a}")

        # --- Panel B: Sequence heatmap + trajectories ---
        fig_b = plt.figure(figsize=(14, 7))
        gs_b = fig_b.add_gridspec(1, 1)
        plot_panel_b(ct, args.panel_b_seed, args.results_dir, fig_b, gs_b[0])
        fig_b.tight_layout()
        out_b = os.path.join(figures_dir, f"panel_B_seqdiv_{ct.lower()}.png")
        fig_b.savefig(out_b, dpi=200, bbox_inches="tight")
        fig_b.savefig(out_b.replace(".png", ".pdf"), bbox_inches="tight")
        plt.close(fig_b)
        print(f"  Panel B: {out_b}")

        # --- Panel C: Venn diagram ---
        fig_c, ax_c = plt.subplots(figsize=(7, 6))
        plot_panel_c(ct, args.results_dir, ax_c)
        fig_c.tight_layout()
        out_c = os.path.join(figures_dir, f"panel_C_venn_{ct.lower()}.png")
        fig_c.savefig(out_c, dpi=200, bbox_inches="tight")
        fig_c.savefig(out_c.replace(".png", ".pdf"), bbox_inches="tight")
        plt.close(fig_c)
        print(f"  Panel C: {out_c}")

        # --- Panel D: Score vs identity scatter ---
        fig_d, ax_d = plt.subplots(figsize=(7, 5))
        plot_panel_d(ct, args.results_dir, ax_d)
        fig_d.tight_layout()
        out_d = os.path.join(figures_dir, f"panel_D_score_vs_identity_{ct.lower()}.png")
        fig_d.savefig(out_d, dpi=200, bbox_inches="tight")
        fig_d.savefig(out_d.replace(".png", ".pdf"), bbox_inches="tight")
        plt.close(fig_d)
        print(f"  Panel D: {out_d}")

    print(f"\nAll panels saved to: {figures_dir}/")


if __name__ == "__main__":
    main()
