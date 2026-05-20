#!/usr/bin/env python3
"""
Cross-Locus Post-Hoc Prediction Script.

For each of the 48 final sequences, runs decima_predict() at all 3 loci
to get full 304-celltype expression vectors. Enables expression profile
correlation analysis across loci.

Usage:
    python predict_final_sequences.py [--results_dir results/cross-locus]

Should be run as a SLURM GPU job:
    sbatch --time=01:00:00 --partition=gpu --gres=gpu:1 --mem=100G \
           --cpus-per-task=4 --constraint="h100|h200" \
           --wrap="module load anaconda && module load data.science && \
           conda activate gReLu && python scripts/cross_locus/predict_final_sequences.py"
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

LOCI = ["MHB_default", "pIGLET14a", "pIGLET24b"]
LOCUS_LABELS = {
    "MHB_default": "chr4 (MHB)",
    "pIGLET14a": "chr14 (pIGLET14a)",
    "pIGLET24b": "chr24 (pIGLET24b)",
}
CELLTYPE_DIRS = {
    "MHB": "midbrain_hindbrain_boundary",
    "adaxial": "adaxial_cell",
}

# Existing chr4 (MHB_default) log-gap data from seed-exploration worktree
CHR4_DATA_DIRS = {
    "MHB": "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/seed-exploration-log-gap-midbrain_hindbrain_boundary",
    "adaxial": "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results/seed-exploration-log-gap-adaxial_cell",
}


def load_final_sequences(results_dir: str) -> pd.DataFrame:
    """Load final sequences from pIGLET results (metadata.json) + chr4 (summary.json)."""
    records = []
    results_path = Path(results_dir)

    # --- pIGLET results (metadata.json format) ---
    for celltype_name, celltype_dir in CELLTYPE_DIRS.items():
        celltype_path = results_path / celltype_dir
        if not celltype_path.exists():
            continue

        for locus in ["pIGLET14a", "pIGLET24b"]:
            locus_path = celltype_path / locus
            if not locus_path.exists():
                continue

            for condition_dir in sorted(locus_path.iterdir()):
                if not condition_dir.is_dir():
                    continue
                metadata_file = condition_dir / "metadata.json"
                if not metadata_file.exists():
                    continue

                with open(metadata_file) as f:
                    meta = json.load(f)

                records.append({
                    "celltype_label": celltype_name,
                    "condition_name": meta["condition_name"],
                    "original_locus": locus,
                    "best_sequence": meta["best_sequence"],
                    "log_gap": meta.get("log_gap"),
                })

    # --- Existing chr4 results (summary.json format) ---
    for celltype_name, chr4_dir in CHR4_DATA_DIRS.items():
        chr4_path = Path(chr4_dir)
        if not chr4_path.exists():
            continue

        for condition_dir in sorted(chr4_path.iterdir()):
            if not condition_dir.is_dir() or condition_dir.name in ("logs", "figures"):
                continue
            summary_file = condition_dir / "summary.json"
            if not summary_file.exists():
                continue

            with open(summary_file) as f:
                s = json.load(f)

            epsilon = s.get("ratio_epsilon", 0.1)
            log_gap = float(
                np.log(s["target_mean"] + epsilon) - np.log(s["background_mean"] + epsilon)
            )

            records.append({
                "celltype_label": celltype_name,
                "condition_name": s.get("condition", condition_dir.name),
                "original_locus": "MHB_default",
                "best_sequence": s["best_sequence"],
                "log_gap": log_gap,
            })

    return pd.DataFrame(records)


def predict_at_all_loci(sequences_df: pd.DataFrame) -> dict:
    """
    Run decima_predict for each unique sequence at all 3 loci.
    Returns dict: (celltype, condition, original_locus) -> {locus -> predictions_array}
    """
    from agenticcre.sdk.tools.decima_tools import decima_predict, reset_tools_instance

    results = {}
    unique_sequences = sequences_df.drop_duplicates(
        subset=["celltype_label", "condition_name", "original_locus"]
    )

    total = len(unique_sequences) * len(LOCI)
    done = 0
    t0 = time.time()

    for _, row in unique_sequences.iterrows():
        key = (row["celltype_label"], row["condition_name"], row["original_locus"])
        results[key] = {}
        seq = row["best_sequence"]

        for locus in LOCI:
            # Reset singleton to force reload with new locus
            reset_tools_instance()

            pred = decima_predict(
                sequence=seq,
                insertion_site=locus,
                return_full=True,
            )

            results[key][locus] = np.array(pred["predictions"])
            done += 1

            elapsed = time.time() - t0
            rate = done / elapsed if elapsed > 0 else 0
            remaining = (total - done) / rate if rate > 0 else 0
            print(f"  [{done}/{total}] {key[0]}/{key[1]}@{key[2]} -> {locus}: "
                  f"mean={pred['mean']:.4f} ({remaining:.0f}s remaining)")

    return results


def compute_correlations(predictions: dict) -> pd.DataFrame:
    """
    For each (celltype, condition, original_locus), compute Pearson r between
    the 304-element prediction vectors at each pair of loci.
    """
    from scipy.stats import pearsonr

    records = []

    for key, locus_preds in predictions.items():
        celltype, condition, original_locus = key

        loci_available = sorted(locus_preds.keys())
        for i, loc_a in enumerate(loci_available):
            for loc_b in loci_available[i+1:]:
                vec_a = locus_preds[loc_a].flatten()
                vec_b = locus_preds[loc_b].flatten()
                r, pval = pearsonr(vec_a, vec_b)
                records.append({
                    "celltype_label": celltype,
                    "condition_name": condition,
                    "original_locus": original_locus,
                    "locus_a": loc_a,
                    "locus_b": loc_b,
                    "pearson_r": r,
                    "pearson_p": pval,
                })

    return pd.DataFrame(records)


def plot_correlation_heatmaps(corr_df: pd.DataFrame, figures_dir: str):
    """3x3 correlation heatmap per cell type (averaged across seeds)."""
    celltypes = sorted(corr_df["celltype_label"].unique())
    fig, axes = plt.subplots(1, len(celltypes), figsize=(7 * len(celltypes), 6), squeeze=False)

    for ax, ct in zip(axes[0], celltypes):
        ct_df = corr_df[corr_df["celltype_label"] == ct]

        # Build 3x3 matrix
        mat = np.ones((3, 3))
        for i, loc_a in enumerate(LOCI):
            for j, loc_b in enumerate(LOCI):
                if i == j:
                    continue
                pair_df = ct_df[
                    ((ct_df["locus_a"] == loc_a) & (ct_df["locus_b"] == loc_b)) |
                    ((ct_df["locus_a"] == loc_b) & (ct_df["locus_b"] == loc_a))
                ]
                if len(pair_df) > 0:
                    mat[i, j] = pair_df["pearson_r"].mean()

        im = ax.imshow(mat, cmap="RdYlGn", vmin=0.8, vmax=1.0)
        ax.set_xticks(range(3))
        ax.set_xticklabels([LOCUS_LABELS[l] for l in LOCI], rotation=30, ha="right", fontsize=9)
        ax.set_yticks(range(3))
        ax.set_yticklabels([LOCUS_LABELS[l] for l in LOCI], fontsize=9)
        ax.set_title(f"{ct}")

        # Annotate cells
        for i in range(3):
            for j in range(3):
                ax.text(j, i, f"{mat[i, j]:.3f}", ha="center", va="center",
                        fontsize=11, fontweight="bold" if i != j else "normal")

        plt.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    fig.suptitle("Expression Profile Correlation Across Loci (304 celltypes, Pearson r)",
                 fontsize=14, y=1.02)
    plt.tight_layout()
    out = os.path.join(figures_dir, "expression_correlation_heatmap.png")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


def save_predictions(predictions: dict, results_dir: str):
    """Save full prediction vectors as NPZ for downstream analysis."""
    out_dir = os.path.join(results_dir, "predictions")
    os.makedirs(out_dir, exist_ok=True)

    for key, locus_preds in predictions.items():
        celltype, condition, original_locus = key
        fname = f"{celltype}_{condition}_{original_locus}.npz"
        np.savez_compressed(
            os.path.join(out_dir, fname),
            **{locus: preds for locus, preds in locus_preds.items()}
        )

    print(f"  Saved {len(predictions)} prediction files to {out_dir}/")


def main():
    parser = argparse.ArgumentParser(description="Cross-Locus Post-Hoc Predictions")
    parser.add_argument("--results_dir",
                        default="/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ism-constructs-piglet/cross-locus",
                        help="Root results directory")
    args = parser.parse_args()

    print("Loading final sequences...")
    seq_df = load_final_sequences(args.results_dir)
    print(f"Found {len(seq_df)} conditions")

    if len(seq_df) == 0:
        print("ERROR: No results found!")
        sys.exit(1)

    print(f"\nRunning predictions at all 3 loci ({len(seq_df) * 3} total)...")
    predictions = predict_at_all_loci(seq_df)

    print("\nComputing expression profile correlations...")
    corr_df = compute_correlations(predictions)

    figures_dir = os.path.join(args.results_dir, "figures")
    os.makedirs(figures_dir, exist_ok=True)

    print("\nGenerating correlation heatmaps...")
    plot_correlation_heatmaps(corr_df, figures_dir)

    print("\nSaving prediction vectors...")
    save_predictions(predictions, args.results_dir)

    # Save correlation table
    corr_out = os.path.join(args.results_dir, "expression_correlations.csv")
    corr_df.to_csv(corr_out, index=False)
    print(f"  Saved: {corr_out}")

    # Print summary
    print("\n--- Expression Profile Correlation Summary ---")
    for ct in sorted(corr_df["celltype_label"].unique()):
        ct_df = corr_df[corr_df["celltype_label"] == ct]
        print(f"\n{ct}:")
        for _, row in ct_df.groupby(["locus_a", "locus_b"])["pearson_r"].agg(["mean", "std", "min", "max"]).iterrows():
            loc_a, loc_b = _
            print(f"  {LOCUS_LABELS[loc_a]} vs {LOCUS_LABELS[loc_b]}: "
                  f"r={row['mean']:.4f} +/- {row['std']:.4f} [{row['min']:.4f}, {row['max']:.4f}]")

    print("\nDone!")


if __name__ == "__main__":
    main()
