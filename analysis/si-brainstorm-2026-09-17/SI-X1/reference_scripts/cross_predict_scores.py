#!/usr/bin/env python3
"""
Cross-Locus Score Transfer Matrix.

For each of the 48 final sequences (optimized at one locus), predict its
log-gap specificity score at ALL 3 loci. This produces a 3x3 transfer matrix
per seed, answering: "Does a sequence optimized at chr4 still score well at pIGLET?"

Must be run on a GPU node:
    sbatch --time=02:00:00 --partition=gpu --gres=gpu:1 --mem=100G \
           --cpus-per-task=4 --constraint="h100|h200" \
           --wrap="module load anaconda && module load data.science && \
           conda activate gReLu && python scripts/cross_locus/cross_predict_scores.py"

Output:
    cross_locus_transfer_matrix.csv  — all (seed, opt_locus, eval_locus) scores
    figures/transfer_heatmap_{celltype}.png — 3x3 heatmaps
    figures/transfer_scatter_{celltype}.png — native vs transferred score
"""

import json
import os
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

LOCI = ["MHB_default", "pIGLET14a", "pIGLET24b"]
LOCUS_LABELS = {
    "MHB_default": "chr4",
    "pIGLET14a": "chr14",
    "pIGLET24b": "chr24",
}
LOCUS_COLORS = {
    "MHB_default": "#1f77b4",
    "pIGLET14a": "#ff7f0e",
    "pIGLET24b": "#2ca02c",
}
CELLTYPE_DIRS = {
    "MHB": "midbrain_hindbrain_boundary",
    "adaxial": "adaxial_cell",
}
CELLTYPE_TARGETS = {
    "MHB": "midbrain hindbrain boundary",
    "adaxial": "adaxial cell",
}
CHR4_LOG_GAP_DIRS = {
    "MHB": "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/seed-exploration-log-gap-midbrain_hindbrain_boundary",
    "adaxial": "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/seed-exploration-log-gap-adaxial_cell",
}
RESULTS_DIR = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus"


def get_conditions(ct):
    if ct == "MHB":
        return ["random_seed42", "random_seed0", "random_seed1", "random_seed123", "random_seed999",
                "endogenous_mbd3b", "endogenous_si:ch211-212k18.5", "endogenous_sox19a"]
    else:
        return ["random_seed42", "random_seed0", "random_seed1", "random_seed123", "random_seed999",
                "endogenous_acta1a", "endogenous_apobec2a", "endogenous_txlnba"]


def load_final_sequence(ct, locus, condition):
    """Load the final optimized sequence for a condition."""
    if locus == "MHB_default":
        path = Path(CHR4_LOG_GAP_DIRS[ct]) / condition / "summary.json"
        if path.exists():
            with open(path) as f:
                return json.load(f)["best_sequence"]
    else:
        path = Path(RESULTS_DIR) / CELLTYPE_DIRS[ct] / locus / condition / "metadata.json"
        if path.exists():
            with open(path) as f:
                return json.load(f)["best_sequence"]
    return None


def compute_log_gap(predictions, target_indices, background_indices, epsilon=0.1):
    """Compute log-gap from raw prediction array."""
    target_mean = float(predictions[target_indices].mean())
    background_mean = float(predictions[background_indices].mean())
    log_gap = float(np.log(target_mean + epsilon) - np.log(background_mean + epsilon))
    return log_gap, target_mean, background_mean


def main():
    from agenticcre.sdk.tools.decima_tools import (
        decima_predict,
        decima_filter_tasks,
        get_tools_instance,
        reset_tools_instance,
    )

    records = []
    total_predictions = 0
    t0 = time.time()

    for ct in ["MHB", "adaxial"]:
        conditions = get_conditions(ct)
        target_celltype = CELLTYPE_TARGETS[ct]

        # Pre-compute target/background indices (same across loci for same celltype)
        # We need to get these per-locus since they depend on the loaded model
        locus_indices = {}

        for eval_locus in LOCI:
            reset_tools_instance()
            tools = get_tools_instance(insertion_site=eval_locus)
            target_tasks, bg_tasks = tools.filter_celltypes(target_celltype, "16hpf")
            locus_indices[eval_locus] = {
                "target": target_tasks.index.values,
                "background": bg_tasks.index.values,
            }
            print(f"  {ct} @ {eval_locus}: {len(target_tasks)} target, {len(bg_tasks)} background tasks")

        for condition in conditions:
            for opt_locus in LOCI:
                seq = load_final_sequence(ct, opt_locus, condition)
                if seq is None:
                    print(f"  SKIP: {ct}/{condition} @ {opt_locus} — no sequence found")
                    continue

                for eval_locus in LOCI:
                    # Predict this sequence at eval_locus
                    reset_tools_instance()
                    result = decima_predict(
                        sequence=seq,
                        insertion_site=eval_locus,
                        return_full=True,
                    )
                    preds = np.array(result["predictions"])
                    idx = locus_indices[eval_locus]
                    log_gap, t_mean, b_mean = compute_log_gap(
                        preds, idx["target"], idx["background"]
                    )

                    records.append({
                        "celltype": ct,
                        "condition": condition,
                        "optimized_at": opt_locus,
                        "evaluated_at": eval_locus,
                        "log_gap": log_gap,
                        "target_mean": t_mean,
                        "background_mean": b_mean,
                        "is_native": opt_locus == eval_locus,
                    })
                    total_predictions += 1

                    elapsed = time.time() - t0
                    rate = total_predictions / elapsed
                    total_needed = len(conditions) * len(LOCI) * len(LOCI) * 2  # 2 celltypes
                    remaining = (total_needed - total_predictions) / rate if rate > 0 else 0
                    label = condition.replace("random_seed", "s").replace("endogenous_", "e:")
                    print(f"  [{total_predictions}/{total_needed}] {ct}/{label}: "
                          f"opt@{LOCUS_LABELS[opt_locus]} eval@{LOCUS_LABELS[eval_locus]} "
                          f"→ log_gap={log_gap:.3f} ({remaining:.0f}s remaining)")

    df = pd.DataFrame(records)

    # Save CSV
    out_csv = os.path.join(RESULTS_DIR, "cross_locus_transfer_matrix.csv")
    df.to_csv(out_csv, index=False)
    print(f"\nSaved: {out_csv}")

    # --- Generate figures ---
    figures_dir = os.path.join(RESULTS_DIR, "figures")
    os.makedirs(figures_dir, exist_ok=True)

    for ct in ["MHB", "adaxial"]:
        ct_df = df[df["celltype"] == ct]

        # --- Figure 1: 3x3 Transfer Heatmap (averaged across seeds) ---
        fig, ax = plt.subplots(figsize=(7, 6))
        mat = np.zeros((3, 3))
        for i, opt_loc in enumerate(LOCI):
            for j, eval_loc in enumerate(LOCI):
                subset = ct_df[(ct_df["optimized_at"] == opt_loc) & (ct_df["evaluated_at"] == eval_loc)]
                mat[i, j] = subset["log_gap"].mean() if len(subset) > 0 else np.nan

        im = ax.imshow(mat, cmap="YlOrRd", interpolation="nearest")
        ax.set_xticks(range(3))
        ax.set_xticklabels([LOCUS_LABELS[l] for l in LOCI], fontsize=11)
        ax.set_yticks(range(3))
        ax.set_yticklabels([LOCUS_LABELS[l] for l in LOCI], fontsize=11)
        ax.set_xlabel("Evaluated at locus", fontsize=12)
        ax.set_ylabel("Optimized at locus", fontsize=12)
        ax.set_title(f"{ct} — Cross-Locus Score Transfer\n(mean log-gap across 8 seeds)", fontsize=13, fontweight="bold")

        for i in range(3):
            for j in range(3):
                color = "white" if mat[i, j] > (mat.max() + mat.min()) / 2 else "black"
                ax.text(j, i, f"{mat[i, j]:.3f}", ha="center", va="center",
                        fontsize=13, fontweight="bold", color=color)
                if i == j:
                    rect = plt.Rectangle((j - 0.5, i - 0.5), 1, 1,
                                         linewidth=3, edgecolor="black", facecolor="none")
                    ax.add_patch(rect)

        plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="Log-gap")
        fig.tight_layout()
        out = os.path.join(figures_dir, f"transfer_heatmap_{ct.lower()}.png")
        fig.savefig(out, dpi=200, bbox_inches="tight")
        fig.savefig(out.replace(".png", ".pdf"), bbox_inches="tight")
        plt.close(fig)
        print(f"  Saved: {out}")

        # --- Figure 2: Native vs Transferred Score Scatter ---
        fig, ax = plt.subplots(figsize=(7, 6))

        for opt_loc in LOCI:
            opt_df = ct_df[ct_df["optimized_at"] == opt_loc]
            native = opt_df[opt_df["is_native"]][["condition", "log_gap"]].set_index("condition")
            for eval_loc in LOCI:
                if eval_loc == opt_loc:
                    continue
                transferred = opt_df[opt_df["evaluated_at"] == eval_loc][["condition", "log_gap"]].set_index("condition")
                common = native.index.intersection(transferred.index)
                if len(common) == 0:
                    continue
                label = f"opt@{LOCUS_LABELS[opt_loc]}→eval@{LOCUS_LABELS[eval_loc]}"
                ax.scatter(native.loc[common, "log_gap"], transferred.loc[common, "log_gap"],
                           s=40, alpha=0.7, label=label, edgecolors="white", linewidth=0.5)

        lims = [min(ct_df["log_gap"].min(), 0) - 0.1, ct_df["log_gap"].max() + 0.1]
        ax.plot(lims, lims, "k--", alpha=0.4, label="No transfer loss")
        ax.set_xlabel("Native log-gap (optimized & evaluated at same locus)", fontsize=11)
        ax.set_ylabel("Transferred log-gap (evaluated at different locus)", fontsize=11)
        ax.set_title(f"{ct} — Score Transfer: Native vs Cross-Locus", fontsize=13, fontweight="bold")
        ax.legend(fontsize=7, loc="lower right")
        ax.set_xlim(lims)
        ax.set_ylim(lims)
        ax.grid(alpha=0.3)
        fig.tight_layout()
        out = os.path.join(figures_dir, f"transfer_scatter_{ct.lower()}.png")
        fig.savefig(out, dpi=200, bbox_inches="tight")
        fig.savefig(out.replace(".png", ".pdf"), bbox_inches="tight")
        plt.close(fig)
        print(f"  Saved: {out}")

    # --- Print summary ---
    print("\n--- Transfer Matrix Summary ---")
    for ct in ["MHB", "adaxial"]:
        ct_df = df[df["celltype"] == ct]
        native = ct_df[ct_df["is_native"]]["log_gap"]
        transferred = ct_df[~ct_df["is_native"]]["log_gap"]
        print(f"\n{ct}:")
        print(f"  Native scores:      {native.mean():.3f} +/- {native.std():.3f}")
        print(f"  Transferred scores: {transferred.mean():.3f} +/- {transferred.std():.3f}")
        print(f"  Transfer loss:      {native.mean() - transferred.mean():.3f}")

        # Per-pair
        for opt_loc in LOCI:
            for eval_loc in LOCI:
                subset = ct_df[(ct_df["optimized_at"] == opt_loc) & (ct_df["evaluated_at"] == eval_loc)]
                tag = "NATIVE" if opt_loc == eval_loc else "TRANSFER"
                print(f"    opt@{LOCUS_LABELS[opt_loc]:5s} → eval@{LOCUS_LABELS[eval_loc]:5s}: "
                      f"{subset['log_gap'].mean():.3f} +/- {subset['log_gap'].std():.3f}  [{tag}]")

    elapsed = time.time() - t0
    print(f"\nTotal time: {elapsed:.0f}s ({elapsed/60:.1f}m)")
    print("Done!")


if __name__ == "__main__":
    main()
