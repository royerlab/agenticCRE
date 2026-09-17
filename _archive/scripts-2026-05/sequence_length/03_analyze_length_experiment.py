#!/usr/bin/env python3
"""
Analyze sequence length effect on MHB specificity.

Reads predictions from 01_predict_concatenated_lengths.py and generates:
  1. Specificity vs length curve (main result)
  2. Celltype profile heatmap (25 celltypes at 16hpf x 5 lengths)
  3. Target vs background decomposition
  4. Order sensitivity (forward vs reverse)
  5. Controls comparison (optimized vs random vs padding)
  6. Temporal profile (MHB specificity at all timepoints for 1000bp)

Usage:
    python scripts/sequence_length/03_analyze_length_experiment.py
    python scripts/sequence_length/03_analyze_length_experiment.py \
        --predictions-dir results/sequence-length-mhb/predictions
"""

import argparse
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np
import pandas as pd

# Add src to path for loading task metadata if needed
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

# =============================================================================
# Configuration
# =============================================================================

TARGET_CELLTYPE = "midbrain hindbrain boundary"
TIMEPOINT = "16hpf"

# Colors
C_CONCAT = "#1976D2"      # blue — concatenated forward
C_REVERSE = "#7B1FA2"     # purple — concatenated reverse
C_RANDOM = "#757575"      # gray — random control
C_PADDING = "#FF8F00"     # amber — padding control
C_INDIVIDUAL = "#43A047"  # green — individual baselines
C_TARGET = "#E53935"      # red — target activity
C_BACKGROUND = "#1E88E5"  # blue — background activity


def parse_args():
    parser = argparse.ArgumentParser(
        description="Analyze sequence length experiment results"
    )
    parser.add_argument(
        "--predictions-dir",
        default=str(REPO_ROOT / "results/sequence-length-mhb/predictions"),
        help="Directory containing raw_predictions.npz and condition_metadata.csv",
    )
    parser.add_argument(
        "--output-dir",
        default=str(REPO_ROOT / "results/sequence-length-mhb/figures"),
        help="Output directory for figures",
    )
    return parser.parse_args()


def load_data(predictions_dir: Path):
    """Load predictions and metadata."""
    metadata = pd.read_csv(predictions_dir / "condition_metadata.csv")
    raw = np.load(predictions_dir / "raw_predictions.npz")
    predictions = {name: raw[name] for name in raw.files}
    return metadata, predictions


def load_task_info():
    """Load task DataFrame from Decima checkpoint to get celltype labels.

    Returns task_df or None if loading fails.
    """
    import torch

    checkpoint_dir = (
        "/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/"
        "decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
    )
    import glob
    ckpt_files = glob.glob(f"{checkpoint_dir}/**/*epoch*.ckpt", recursive=True)
    if not ckpt_files:
        return None
    ckpt = torch.load(sorted(ckpt_files)[0], map_location="cpu", weights_only=False)
    data_params = ckpt["hyper_parameters"].get("data_params", {})
    task_df = pd.DataFrame(data_params["tasks"])
    return task_df


def get_celltype_col(task_df):
    """Get the correct celltype column name."""
    if "zebrafish_anatomy_ontology_class_fine" in task_df.columns:
        return "zebrafish_anatomy_ontology_class_fine"
    return "cell_type"


# ============================================================================
# Plot 1: Specificity vs Length
# ============================================================================

def plot_specificity_vs_length(metadata, output_dir):
    """Main result: how does specificity change with sequence length?"""
    fig, ax = plt.subplots(figsize=(8, 5))

    # Concatenated forward
    fwd = metadata[metadata["category"] == "concatenated_forward"].sort_values("length")
    # Concatenated reverse
    rev = metadata[metadata["category"] == "concatenated_reverse"].sort_values("length")
    # Random controls
    rand = metadata[metadata["category"] == "random_control"].sort_values("length")
    # Padding controls
    pad = metadata[metadata["category"] == "padding_control"].sort_values("length")
    # Individual baselines — use mean as horizontal reference
    ind = metadata[metadata["category"] == "individual"]

    # Add individual baseline mean at 200bp
    ind_mean = ind["specificity"].mean()
    ind_std = ind["specificity"].std()

    # Plot individual points
    ax.scatter(
        [200] * len(ind), ind["specificity"],
        c=C_INDIVIDUAL, s=60, zorder=5, alpha=0.7, label="Individual 200bp"
    )

    # Plot concatenated forward with 200bp anchor
    fwd_lengths = [200] + fwd["length"].tolist()
    fwd_specs = [ind_mean] + fwd["specificity"].tolist()
    ax.plot(fwd_lengths, fwd_specs, "o-", color=C_CONCAT, lw=2, ms=8,
            label="Concatenated (rank order)", zorder=4)

    # Plot concatenated reverse
    rev_lengths = [200] + rev["length"].tolist()
    rev_specs = [ind_mean] + rev["specificity"].tolist()
    ax.plot(rev_lengths, rev_specs, "s--", color=C_REVERSE, lw=2, ms=7,
            label="Concatenated (reverse)", zorder=4)

    # Random controls
    ax.plot(rand["length"], rand["specificity"], "x-", color=C_RANDOM, lw=1.5,
            ms=8, label="Random DNA", zorder=3)

    # Padding controls
    ax.plot(pad["length"], pad["specificity"], "^-", color=C_PADDING, lw=1.5,
            ms=7, label="Top-1 + random padding", zorder=3)

    # Reference band for individual baseline
    ax.axhspan(ind_mean - ind_std, ind_mean + ind_std, alpha=0.1, color=C_INDIVIDUAL)
    ax.axhline(ind_mean, ls=":", color=C_INDIVIDUAL, alpha=0.5)

    ax.set_xlabel("Sequence length (bp)", fontsize=12)
    ax.set_ylabel("MHB specificity (target - background)", fontsize=12)
    ax.set_title("Effect of Sequence Length on MHB Specificity", fontsize=14)
    ax.legend(fontsize=9, loc="best")
    ax.set_xticks([200, 400, 600, 800, 1000])
    ax.grid(True, alpha=0.3)

    fig.tight_layout()
    fig.savefig(output_dir / "specificity_vs_length.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("  Saved specificity_vs_length.png")


# ============================================================================
# Plot 2: Celltype Profile Heatmap
# ============================================================================

def plot_celltype_heatmap(metadata, predictions, output_dir):
    """Heatmap: celltypes x lengths for concatenated forward conditions."""
    task_df = load_task_info()
    if task_df is None:
        print("  Skipping celltype heatmap (could not load task metadata)")
        return

    celltype_col = get_celltype_col(task_df)

    # Filter to 16hpf tasks
    tp_mask = task_df["timepoint"] == TIMEPOINT
    tp_df = task_df[tp_mask].copy()

    # Get unique celltypes
    celltypes = tp_df[celltype_col].unique()
    celltypes = sorted(celltypes)

    # Conditions: individual rank1, then concat 2-5
    cond_names = ["individual_rank1"]
    cond_labels = ["200bp (top-1)"]
    for n in range(2, 6):
        cond_names.append(f"concat_top{n}_forward")
        cond_labels.append(f"{200*n}bp (top-{n})")

    # Build matrix: celltypes x conditions
    matrix = np.zeros((len(celltypes), len(cond_names)))
    for j, cname in enumerate(cond_names):
        if cname not in predictions:
            continue
        preds = predictions[cname]
        for i, ct in enumerate(celltypes):
            ct_mask = tp_df[celltype_col] == ct
            ct_indices = tp_df[ct_mask].index.values
            matrix[i, j] = preds[ct_indices].mean()

    # Sort by activity in the 1000bp condition (last column)
    sort_idx = np.argsort(matrix[:, -1])[::-1]
    matrix = matrix[sort_idx]
    celltypes_sorted = [celltypes[i] for i in sort_idx]

    # Highlight target celltype
    target_idx = None
    for i, ct in enumerate(celltypes_sorted):
        if ct == TARGET_CELLTYPE:
            target_idx = i
            break

    fig, ax = plt.subplots(figsize=(7, max(8, len(celltypes_sorted) * 0.35)))
    im = ax.imshow(matrix, aspect="auto", cmap="YlOrRd")

    ax.set_xticks(range(len(cond_labels)))
    ax.set_xticklabels(cond_labels, rotation=45, ha="right", fontsize=9)
    ax.set_yticks(range(len(celltypes_sorted)))
    ax.set_yticklabels(celltypes_sorted, fontsize=8)

    # Highlight target row
    if target_idx is not None:
        ax.get_yticklabels()[target_idx].set_fontweight("bold")
        ax.get_yticklabels()[target_idx].set_color("red")

    # Add value annotations
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            val = matrix[i, j]
            color = "white" if val > matrix.max() * 0.6 else "black"
            ax.text(j, i, f"{val:.2f}", ha="center", va="center",
                    fontsize=6, color=color)

    ax.set_title(f"Cell Type Activity Profiles at {TIMEPOINT}\n"
                 f"(Concatenated Top-N Sequences)", fontsize=12)
    plt.colorbar(im, ax=ax, label="Predicted activity", shrink=0.6)

    fig.tight_layout()
    fig.savefig(output_dir / "celltype_profile_heatmap.png", dpi=150,
                bbox_inches="tight")
    plt.close(fig)
    print("  Saved celltype_profile_heatmap.png")


# ============================================================================
# Plot 3: Target vs Background Decomposition
# ============================================================================

def plot_target_background(metadata, output_dir):
    """Decompose specificity into target_mean and background_mean vs length."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))

    # Left: absolute values
    ax = axes[0]
    fwd = metadata[metadata["category"] == "concatenated_forward"].sort_values("length")
    ind = metadata[metadata["category"] == "individual"]
    ind_target = ind["target_mean"].mean()
    ind_bg = ind["background_mean"].mean()

    fwd_lengths = [200] + fwd["length"].tolist()
    target_vals = [ind_target] + fwd["target_mean"].tolist()
    bg_vals = [ind_bg] + fwd["background_mean"].tolist()

    ax.plot(fwd_lengths, target_vals, "o-", color=C_TARGET, lw=2, ms=8,
            label="Target (MHB)")
    ax.plot(fwd_lengths, bg_vals, "s-", color=C_BACKGROUND, lw=2, ms=7,
            label="Background (other)")
    ax.fill_between(fwd_lengths, bg_vals, target_vals, alpha=0.15, color=C_CONCAT)

    ax.set_xlabel("Sequence length (bp)", fontsize=11)
    ax.set_ylabel("Mean predicted activity", fontsize=11)
    ax.set_title("Target vs Background Activity", fontsize=12)
    ax.legend(fontsize=10)
    ax.set_xticks([200, 400, 600, 800, 1000])
    ax.grid(True, alpha=0.3)

    # Right: fold change from 200bp baseline
    ax = axes[1]
    target_fc = [t / ind_target for t in target_vals]
    bg_fc = [b / ind_bg for b in bg_vals]

    ax.plot(fwd_lengths, target_fc, "o-", color=C_TARGET, lw=2, ms=8,
            label="Target fold change")
    ax.plot(fwd_lengths, bg_fc, "s-", color=C_BACKGROUND, lw=2, ms=7,
            label="Background fold change")
    ax.axhline(1.0, ls=":", color="gray", alpha=0.5)

    ax.set_xlabel("Sequence length (bp)", fontsize=11)
    ax.set_ylabel("Fold change vs 200bp", fontsize=11)
    ax.set_title("Relative Change from 200bp Baseline", fontsize=12)
    ax.legend(fontsize=10)
    ax.set_xticks([200, 400, 600, 800, 1000])
    ax.grid(True, alpha=0.3)

    fig.suptitle("Decomposition: Does Length Boost Target or Background More?",
                 fontsize=13, y=1.02)
    fig.tight_layout()
    fig.savefig(output_dir / "target_background_decomposition.png", dpi=150,
                bbox_inches="tight")
    plt.close(fig)
    print("  Saved target_background_decomposition.png")


# ============================================================================
# Plot 4: Order Sensitivity
# ============================================================================

def plot_order_sensitivity(metadata, output_dir):
    """Compare forward vs reverse concatenation order at each length."""
    fig, ax = plt.subplots(figsize=(7, 5))

    fwd = metadata[metadata["category"] == "concatenated_forward"].sort_values("length")
    rev = metadata[metadata["category"] == "concatenated_reverse"].sort_values("length")

    lengths = fwd["length"].values
    fwd_specs = fwd["specificity"].values
    rev_specs = rev["specificity"].values

    x = np.arange(len(lengths))
    width = 0.35

    bars1 = ax.bar(x - width / 2, fwd_specs, width, color=C_CONCAT,
                   label="Rank order (1→N)", edgecolor="white")
    bars2 = ax.bar(x + width / 2, rev_specs, width, color=C_REVERSE,
                   label="Reverse order (N→1)", edgecolor="white")

    # Add value labels
    for bar in bars1:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.02,
                f"{bar.get_height():.3f}", ha="center", va="bottom", fontsize=8)
    for bar in bars2:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.02,
                f"{bar.get_height():.3f}", ha="center", va="bottom", fontsize=8)

    # Add difference annotation
    for i, (f, r) in enumerate(zip(fwd_specs, rev_specs)):
        diff = f - r
        sign = "+" if diff > 0 else ""
        ax.text(x[i], max(f, r) + 0.08, f"diff={sign}{diff:.3f}",
                ha="center", fontsize=7, color="gray")

    ax.set_xticks(x)
    ax.set_xticklabels([f"{l}bp" for l in lengths])
    ax.set_xlabel("Sequence length", fontsize=11)
    ax.set_ylabel("MHB specificity", fontsize=11)
    ax.set_title("Order Sensitivity: Forward vs Reverse Concatenation", fontsize=12)
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3, axis="y")

    fig.tight_layout()
    fig.savefig(output_dir / "order_sensitivity.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("  Saved order_sensitivity.png")


# ============================================================================
# Plot 5: Controls Comparison
# ============================================================================

def plot_controls_comparison(metadata, output_dir):
    """Compare optimized concatenation vs random vs padding at each length."""
    fig, ax = plt.subplots(figsize=(8, 5))

    lengths = [400, 600, 800, 1000]

    # Get data for each category
    fwd = metadata[metadata["category"] == "concatenated_forward"].sort_values("length")
    rand = metadata[metadata["category"] == "random_control"].sort_values("length")
    pad = metadata[metadata["category"] == "padding_control"].sort_values("length")

    x = np.arange(len(lengths))
    width = 0.25

    bars1 = ax.bar(x - width, fwd["specificity"].values, width, color=C_CONCAT,
                   label="Optimized concat", edgecolor="white")
    bars2 = ax.bar(x, pad["specificity"].values, width, color=C_PADDING,
                   label="Top-1 + padding", edgecolor="white")
    bars3 = ax.bar(x + width, rand["specificity"].values, width, color=C_RANDOM,
                   label="Random DNA", edgecolor="white")

    # Value labels
    for bars in [bars1, bars2, bars3]:
        for bar in bars:
            val = bar.get_height()
            y_pos = val + 0.02 if val >= 0 else val - 0.06
            ax.text(bar.get_x() + bar.get_width() / 2, y_pos,
                    f"{val:.2f}", ha="center", va="bottom", fontsize=7)

    # Individual baseline reference
    ind = metadata[metadata["category"] == "individual"]
    ind_mean = ind["specificity"].mean()
    ax.axhline(ind_mean, ls="--", color=C_INDIVIDUAL, alpha=0.7,
               label=f"Individual 200bp mean ({ind_mean:.2f})")

    ax.set_xticks(x)
    ax.set_xticklabels([f"{l}bp" for l in lengths])
    ax.set_xlabel("Sequence length", fontsize=11)
    ax.set_ylabel("MHB specificity", fontsize=11)
    ax.set_title("Controls: Optimized vs Random vs Padded", fontsize=12)
    ax.legend(fontsize=9, loc="best")
    ax.grid(True, alpha=0.3, axis="y")
    ax.axhline(0, color="black", lw=0.5)

    fig.tight_layout()
    fig.savefig(output_dir / "controls_comparison.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("  Saved controls_comparison.png")


# ============================================================================
# Plot 6: Temporal Profile
# ============================================================================

def plot_temporal_profile(predictions, output_dir):
    """MHB specificity at all timepoints for the 1000bp construct."""
    task_df = load_task_info()
    if task_df is None:
        print("  Skipping temporal profile (could not load task metadata)")
        return

    celltype_col = get_celltype_col(task_df)

    # Get the 1000bp concatenated forward prediction
    cond_1000 = "concat_top5_forward"
    cond_200 = "individual_rank1"

    if cond_1000 not in predictions or cond_200 not in predictions:
        print("  Skipping temporal profile (missing conditions)")
        return

    # Get all timepoints
    timepoints = sorted(task_df["timepoint"].unique())

    specs_1000 = []
    specs_200 = []
    for tp in timepoints:
        target_mask = (task_df[celltype_col] == TARGET_CELLTYPE) & (task_df["timepoint"] == tp)
        bg_mask = (task_df[celltype_col] != TARGET_CELLTYPE) & (task_df["timepoint"] == tp)

        target_idx = task_df[target_mask].index.values
        bg_idx = task_df[bg_mask].index.values

        if len(target_idx) == 0:
            specs_1000.append(np.nan)
            specs_200.append(np.nan)
            continue

        # 1000bp
        preds = predictions[cond_1000]
        t_mean = preds[target_idx].mean()
        b_mean = preds[bg_idx].mean()
        specs_1000.append(t_mean - b_mean)

        # 200bp
        preds = predictions[cond_200]
        t_mean = preds[target_idx].mean()
        b_mean = preds[bg_idx].mean()
        specs_200.append(t_mean - b_mean)

    fig, ax = plt.subplots(figsize=(8, 5))

    x = range(len(timepoints))
    ax.plot(x, specs_1000, "o-", color=C_CONCAT, lw=2, ms=8,
            label="1000bp (concat top-5)")
    ax.plot(x, specs_200, "s-", color=C_INDIVIDUAL, lw=2, ms=7,
            label="200bp (top-1)")

    ax.set_xticks(x)
    ax.set_xticklabels(timepoints, rotation=45, ha="right")
    ax.set_xlabel("Timepoint", fontsize=11)
    ax.set_ylabel("MHB specificity (target - background)", fontsize=11)
    ax.set_title("Temporal Profile: 1000bp Construct vs 200bp Top-1", fontsize=12)
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)
    ax.axhline(0, color="black", lw=0.5)

    fig.tight_layout()
    fig.savefig(output_dir / "temporal_profile.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    print("  Saved temporal_profile.png")


# ============================================================================
# Main
# ============================================================================

def main():
    args = parse_args()
    predictions_dir = Path(args.predictions_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("Sequence Length Experiment — Analysis")
    print("=" * 60)
    print(f"  Predictions: {predictions_dir}")
    print(f"  Output:      {output_dir}")
    print()

    # Load data
    metadata, predictions = load_data(predictions_dir)
    print(f"Loaded {len(metadata)} conditions, "
          f"{len(next(iter(predictions.values())))} tasks per prediction\n")

    # Sanity checks
    rand_ctrl = metadata[metadata["category"] == "random_control"]
    if len(rand_ctrl) > 0:
        max_rand_spec = rand_ctrl["specificity"].abs().max()
        print(f"Sanity check — max |random specificity|: {max_rand_spec:.4f}")
        if max_rand_spec > 1.0:
            print("  WARNING: Random controls have high specificity — investigate!")
        else:
            print("  OK (random controls near zero)")

    ind = metadata[metadata["category"] == "individual"]
    if len(ind) > 0:
        print(f"Individual 200bp mean specificity: {ind['specificity'].mean():.4f} "
              f"(std={ind['specificity'].std():.4f})")
    print()

    # Generate plots
    print("Generating figures...")
    plot_specificity_vs_length(metadata, output_dir)
    plot_celltype_heatmap(metadata, predictions, output_dir)
    plot_target_background(metadata, output_dir)
    plot_order_sensitivity(metadata, output_dir)
    plot_controls_comparison(metadata, output_dir)
    plot_temporal_profile(predictions, output_dir)

    print(f"\nAll figures saved to {output_dir}/")
    print("Done!")


if __name__ == "__main__":
    main()
