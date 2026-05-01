#!/usr/bin/env python3
"""
Pareto diagnosis plots for the completed 80-condition sweep.

Two modes:
  1. --predict: Run DanioDecima on all 80 final sequences to get per-celltype
     predictions (requires GPU). Saves predictions CSV.
  2. --plot: Generate diagnosis plots from saved predictions (CPU only).

Plots:
  1. Pareto front: x=gap, y=target expression, color=% off-targets >50% of target
  2. Same scatter, colored by objective function
  3. Target vs Log-gap, colored by objective, with Pareto front
  4. Per-celltype heatmap: 80 sequences × all celltypes
  5. Off-target leakage distribution by objective
  6. Seed consistency across objectives

Usage:
    # Step 1: Run predictions (GPU)
    sbatch scripts/seed_exploration/15_submit_diagnosis.sh

    # Step 2: Generate plots (CPU, after predictions complete)
    python scripts/seed_exploration/14_pareto_diagnosis.py --plot
"""

import argparse
import csv
import glob
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SWEEP_DIR = "results/pareto-sweep-midbrain_hindbrain_boundary"

MODEL_DIR = (
    "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/"
    "decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
)
DATA_DIR = "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/data/celltypes_chrom_split_v1"

CHROM = "4"
TSS_START = 29480218
WINDOW_SIZE = 524288
TSS_OFFSET = 163840

EBFP_SEQ = (
    "ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGT"
    "AAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGA"
    "AGTTCATCTGCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCG"
    "TGCAGTGCTTCAGCCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAG"
    "GCTACGTCCAGGAGCGCACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGT"
    "TCGAGGGCGACACCCTGGTGAACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCC"
    "TGGGGCACAAGCTCGAGTACAACTTCAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGG"
    "CATCAAGGCCAACTTCAAGATCCGCCACAATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAG"
    "CAGAACACCCCCATCGGCGACGGCCCCGTGCTGCTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCC"
    "TGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGTCCTGCTGGAGTTCGTGACCGCCGCCGGCATCAC"
    "TCACGGCATGGACGAGCTGTACAAG"
)

TARGET_CELLTYPE = "midbrain hindbrain boundary"
TIMEPOINT = "16hpf"

OBJECTIVE_META = {
    "simple": {"label": "Gap (T - B)", "color": "#2196F3", "marker": "o"},
    "log_gap_eps01": {"label": "Log-gap (ε=0.1)", "color": "#4CAF50", "marker": "s"},
    "log_gap_eps001": {"label": "Log-gap (ε=0.01)", "color": "#FF9800", "marker": "D"},
    "target_only": {"label": "Target only", "color": "#E53935", "marker": "^"},
}


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--predict", action="store_true", help="Run DanioDecima predictions (GPU)")
    parser.add_argument("--plot", action="store_true", help="Generate plots (CPU)")
    parser.add_argument("--repo-root", default=None)
    parser.add_argument("--device", type=int, default=0)
    return parser.parse_args()


def find_repo_root():
    path = Path(__file__).resolve()
    for parent in [path] + list(path.parents):
        if (parent / ".git").exists():
            return parent
    return Path.cwd()


# ---------------------------------------------------------------------------
# PREDICT MODE: Run DanioDecima on all 80 final sequences
# ---------------------------------------------------------------------------

def run_predictions(repo_root, device):
    """Load all 80 final sequences and predict per-celltype expression."""
    import torch

    torch.set_float32_matmul_precision("medium")
    os.environ["CUDA_VISIBLE_DEVICES"] = str(device)
    dev = torch.device(0)
    torch.backends.cudnn.benchmark = True
    torch.backends.cuda.matmul.allow_tf32 = True

    # Import model functions
    sys.path.insert(0, str(repo_root / "scripts" / "seed_exploration"))
    # Load model functions directly to avoid import issues
    from importlib.util import spec_from_file_location, module_from_spec
    spec = spec_from_file_location(
        "evolve", str(repo_root / "scripts/seed_exploration/02_evolve_with_start_sequence.py"))
    evolve_mod = module_from_spec(spec)
    spec.loader.exec_module(evolve_mod)

    # Load model
    checkpoint_path = evolve_mod.find_checkpoint_file(MODEL_DIR)
    model, data_params = evolve_mod.load_model(checkpoint_path, dev)

    # Get celltype info
    task_df = pd.DataFrame(data_params['tasks'])
    timepoint_mask = task_df['timepoint'] == TIMEPOINT
    celltypes_16hpf = task_df[timepoint_mask]
    celltype_names = celltypes_16hpf['zebrafish_anatomy_ontology_class_fine'].values
    celltype_indices = celltypes_16hpf.index.values

    target_mask = (task_df['zebrafish_anatomy_ontology_class_fine'] == TARGET_CELLTYPE) & \
                  (task_df['timepoint'] == TIMEPOINT)
    target_indices = task_df[target_mask].index.values
    bg_indices = celltypes_16hpf[
        celltypes_16hpf['zebrafish_anatomy_ontology_class_fine'] != TARGET_CELLTYPE
    ].index.values

    print(f"Cell types at {TIMEPOINT}: {len(celltypes_16hpf)}")
    print(f"  Target ({TARGET_CELLTYPE}): {len(target_indices)} tracks")
    print(f"  Background: {len(bg_indices)} tracks")

    # Get genomic context
    full_sequence = evolve_mod.get_full_sequence(CHROM, TSS_START, WINDOW_SIZE, TSS_OFFSET)

    # Discover all 80 final sequences
    sweep_dir = repo_root / SWEEP_DIR
    results = []

    for obj_dir in sorted(sweep_dir.iterdir()):
        if not obj_dir.is_dir() or obj_dir.name in ("logs", "figures"):
            continue
        obj_name = obj_dir.name

        for seed_dir in sorted(obj_dir.iterdir()):
            if not seed_dir.is_dir():
                continue
            csvs = list(seed_dir.glob("evolved_promoter_*_single.csv"))
            if not csvs:
                continue

            seed_match = re.search(r"seed_?(\d+)", seed_dir.name)
            seed = int(seed_match.group(1)) if seed_match else -1

            try:
                df = pd.read_csv(csvs[0])
                if len(df) == 0:
                    continue
                final_seq = df["Current_Element"].iloc[-1]
                final_round = int(df["Round"].iloc[-1])

                results.append({
                    "objective": obj_name,
                    "seed": seed,
                    "sequence": final_seq,
                    "n_rounds": final_round,
                    "csv_gap": float(df.iloc[-1].get("Specificity", 0)),
                    "csv_target": float(df["Target_Mean"].iloc[-1]),
                    "csv_background": float(df["Background_Mean"].iloc[-1]),
                })
            except Exception as e:
                print(f"  ERROR: {obj_name}/{seed_dir.name}: {e}")

    print(f"\nLoaded {len(results)} final sequences")

    # Predict each
    print(f"\n--- Predicting {len(results)} sequences ---")
    for i, r in enumerate(results):
        seq = r["sequence"]
        element_with_cargo = seq + EBFP_SEQ
        full_inserted = evolve_mod.place_sequence(full_sequence, element_with_cargo, TSS_OFFSET)

        t0 = time.time()
        preds = evolve_mod.make_prediction(model, full_inserted, element_with_cargo, WINDOW_SIZE, TSS_OFFSET)
        dt = time.time() - t0

        # Per-celltype values
        for name, ci in zip(celltype_names, celltype_indices):
            r[f"ct_{name}"] = float(preds[ci])

        # Summary metrics
        target_mean = float(preds[target_indices].mean())
        bg_preds = preds[bg_indices]
        bg_mean = float(bg_preds.mean())

        r["pred_target"] = target_mean
        r["pred_background"] = bg_mean
        r["pred_gap"] = target_mean - bg_mean
        r["pred_log_gap_01"] = np.log(target_mean + 0.1) - np.log(bg_mean + 0.1)
        r["pred_log_gap_001"] = np.log(target_mean + 0.01) - np.log(bg_mean + 0.01)
        r["pred_ratio"] = target_mean / max(bg_mean, 1e-6)

        # Off-target leakage: % of bg celltypes with expression > 50% of target
        if target_mean > 0:
            pct_leaky = float((bg_preds > 0.5 * target_mean).sum()) / len(bg_preds) * 100
        else:
            pct_leaky = 100.0
        r["pct_offtarget_above_50pct"] = pct_leaky

        # Max off-target
        r["max_offtarget"] = float(bg_preds.max())
        max_bg_abs_idx = bg_indices[bg_preds.argmax()]
        r["max_offtarget_name"] = task_df.loc[max_bg_abs_idx, 'zebrafish_anatomy_ontology_class_fine']

        if (i + 1) % 10 == 0 or i < 3:
            print(f"  [{i+1}/{len(results)}] {r['objective']}/seed={r['seed']}: "
                  f"T={target_mean:.3f} B={bg_mean:.3f} gap={target_mean-bg_mean:.3f} "
                  f"leaky={pct_leaky:.0f}% ({dt:.1f}s)")

        if i % 20 == 0 and torch.cuda.is_available():
            torch.cuda.empty_cache()

    # Save
    df = pd.DataFrame(results)
    output_dir = sweep_dir / "figures"
    os.makedirs(output_dir, exist_ok=True)
    pred_path = output_dir / "sweep_predictions_percelltype.csv"
    df.to_csv(pred_path, index=False)
    print(f"\nSaved: {pred_path} ({df.shape})")
    return df


# ---------------------------------------------------------------------------
# PLOT MODE: Generate diagnosis figures
# ---------------------------------------------------------------------------

def generate_plots(repo_root):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.colors import Normalize
    from matplotlib import cm

    sweep_dir = repo_root / SWEEP_DIR
    output_dir = sweep_dir / "figures"
    pred_path = output_dir / "sweep_predictions_percelltype.csv"

    if not pred_path.exists():
        print(f"ERROR: {pred_path} not found. Run with --predict first.")
        return

    df = pd.read_csv(pred_path)
    print(f"Loaded {len(df)} predictions from {pred_path}")

    # -----------------------------------------------------------------------
    # Plot 1: Pareto front, x=gap, y=target, color=% leaky off-targets
    # -----------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(10, 8))

    norm = Normalize(vmin=0, vmax=100)
    cmap_leak = cm.RdYlGn_r  # Red=leaky, green=clean

    sc = ax.scatter(
        df["pred_gap"], df["pred_target"],
        c=df["pct_offtarget_above_50pct"], cmap=cmap_leak, norm=norm,
        s=80, alpha=0.85, edgecolors="black", linewidths=0.3, zorder=5,
    )
    cbar = fig.colorbar(sc, ax=ax, label="% off-targets > 50% of target expression")

    # Pareto front (maximize both gap and target)
    pareto_idx = _compute_pareto(df["pred_gap"].values, df["pred_target"].values)
    if len(pareto_idx) > 1:
        ax.plot(df["pred_gap"].values[pareto_idx], df["pred_target"].values[pareto_idx],
                "k-", alpha=0.4, linewidth=2, label=f"Pareto front ({len(pareto_idx)} pts)")

    # Annotate extreme points
    for idx in pareto_idx:
        row = df.iloc[idx]
        ax.annotate(f"s{row['seed']}\n({row['objective'][:3]})",
                    (row["pred_gap"], row["pred_target"]),
                    textcoords="offset points", xytext=(6, -8),
                    fontsize=6, alpha=0.7)

    r = np.corrcoef(df["pred_gap"], df["pred_target"])[0, 1]
    ax.text(0.05, 0.95, f"r = {r:.3f}", transform=ax.transAxes, fontsize=11,
            fontweight="bold", va="top",
            bbox=dict(boxstyle="round", facecolor="lightyellow", alpha=0.8))

    ax.set_xlabel("Specificity (gap = Target - Background)", fontsize=13)
    ax.set_ylabel("Target Expression (MHB)", fontsize=13)
    ax.set_title("MHB Pareto: Gap vs Target Expression\n"
                 "Color = % off-target cell types with >50% of target activity",
                 fontsize=13)
    ax.legend(fontsize=9, loc="lower right")
    ax.grid(True, alpha=0.15)

    plt.tight_layout()
    fig.savefig(output_dir / "diag_01_pareto_gap_vs_target_leakage.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: diag_01_pareto_gap_vs_target_leakage.png")

    # -----------------------------------------------------------------------
    # Plot 2: Same scatter, colored by objective function
    # -----------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(18, 8))

    for ax, (xcol, xlabel) in zip(axes, [
        ("pred_gap", "Specificity (gap)"),
        ("pred_log_gap_01", "Log-gap (ε=0.1)"),
    ]):
        for obj_name, meta in OBJECTIVE_META.items():
            obj_df = df[df["objective"] == obj_name]
            ax.scatter(obj_df[xcol], obj_df["pred_target"],
                       color=meta["color"], marker=meta["marker"],
                       s=70, alpha=0.8, edgecolors="white", linewidths=0.3,
                       label=meta["label"])

        # Overall Pareto
        pareto_idx = _compute_pareto(df[xcol].values, df["pred_target"].values)
        if len(pareto_idx) > 1:
            ax.plot(df[xcol].values[pareto_idx], df["pred_target"].values[pareto_idx],
                    "k-", alpha=0.3, linewidth=2, label="Pareto front")

        ax.set_xlabel(xlabel, fontsize=12)
        ax.set_ylabel("Target Expression", fontsize=12)
        ax.legend(fontsize=9)
        ax.grid(True, alpha=0.15)

    fig.suptitle("MHB Pareto: Colored by Objective Function (80 conditions)", fontsize=14, y=1.02)
    plt.tight_layout()
    fig.savefig(output_dir / "diag_02_pareto_by_objective.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: diag_02_pareto_by_objective.png")

    # -----------------------------------------------------------------------
    # Plot 3: Per-celltype heatmap (top 20 sequences by gap)
    # -----------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(14, 10))

    ct_cols = [c for c in df.columns if c.startswith("ct_")]
    ct_names = [c.replace("ct_", "") for c in ct_cols]

    # Sort by gap, take top 20
    top_df = df.nlargest(20, "pred_gap")
    heatmap_data = top_df[ct_cols].values
    row_labels = [f"s{int(r['seed'])} ({r['objective'][:6]}) gap={r['pred_gap']:.2f}"
                  for _, r in top_df.iterrows()]

    im = ax.imshow(heatmap_data, aspect="auto", cmap="YlOrRd")
    ax.set_yticks(range(len(row_labels)))
    ax.set_yticklabels(row_labels, fontsize=8)
    ax.set_xticks(range(len(ct_names)))
    ax.set_xticklabels(ct_names, rotation=60, ha="right", fontsize=8)

    # Highlight target celltype column
    target_col_idx = None
    for i, name in enumerate(ct_names):
        if TARGET_CELLTYPE in name:
            target_col_idx = i
            break
    if target_col_idx is not None:
        ax.axvline(x=target_col_idx - 0.5, color="blue", linewidth=2, alpha=0.5)
        ax.axvline(x=target_col_idx + 0.5, color="blue", linewidth=2, alpha=0.5)

    fig.colorbar(im, ax=ax, label="Predicted expression", shrink=0.6)
    ax.set_title("Top 20 MHB Sequences: Per-Celltype Expression Profile", fontsize=13)
    plt.tight_layout()
    fig.savefig(output_dir / "diag_03_celltype_heatmap_top20.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: diag_03_celltype_heatmap_top20.png")

    # -----------------------------------------------------------------------
    # Plot 4: Off-target leakage distribution by objective
    # -----------------------------------------------------------------------
    fig, axes = plt.subplots(1, 2, figsize=(16, 6))

    # Left: % leaky by objective (box/strip)
    ax = axes[0]
    for i, (obj_name, meta) in enumerate(OBJECTIVE_META.items()):
        obj_df = df[df["objective"] == obj_name]
        jitter = np.random.RandomState(42).uniform(-0.15, 0.15, len(obj_df))
        ax.scatter(np.full(len(obj_df), i) + jitter,
                   obj_df["pct_offtarget_above_50pct"],
                   color=meta["color"], s=40, alpha=0.6, edgecolors="white", linewidths=0.3)
        mean = obj_df["pct_offtarget_above_50pct"].mean()
        ax.errorbar(i, mean, yerr=obj_df["pct_offtarget_above_50pct"].std(),
                    color="black", capsize=5, capthick=1.5, linewidth=1.5, zorder=10)

    ax.set_xticks(range(len(OBJECTIVE_META)))
    ax.set_xticklabels([m["label"] for m in OBJECTIVE_META.values()],
                       rotation=20, ha="right", fontsize=9)
    ax.set_ylabel("% off-targets > 50% of target", fontsize=12)
    ax.set_title("Off-target leakage by objective", fontsize=12)
    ax.grid(True, alpha=0.15, axis="y")

    # Right: max off-target expression by objective
    ax = axes[1]
    for i, (obj_name, meta) in enumerate(OBJECTIVE_META.items()):
        obj_df = df[df["objective"] == obj_name]
        jitter = np.random.RandomState(42).uniform(-0.15, 0.15, len(obj_df))
        ax.scatter(np.full(len(obj_df), i) + jitter,
                   obj_df["max_offtarget"],
                   color=meta["color"], s=40, alpha=0.6, edgecolors="white", linewidths=0.3)
        mean = obj_df["max_offtarget"].mean()
        ax.errorbar(i, mean, yerr=obj_df["max_offtarget"].std(),
                    color="black", capsize=5, capthick=1.5, linewidth=1.5, zorder=10)

    ax.set_xticks(range(len(OBJECTIVE_META)))
    ax.set_xticklabels([m["label"] for m in OBJECTIVE_META.values()],
                       rotation=20, ha="right", fontsize=9)
    ax.set_ylabel("Max off-target expression", fontsize=12)
    ax.set_title("Worst-case off-target by objective", fontsize=12)
    ax.grid(True, alpha=0.15, axis="y")

    fig.suptitle("MHB: Off-Target Leakage Analysis (80 conditions)", fontsize=14, y=1.02)
    plt.tight_layout()
    fig.savefig(output_dir / "diag_04_offtarget_leakage.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: diag_04_offtarget_leakage.png")

    # -----------------------------------------------------------------------
    # Plot 5: Background vs Target, colored by objective (your axis swap)
    # -----------------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(10, 8))

    for obj_name, meta in OBJECTIVE_META.items():
        obj_df = df[df["objective"] == obj_name]
        ax.scatter(obj_df["pred_background"], obj_df["pred_target"],
                   color=meta["color"], marker=meta["marker"],
                   s=70, alpha=0.8, edgecolors="white", linewidths=0.3,
                   label=meta["label"])

    lim = max(df["pred_target"].max(), df["pred_background"].max()) * 1.1
    ax.plot([0, lim], [0, lim], "k--", alpha=0.2, label="T = B")
    ax.set_xlabel("Background Expression (off-target mean)", fontsize=13)
    ax.set_ylabel("Target Expression (MHB)", fontsize=13)
    ax.set_title("MHB: Target vs Background by Objective", fontsize=13)
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.15)

    plt.tight_layout()
    fig.savefig(output_dir / "diag_05_target_vs_background.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: diag_05_target_vs_background.png")

    # -----------------------------------------------------------------------
    # Plot 6: Objective comparison summary (4 metrics)
    # -----------------------------------------------------------------------
    fig, axes = plt.subplots(1, 4, figsize=(20, 5))
    metrics = [
        ("pred_target", "Target Expr"),
        ("pred_gap", "Gap (T-B)"),
        ("pred_log_gap_01", "Log-gap"),
        ("pct_offtarget_above_50pct", "% Leaky off-targets"),
    ]

    for ax, (col, label) in zip(axes, metrics):
        for i, (obj_name, meta) in enumerate(OBJECTIVE_META.items()):
            obj_data = df[df["objective"] == obj_name][col]
            jitter = np.random.RandomState(42).uniform(-0.15, 0.15, len(obj_data))
            ax.scatter(np.full(len(obj_data), i) + jitter, obj_data,
                       color=meta["color"], s=30, alpha=0.6, edgecolors="white", linewidths=0.2)
            ax.errorbar(i, obj_data.mean(), yerr=obj_data.std(),
                        color="black", capsize=4, capthick=1.5, linewidth=1.5, zorder=10)

        ax.set_xticks(range(len(OBJECTIVE_META)))
        ax.set_xticklabels([m["label"] for m in OBJECTIVE_META.values()],
                           rotation=30, ha="right", fontsize=8)
        ax.set_ylabel(label, fontsize=10)
        ax.grid(True, alpha=0.15, axis="y")

    fig.suptitle("MHB: Objective Function Comparison (20 seeds each)", fontsize=14, y=1.02)
    plt.tight_layout()
    fig.savefig(output_dir / "diag_06_objective_summary.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: diag_06_objective_summary.png")

    # Print summary
    print(f"\n{'='*70}")
    print("SUMMARY")
    print(f"{'='*70}")
    for obj_name in OBJECTIVE_META:
        obj_df = df[df["objective"] == obj_name]
        print(f"\n  {OBJECTIVE_META[obj_name]['label']} (n={len(obj_df)}):")
        print(f"    Target:    {obj_df['pred_target'].mean():.3f} ± {obj_df['pred_target'].std():.3f}")
        print(f"    Gap:       {obj_df['pred_gap'].mean():.3f} ± {obj_df['pred_gap'].std():.3f}")
        print(f"    Log-gap:   {obj_df['pred_log_gap_01'].mean():.3f} ± {obj_df['pred_log_gap_01'].std():.3f}")
        print(f"    % Leaky:   {obj_df['pct_offtarget_above_50pct'].mean():.1f}% ± {obj_df['pct_offtarget_above_50pct'].std():.1f}%")
        print(f"    Max OT:    {obj_df['max_offtarget'].mean():.3f} ± {obj_df['max_offtarget'].std():.3f}")

    print(f"\nAll figures saved to: {output_dir}")


def _compute_pareto(x, y):
    n = len(x)
    is_pareto = np.ones(n, dtype=bool)
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            if x[j] >= x[i] and y[j] >= y[i] and (x[j] > x[i] or y[j] > y[i]):
                is_pareto[i] = False
                break
    idx = np.where(is_pareto)[0]
    return idx[np.argsort(x[idx])]


def main():
    args = parse_args()
    repo_root = Path(args.repo_root) if args.repo_root else find_repo_root()

    if args.predict:
        run_predictions(repo_root, args.device)
    elif args.plot:
        generate_plots(repo_root)
    else:
        print("Specify --predict (GPU) or --plot (CPU)")


if __name__ == "__main__":
    main()
