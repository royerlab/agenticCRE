#!/usr/bin/env python3
"""
Expression heatmap ordered by celltype similarity to MHB.

Columns: 200bp, 400bp, 600bp, 800bp, 1000bp
Rows: celltypes sorted by cosine similarity to MHB (most similar at top)
Values: activity as fraction of MHB target activity
Two panels: forward concat vs reverse concat

Usage:
    python scripts/sequence_length/_plot_expression_heatmap.py
    python scripts/sequence_length/_plot_expression_heatmap.py \
        --predictions-dir results/sequence-length-mhb-log-gap/predictions \
        --output-dir results/sequence-length-mhb-log-gap/figures
"""

import sys, glob, argparse
import numpy as np
import pandas as pd
import torch
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
MAIN_REPO = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE")

TARGET = "midbrain hindbrain boundary"
TIMEPOINT = "16hpf"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Expression heatmap ordered by celltype similarity to MHB"
    )
    default_pred = REPO_ROOT / "results/sequence-length-mhb/predictions"
    default_fig = REPO_ROOT / "results/sequence-length-mhb/figures"
    parser.add_argument(
        "--predictions-dir", default=str(default_pred),
        help="Directory containing raw_predictions.npz",
    )
    parser.add_argument(
        "--output-dir", default=str(default_fig),
        help="Output directory for figures",
    )
    return parser.parse_args()


def load_task_df():
    """Load task metadata from Decima checkpoint."""
    ckpt_dir = (
        "/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/"
        "decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
    )
    ckpt_files = sorted(glob.glob(f"{ckpt_dir}/**/*epoch*.ckpt", recursive=True))
    ckpt = torch.load(ckpt_files[0], map_location="cpu", weights_only=False)
    task_df = pd.DataFrame(ckpt["hyper_parameters"]["data_params"]["tasks"])
    return task_df


def get_celltype_col(task_df):
    if "zebrafish_anatomy_ontology_class_fine" in task_df.columns:
        return "zebrafish_anatomy_ontology_class_fine"
    return "cell_type"


def build_fraction_matrix(raw, cts_ordered, tp_df, ct_col, cond_names):
    """Build matrix of activity as fraction of MHB target."""
    mat = np.zeros((len(cts_ordered), len(cond_names)))
    for j, cname in enumerate(cond_names):
        preds = raw[cname]
        for i, ct in enumerate(cts_ordered):
            ct_idx = tp_df[tp_df[ct_col] == ct].index.values
            mat[i, j] = preds[ct_idx].mean()
    target_row = mat[0, :]
    frac = mat / (target_row[np.newaxis, :] + 0.01)
    return frac


def main():
    args = parse_args()
    pred_dir = Path(args.predictions_dir)
    fig_dir = Path(args.output_dir)
    fig_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("Expression Heatmap (similarity-ordered)")
    print("=" * 60)
    print(f"  Predictions: {pred_dir}")
    print(f"  Output:      {fig_dir}")
    print()

    # Load predictions
    raw = np.load(pred_dir / "raw_predictions.npz")

    # Load task_df
    task_df = load_task_df()
    ct_col = get_celltype_col(task_df)

    tp_df = task_df[task_df["timepoint"] == TIMEPOINT]
    celltypes_16hpf = sorted(tp_df[ct_col].unique())

    # Load similarity matrix
    sim_df = pd.read_csv(MAIN_REPO / "data/similarities/celltype_similarity_cosine.csv", index_col=0)

    # Find MHB key in similarity matrix
    mhb_key = None
    for idx in sim_df.index:
        if ("midbrain" in idx.lower() and "hindbrain" in idx.lower()
                and "boundary" in idx.lower() and "keel" not in idx.lower()):
            mhb_key = idx
            break
    print(f"MHB key in similarity matrix: {mhb_key}")

    # Get similarity of each 16hpf celltype to MHB
    ct_similarity = {}
    for ct in celltypes_16hpf:
        if ct == TARGET:
            ct_similarity[ct] = 1.0
            continue
        if ct in sim_df.columns:
            ct_similarity[ct] = sim_df.loc[mhb_key, ct]
        else:
            matches = [c for c in sim_df.columns if ct.lower() in c.lower()]
            if matches:
                ct_similarity[ct] = sim_df.loc[mhb_key, matches[0]]
            else:
                ct_similarity[ct] = 0.0
                print(f"  WARNING: No similarity found for {ct}")

    # Sort: MHB first, then by decreasing similarity
    other_cts = [ct for ct in celltypes_16hpf if ct != TARGET]
    other_cts_sorted = sorted(other_cts, key=lambda ct: ct_similarity[ct], reverse=True)
    cts_ordered = [TARGET] + other_cts_sorted

    print(f"\nCelltype order (by similarity to MHB):")
    for ct in cts_ordered:
        print(f"  {ct_similarity[ct]:+.3f}  {ct}")

    # Forward conditions
    cond_fwd = [
        "individual_rank1",
        "concat_top2_forward", "concat_top3_forward",
        "concat_top4_forward", "concat_top5_forward",
    ]
    labels_fwd = ["200bp\n(top-1)", "400bp\n(top-2)", "600bp\n(top-3)",
                  "800bp\n(top-4)", "1000bp\n(top-5)"]

    # Reverse conditions
    cond_rev = [
        "individual_rank1",
        "concat_top2_reverse", "concat_top3_reverse",
        "concat_top4_reverse", "concat_top5_reverse",
    ]
    labels_rev = ["200bp\n(top-1)", "400bp\n(rev-2)", "600bp\n(rev-3)",
                  "800bp\n(rev-4)", "1000bp\n(rev-5)"]

    frac_fwd = build_fraction_matrix(raw, cts_ordered, tp_df, ct_col, cond_fwd)
    frac_rev = build_fraction_matrix(raw, cts_ordered, tp_df, ct_col, cond_rev)

    # --- Plot ---
    fig, axes = plt.subplots(1, 2, figsize=(12, max(8, len(cts_ordered) * 0.36)),
                              gridspec_kw={"width_ratios": [5, 5], "wspace": 0.35})

    for ax, fmat, labels, title_suffix in [
        (axes[0], frac_fwd, labels_fwd, "Forward (rank order)"),
        (axes[1], frac_rev, labels_rev, "Reverse order"),
    ]:
        im = ax.imshow(fmat, aspect="auto", cmap="RdYlGn_r", vmin=0, vmax=1.2)

        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, fontsize=9)
        ax.set_yticks(range(len(cts_ordered)))
        ax.set_yticklabels(cts_ordered, fontsize=8)

        # Highlight MHB
        ax.get_yticklabels()[0].set_fontweight("bold")
        ax.get_yticklabels()[0].set_color("red")

        # Similarity annotations (left panel only)
        if ax == axes[0]:
            for i, ct in enumerate(cts_ordered):
                sim_val = ct_similarity[ct]
                ax.text(-0.7, i, f"{sim_val:+.2f}", ha="right", va="center",
                        fontsize=6, color="gray")
            ax.text(-0.7, -1.2, "sim→MHB", ha="right", va="center",
                    fontsize=6, color="gray", fontstyle="italic")

        # Annotate cells
        for i in range(fmat.shape[0]):
            for j in range(fmat.shape[1]):
                val = fmat[i, j]
                color = "white" if val > 0.7 else "black"
                ax.text(j, i, f"{val:.0%}", ha="center", va="center",
                        fontsize=6, color=color)

        # Separator between MHB and off-targets
        ax.axhline(0.5, color="red", lw=1.5, ls="-")
        ax.set_title(f"Expression as % of MHB\n{title_suffix}", fontsize=11)

    # Colorbar
    cb = fig.colorbar(im, ax=axes, label="Activity / MHB activity", shrink=0.5, pad=0.02)
    cb.ax.axhline(0.50, color="red", lw=1.5, ls="--")
    cb.ax.axhline(0.25, color="orange", lw=1, ls="--")

    fig.suptitle("Off-Target Expression Profiles (ordered by similarity to MHB)",
                 fontsize=13, y=1.01)

    fig.savefig(fig_dir / "expression_heatmap_similarity_ordered.png", dpi=150, bbox_inches="tight")
    fig.savefig(fig_dir / "expression_heatmap_similarity_ordered.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"\nSaved expression_heatmap_similarity_ordered.{{png,pdf}}")


if __name__ == "__main__":
    main()
