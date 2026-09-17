#!/usr/bin/env python3
"""
Compute log-gap specificity and off-target expression profiles for the
sequence length concatenation experiment.

Metrics (following obj-functions branch conventions):
  - Simple gap:  T - B_mean
  - Log-gap:     log(T + eps) - log(B_mean + eps)
  - Ratio:       T / (B_mean + eps)
  - Off-targets > 50% of target
  - Off-targets > 25% of target
  - Worst off-target identity

Plots:
  1. Log-gap specificity vs length (analog of specificity_vs_length.png)
  2. Per-celltype expression profiles: bar chart for each key condition
  3. Off-target fraction heatmap (% of target) across conditions
  4. Metrics comparison table (simple gap, log-gap, ratio, off-target counts)
"""

import sys, glob, json, argparse
import numpy as np
import pandas as pd
import torch
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def parse_args():
    parser = argparse.ArgumentParser(
        description="Compute log-gap specificity and off-target profiles"
    )
    default_pred = REPO_ROOT / "results/sequence-length-mhb/predictions"
    default_fig = REPO_ROOT / "results/sequence-length-mhb/figures"
    parser.add_argument(
        "--predictions-dir", default=str(default_pred),
        help="Directory containing raw_predictions.npz and condition_metadata.csv",
    )
    parser.add_argument(
        "--output-dir", default=str(default_fig),
        help="Output directory for figures and CSVs",
    )
    return parser.parse_args()

TARGET_CELLTYPE = "midbrain hindbrain boundary"
TIMEPOINT = "16hpf"
EPSILON = 0.1  # same as obj-functions branch

# Colors
C_CONCAT_FWD = "#1976D2"
C_CONCAT_REV = "#7B1FA2"
C_RANDOM = "#757575"
C_PADDING = "#FF8F00"
C_INDIVIDUAL = "#43A047"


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


def compute_all_metrics(predictions, task_df, ct_col):
    """Compute per-celltype activities and summary metrics for each condition."""
    tp_df = task_df[task_df["timepoint"] == TIMEPOINT]
    celltypes = sorted(tp_df[ct_col].unique())

    target_idx = tp_df[tp_df[ct_col] == TARGET_CELLTYPE].index.values
    bg_idx = tp_df[tp_df[ct_col] != TARGET_CELLTYPE].index.values

    results = {}
    for cond_name, preds in predictions.items():
        # Per-celltype mean activity
        ct_activities = {}
        for ct in celltypes:
            ct_idx = tp_df[tp_df[ct_col] == ct].index.values
            ct_activities[ct] = float(preds[ct_idx].mean())

        t_val = float(preds[target_idx].mean())
        bg_vals = np.array([ct_activities[ct] for ct in celltypes if ct != TARGET_CELLTYPE])
        bg_mean = float(bg_vals.mean())
        bg_max = float(bg_vals.max())
        bg_max_ct = [ct for ct in celltypes if ct != TARGET_CELLTYPE][int(bg_vals.argmax())]

        # Metrics
        simple_gap = t_val - bg_mean
        log_gap = np.log(t_val + EPSILON) - np.log(bg_mean + EPSILON)
        ratio = t_val / (bg_mean + EPSILON)
        n_above_50 = int((bg_vals > t_val * 0.5).sum())
        n_above_25 = int((bg_vals > t_val * 0.25).sum())
        n_offtargets = len(bg_vals)

        results[cond_name] = {
            "target": t_val,
            "bg_mean": bg_mean,
            "bg_max": bg_max,
            "bg_max_celltype": bg_max_ct,
            "simple_gap": simple_gap,
            "log_gap": log_gap,
            "ratio": ratio,
            "n_above_50pct": n_above_50,
            "n_above_25pct": n_above_25,
            "n_offtargets": n_offtargets,
            "ct_activities": ct_activities,
        }
    return results, celltypes


def print_metrics_table(metrics, metadata):
    """Print a formatted metrics comparison table."""
    print("\n" + "=" * 130)
    print(f"{'Condition':<35} {'Length':>5} {'Target':>7} {'BG_mean':>8} "
          f"{'Gap':>7} {'LogGap':>7} {'Ratio':>7} "
          f"{'BG_max':>7} {'BG_max_ct':<25} {'>50%':>5} {'>25%':>5}")
    print("-" * 130)

    for _, row in metadata.iterrows():
        cond = row["condition"]
        if cond not in metrics:
            continue
        m = metrics[cond]
        print(f"{cond:<35} {row['length']:>5} {m['target']:>7.3f} {m['bg_mean']:>8.3f} "
              f"{m['simple_gap']:>7.3f} {m['log_gap']:>7.3f} {m['ratio']:>7.2f}x "
              f"{m['bg_max']:>7.3f} {m['bg_max_celltype']:<25} "
              f"{m['n_above_50pct']:>3}/{m['n_offtargets']:<2} "
              f"{m['n_above_25pct']:>3}/{m['n_offtargets']:<2}")
    print("=" * 130)


# ============================================================================
# Plot 1: Log-gap specificity vs length
# ============================================================================

def plot_log_gap_vs_length(metrics, metadata, fig_dir):
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    ind = metadata[metadata["category"] == "individual"]
    fwd = metadata[metadata["category"] == "concatenated_forward"].sort_values("length")
    rev = metadata[metadata["category"] == "concatenated_reverse"].sort_values("length")
    rand = metadata[metadata["category"] == "random_control"].sort_values("length")
    pad = metadata[metadata["category"] == "padding_control"].sort_values("length")

    for ax, metric_key, ylabel, title in [
        (axes[0], "log_gap", "Log-gap specificity\nlog(T+eps) - log(B+eps)", "Log-Gap Specificity vs Length"),
        (axes[1], "ratio", "Target / Background ratio", "Expression Ratio vs Length"),
    ]:
        ind_vals = [metrics[c]["log_gap" if metric_key == "log_gap" else "ratio"]
                    for c in ind["condition"]]
        ind_mean = np.mean(ind_vals)
        ind_std = np.std(ind_vals)

        # Individual points
        ax.scatter([200] * len(ind_vals), ind_vals, c=C_INDIVIDUAL, s=60, zorder=5,
                   alpha=0.7, label="Individual 200bp")

        # Forward concat
        fwd_vals = [metrics[c][metric_key] for c in fwd["condition"]]
        ax.plot([200] + fwd["length"].tolist(), [ind_mean] + fwd_vals,
                "o-", color=C_CONCAT_FWD, lw=2, ms=8, label="Concat (rank order)", zorder=4)

        # Reverse concat
        rev_vals = [metrics[c][metric_key] for c in rev["condition"]]
        ax.plot([200] + rev["length"].tolist(), [ind_mean] + rev_vals,
                "s--", color=C_CONCAT_REV, lw=2, ms=7, label="Concat (reverse)", zorder=4)

        # Random
        rand_vals = [metrics[c][metric_key] for c in rand["condition"]]
        ax.plot(rand["length"], rand_vals, "x-", color=C_RANDOM, lw=1.5, ms=8,
                label="Random DNA", zorder=3)

        # Padding
        pad_vals = [metrics[c][metric_key] for c in pad["condition"]]
        ax.plot(pad["length"], pad_vals, "^-", color=C_PADDING, lw=1.5, ms=7,
                label="Top-1 + padding", zorder=3)

        ax.axhspan(ind_mean - ind_std, ind_mean + ind_std, alpha=0.1, color=C_INDIVIDUAL)
        ax.axhline(ind_mean, ls=":", color=C_INDIVIDUAL, alpha=0.5)
        ax.set_xlabel("Sequence length (bp)", fontsize=11)
        ax.set_ylabel(ylabel, fontsize=11)
        ax.set_title(title, fontsize=12)
        ax.legend(fontsize=8, loc="best")
        ax.set_xticks([200, 400, 600, 800, 1000])
        ax.grid(True, alpha=0.3)

    fig.tight_layout()
    fig.savefig(fig_dir / "log_gap_and_ratio_vs_length.png", dpi=150, bbox_inches="tight")
    fig.savefig(fig_dir / "log_gap_and_ratio_vs_length.pdf", bbox_inches="tight")
    plt.close(fig)
    print("  Saved log_gap_and_ratio_vs_length.{png,pdf}")


# ============================================================================
# Plot 2: Per-celltype expression bar charts for key conditions
# ============================================================================

def plot_celltype_bar_profiles(metrics, celltypes, fig_dir):
    """Horizontal bar chart: per-celltype activity for key conditions."""
    key_conditions = [
        ("individual_rank1", "200bp (top-1)", C_INDIVIDUAL),
        ("concat_top3_forward", "600bp fwd (top-3)", C_CONCAT_FWD),
        ("concat_top3_reverse", "600bp rev (top-3)", C_CONCAT_REV),
        ("concat_top5_forward", "1000bp fwd (top-5)", "#90CAF9"),
        ("concat_top5_reverse", "1000bp rev (top-5)", "#CE93D8"),
    ]

    # Sort celltypes by activity in individual_rank1
    act_rank1 = metrics["individual_rank1"]["ct_activities"]
    cts_sorted = sorted(celltypes, key=lambda ct: act_rank1[ct], reverse=True)

    fig, ax = plt.subplots(figsize=(10, max(8, len(cts_sorted) * 0.38)))

    y = np.arange(len(cts_sorted))
    n_conds = len(key_conditions)
    bar_h = 0.8 / n_conds

    for i, (cname, label, color) in enumerate(key_conditions):
        if cname not in metrics:
            continue
        vals = [metrics[cname]["ct_activities"][ct] for ct in cts_sorted]
        ax.barh(y - 0.4 + bar_h * (i + 0.5), vals, bar_h * 0.9,
                label=label, color=color, alpha=0.85)

    ax.set_yticks(y)
    ax.set_yticklabels(cts_sorted, fontsize=8)
    ax.invert_yaxis()

    # Highlight target
    for i, ct in enumerate(cts_sorted):
        if ct == TARGET_CELLTYPE:
            ax.get_yticklabels()[i].set_fontweight("bold")
            ax.get_yticklabels()[i].set_color("red")

    ax.set_xlabel("Predicted activity at 16hpf", fontsize=11)
    ax.set_title("Per-Celltype Expression Profiles\nKey Conditions Compared", fontsize=12)
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(True, alpha=0.3, axis="x")

    fig.tight_layout()
    fig.savefig(fig_dir / "celltype_expression_profiles.png", dpi=150, bbox_inches="tight")
    fig.savefig(fig_dir / "celltype_expression_profiles.pdf", bbox_inches="tight")
    plt.close(fig)
    print("  Saved celltype_expression_profiles.{png,pdf}")


# ============================================================================
# Plot 3: Off-target fraction heatmap
# ============================================================================

def plot_offtarget_fraction_heatmap(metrics, celltypes, fig_dir):
    """Heatmap: each off-target's activity as fraction of target."""
    # Conditions to show
    cond_order = [
        "individual_rank1", "individual_rank2", "individual_rank3",
        "individual_rank4", "individual_rank5",
        "concat_top2_forward", "concat_top3_forward",
        "concat_top4_forward", "concat_top5_forward",
        "concat_top2_reverse", "concat_top3_reverse",
        "concat_top4_reverse", "concat_top5_reverse",
    ]
    cond_order = [c for c in cond_order if c in metrics]

    offtarget_cts = [ct for ct in celltypes if ct != TARGET_CELLTYPE]

    # Build matrix: off-target fraction (activity / target activity)
    matrix = np.zeros((len(offtarget_cts), len(cond_order)))
    for j, cname in enumerate(cond_order):
        t_val = metrics[cname]["target"]
        for i, ct in enumerate(offtarget_cts):
            matrix[i, j] = metrics[cname]["ct_activities"][ct] / (t_val + 0.01)

    # Sort rows by mean fraction (worst off-targets at top)
    sort_idx = np.argsort(matrix.mean(axis=1))[::-1]
    matrix = matrix[sort_idx]
    offtarget_cts_sorted = [offtarget_cts[i] for i in sort_idx]

    # Condition labels
    cond_labels = []
    for c in cond_order:
        if c.startswith("individual"):
            rank = c.split("rank")[1]
            cond_labels.append(f"Ind #{rank}\n200bp")
        elif "forward" in c:
            n = c.split("top")[1].split("_")[0]
            cond_labels.append(f"Fwd {n}\n{int(n)*200}bp")
        elif "reverse" in c:
            n = c.split("top")[1].split("_")[0]
            cond_labels.append(f"Rev {n}\n{int(n)*200}bp")
        else:
            cond_labels.append(c)

    fig, ax = plt.subplots(figsize=(max(10, len(cond_order) * 0.8),
                                     max(7, len(offtarget_cts_sorted) * 0.35)))

    im = ax.imshow(matrix, aspect="auto", cmap="RdYlGn_r", vmin=0, vmax=1.0)

    ax.set_xticks(range(len(cond_labels)))
    ax.set_xticklabels(cond_labels, rotation=45, ha="right", fontsize=7)
    ax.set_yticks(range(len(offtarget_cts_sorted)))
    ax.set_yticklabels(offtarget_cts_sorted, fontsize=8)

    # Annotate cells
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            val = matrix[i, j]
            color = "white" if val > 0.6 else "black"
            ax.text(j, i, f"{val:.0%}", ha="center", va="center", fontsize=5.5, color=color)

    # Add threshold lines in colorbar
    cb = plt.colorbar(im, ax=ax, label="Activity as fraction of target", shrink=0.7)
    cb.ax.axhline(0.50, color="red", lw=1.5, ls="--")
    cb.ax.axhline(0.25, color="orange", lw=1, ls="--")

    ax.set_title("Off-Target Expression as Fraction of MHB Target\n"
                 "(red dashed = 50%, orange dashed = 25%)", fontsize=11)

    # Add vertical separator between individual and concat groups
    ax.axvline(4.5, color="white", lw=2)
    ax.axvline(8.5, color="white", lw=2)

    fig.tight_layout()
    fig.savefig(fig_dir / "offtarget_fraction_heatmap.png", dpi=150, bbox_inches="tight")
    fig.savefig(fig_dir / "offtarget_fraction_heatmap.pdf", bbox_inches="tight")
    plt.close(fig)
    print("  Saved offtarget_fraction_heatmap.{png,pdf}")


# ============================================================================
# Plot 4: Off-target count summary
# ============================================================================

def plot_offtarget_counts(metrics, metadata, fig_dir):
    """Bar chart: number of off-targets above 50% and 25% threshold."""
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    fwd = metadata[metadata["category"] == "concatenated_forward"].sort_values("length")
    rev = metadata[metadata["category"] == "concatenated_reverse"].sort_values("length")
    ind = metadata[metadata["category"] == "individual"]

    ind_mean_50 = np.mean([metrics[c]["n_above_50pct"] for c in ind["condition"]])
    ind_mean_25 = np.mean([metrics[c]["n_above_25pct"] for c in ind["condition"]])

    for ax, thresh, ind_ref, title in [
        (axes[0], "n_above_50pct", ind_mean_50, "Off-targets > 50% of Target"),
        (axes[1], "n_above_25pct", ind_mean_25, "Off-targets > 25% of Target"),
    ]:
        fwd_vals = [metrics[c][thresh] for c in fwd["condition"]]
        rev_vals = [metrics[c][thresh] for c in rev["condition"]]
        lengths = fwd["length"].values

        x = np.arange(len(lengths))
        width = 0.35
        ax.bar(x - width / 2, fwd_vals, width, color=C_CONCAT_FWD,
               label="Forward", edgecolor="white")
        ax.bar(x + width / 2, rev_vals, width, color=C_CONCAT_REV,
               label="Reverse", edgecolor="white")

        # Value labels
        for i, (f, r) in enumerate(zip(fwd_vals, rev_vals)):
            ax.text(x[i] - width / 2, f + 0.2, str(f), ha="center", fontsize=9)
            ax.text(x[i] + width / 2, r + 0.2, str(r), ha="center", fontsize=9)

        ax.axhline(ind_ref, ls="--", color=C_INDIVIDUAL, alpha=0.7,
                   label=f"200bp mean ({ind_ref:.1f})")

        n_total = metrics[fwd["condition"].iloc[0]]["n_offtargets"]
        ax.set_ylim(0, n_total + 1)
        ax.set_xticks(x)
        ax.set_xticklabels([f"{l}bp" for l in lengths])
        ax.set_xlabel("Sequence length", fontsize=11)
        ax.set_ylabel(f"Number of off-targets (of {n_total})", fontsize=11)
        ax.set_title(title, fontsize=12)
        ax.legend(fontsize=9)
        ax.grid(True, alpha=0.3, axis="y")

    fig.tight_layout()
    fig.savefig(fig_dir / "offtarget_counts_vs_length.png", dpi=150, bbox_inches="tight")
    fig.savefig(fig_dir / "offtarget_counts_vs_length.pdf", bbox_inches="tight")
    plt.close(fig)
    print("  Saved offtarget_counts_vs_length.{png,pdf}")


# ============================================================================
# Main
# ============================================================================

def main():
    args = parse_args()
    pred_dir = Path(args.predictions_dir)
    fig_dir = Path(args.output_dir)
    fig_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("Specificity Metrics Analysis (Log-Gap + Off-Target Profiles)")
    print("=" * 60)
    print(f"  Predictions: {pred_dir}")
    print(f"  Output:      {fig_dir}")
    print()

    # Load data
    metadata = pd.read_csv(pred_dir / "condition_metadata.csv")
    raw = np.load(pred_dir / "raw_predictions.npz")
    predictions = {name: raw[name] for name in raw.files}
    print(f"Loaded {len(predictions)} conditions\n")

    # Load task info
    task_df = load_task_df()
    ct_col = get_celltype_col(task_df)

    # Compute all metrics
    print("Computing metrics...")
    metrics, celltypes = compute_all_metrics(predictions, task_df, ct_col)

    # Print table
    print_metrics_table(metrics, metadata)

    # Save metrics CSV
    rows = []
    for cond, m in metrics.items():
        meta_row = metadata[metadata["condition"] == cond].iloc[0]
        rows.append({
            "condition": cond,
            "category": meta_row["category"],
            "length": int(meta_row["length"]),
            "target": m["target"],
            "bg_mean": m["bg_mean"],
            "bg_max": m["bg_max"],
            "bg_max_celltype": m["bg_max_celltype"],
            "simple_gap": m["simple_gap"],
            "log_gap": m["log_gap"],
            "ratio": m["ratio"],
            "n_above_50pct": m["n_above_50pct"],
            "n_above_25pct": m["n_above_25pct"],
            "n_offtargets": m["n_offtargets"],
        })
    metrics_df = pd.DataFrame(rows)
    metrics_df.to_csv(pred_dir / "specificity_metrics.csv", index=False)
    print(f"\nSaved specificity_metrics.csv")

    # Save per-celltype activities CSV
    ct_rows = []
    for cond, m in metrics.items():
        for ct, act in m["ct_activities"].items():
            ct_rows.append({
                "condition": cond,
                "celltype": ct,
                "activity": act,
                "is_target": ct == TARGET_CELLTYPE,
                "fraction_of_target": act / (m["target"] + 0.01),
            })
    ct_df = pd.DataFrame(ct_rows)
    ct_df.to_csv(pred_dir / "per_celltype_activities.csv", index=False)
    print(f"Saved per_celltype_activities.csv")

    # Generate plots
    print("\nGenerating figures...")
    plot_log_gap_vs_length(metrics, metadata, fig_dir)
    plot_celltype_bar_profiles(metrics, celltypes, fig_dir)
    plot_offtarget_fraction_heatmap(metrics, celltypes, fig_dir)
    plot_offtarget_counts(metrics, metadata, fig_dir)

    print(f"\nAll done!")


if __name__ == "__main__":
    main()
