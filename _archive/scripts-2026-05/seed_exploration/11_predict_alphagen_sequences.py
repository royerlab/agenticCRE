#!/usr/bin/env python3
"""
Predict DanioDecima activity for AlphaGenome-ft designed sequences.

Takes 50 sequences from AlphaGenome-ft (MHB-optimized), runs them through
DanioDecima at 16hpf, and saves per-celltype predictions + Pareto plots.

Output:
  - alphagen_decima_predictions.csv: 50 rows × all celltypes (+ gap, log_gap)
  - pareto_alphagen_vs_decima.png: Pareto front plots

Usage (GPU required):
  python scripts/seed_exploration/11_predict_alphagen_sequences.py

  # Or via SLURM:
  sbatch scripts/seed_exploration/12_submit_alphagen_predict.sh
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
import torch

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

ALPHAGEN_CSV = os.environ.get(
    "ALPHAGEN_CSV",
    "/hpc/projects/data.science/yangjoon.kim/github_repos/alphagenome-zebrafish/"
    ".claude/worktrees/cre-design/outputs/pareto_mhb/all_sequences.csv",
)

MODEL_DIR = os.environ.get(
    "AGENTICCRE_DECIMA_CHECKPOINT",
    "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/"
    "decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0",
)
DATA_DIR = os.environ.get(
    "DECIMA_DATA_DIR",
    "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/data/celltypes_chrom_split_v1",
)

# Default insertion site: chr4 MHB locus
CHROM = "4"
TSS_START = 29480218
WINDOW_SIZE = 524288
TSS_OFFSET = 163840

# EBFP cargo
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


def parse_args():
    parser = argparse.ArgumentParser(description="Predict DanioDecima for AlphaGenome sequences")
    parser.add_argument("--input-csv", default=ALPHAGEN_CSV)
    parser.add_argument("--output-dir", default=None,
                        help="Output directory (default: same as input CSV dir)")
    parser.add_argument("--device", type=int, default=0)
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Model functions (copied from 02_evolve_with_start_sequence.py)
# ---------------------------------------------------------------------------

def find_checkpoint_file(model_dir):
    checkpoint_files = glob.glob(os.path.join(model_dir, "**", "*epoch*.ckpt"), recursive=True)
    if not checkpoint_files:
        raise FileNotFoundError(f"No epoch checkpoint files found in {model_dir}")
    return sorted(checkpoint_files)[0]


def load_model(checkpoint_path, device):
    print(f"Loading checkpoint: {checkpoint_path}")
    ckpt = torch.load(checkpoint_path, map_location='cpu', weights_only=False)
    state_dict = ckpt['state_dict']
    model_params = ckpt['hyper_parameters']['model_params']
    train_params = ckpt['hyper_parameters']['train_params']
    data_params = ckpt['hyper_parameters'].get('data_params', {})

    src_dir = '/hpc/mydata/mathias.voges/Projects/research/seq2fun/step/decima-main/src/decima/'
    sys.path.insert(0, src_dir)
    from lightning import LightningModel

    model = LightningModel(model_params, train_params, data_params)
    model.load_state_dict(state_dict)
    model = model.to(device)
    model.eval()

    for param in model.parameters():
        param.requires_grad = False

    print("Model loaded successfully")
    return model, data_params


def get_full_sequence(chrom, tss_start, window_size, tss_offset):
    from grelu.sequence.format import intervals_to_strings
    sequence_start = tss_start - tss_offset
    sequence_end = sequence_start + window_size
    seq_df = pd.DataFrame([[chrom, sequence_start, sequence_end]],
                          columns=['chrom', 'start', 'end'])
    full_sequence = intervals_to_strings(seq_df, genome="GRCz11")[0]
    return full_sequence


def place_sequence(full_seq, placed_seq, loc):
    return full_seq[:loc] + placed_seq + full_seq[loc + len(placed_seq):]


def make_prediction(model, full_sequence, element_sequence, window_size, tss_offset):
    from grelu.sequence.format import strings_to_one_hot
    mask = np.zeros(window_size)
    mask[tss_offset:tss_offset + len(element_sequence)] = 1
    seq_one_hot = strings_to_one_hot(full_sequence, add_batch_axis=False)
    mask_tensor = torch.tensor(mask.reshape(1, -1))
    input_tensor = torch.cat((seq_one_hot, mask_tensor), dim=0).float()
    input_tensor = input_tensor.to(model.device)
    with torch.no_grad():
        predictions = model.forward(input_tensor).detach().cpu().numpy()
    return predictions.squeeze()


def filter_celltypes(task_df, target_celltype, timepoint):
    target_mask = (task_df['zebrafish_anatomy_ontology_class_fine'] == target_celltype) & \
                  (task_df['timepoint'] == timepoint)
    background_mask = (task_df['zebrafish_anatomy_ontology_class_fine'] != target_celltype) & \
                     (task_df['timepoint'] == timepoint)
    return task_df[target_mask], task_df[background_mask]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    args = parse_args()

    # Setup
    torch.set_float32_matmul_precision("medium")
    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.device)
    device = torch.device(0)
    torch.backends.cudnn.benchmark = True
    torch.backends.cuda.matmul.allow_tf32 = True

    # Output directory
    input_dir = str(Path(args.input_csv).parent)
    output_dir = args.output_dir or input_dir
    os.makedirs(output_dir, exist_ok=True)

    # Load input sequences
    print("=" * 60)
    print("DanioDecima Prediction for AlphaGenome-ft Sequences")
    print("=" * 60)

    seq_df = pd.read_csv(args.input_csv)
    print(f"Loaded {len(seq_df)} sequences from {args.input_csv}")
    print(f"Columns: {list(seq_df.columns)}")

    # Load model
    checkpoint_path = find_checkpoint_file(MODEL_DIR)
    model, data_params = load_model(checkpoint_path, device)

    # Get task info for celltype mapping
    task_df = pd.DataFrame(data_params['tasks'])
    target_ct, background_ct = filter_celltypes(task_df, TARGET_CELLTYPE, TIMEPOINT)

    # Get all 16hpf celltypes for full prediction matrix
    timepoint_mask = task_df['timepoint'] == TIMEPOINT
    celltypes_16hpf = task_df[timepoint_mask]
    celltype_names = celltypes_16hpf['zebrafish_anatomy_ontology_class_fine'].values
    celltype_indices = celltypes_16hpf.index.values

    target_indices = target_ct.index.values
    background_indices = background_ct.index.values

    print(f"\nCell types at {TIMEPOINT}: {len(celltypes_16hpf)}")
    print(f"  Target ({TARGET_CELLTYPE}): {len(target_ct)} tracks")
    print(f"  Background: {len(background_ct)} tracks")

    # Get genomic context
    print(f"\nLoading genomic context: chr{CHROM}:{TSS_START}")
    full_sequence = get_full_sequence(CHROM, TSS_START, WINDOW_SIZE, TSS_OFFSET)
    print(f"  Full sequence length: {len(full_sequence)}")

    # Predict each sequence
    print(f"\n--- Predicting {len(seq_df)} sequences ---")
    results = []

    for idx, row in seq_df.iterrows():
        seq = row['sequence'].upper().strip()
        seed = row['seed']

        # Place sequence in genomic context
        element_with_cargo = seq + EBFP_SEQ
        full_inserted = place_sequence(full_sequence, element_with_cargo, TSS_OFFSET)

        # Predict
        t0 = time.time()
        preds = make_prediction(model, full_inserted, element_with_cargo, WINDOW_SIZE, TSS_OFFSET)
        dt = time.time() - t0

        # Extract per-celltype values at 16hpf
        celltype_preds = {name: float(preds[ci]) for name, ci in zip(celltype_names, celltype_indices)}

        # Compute summary metrics
        target_mean = float(preds[target_indices].mean())
        background_mean = float(preds[background_indices].mean())
        gap = target_mean - background_mean
        log_gap_01 = np.log(target_mean + 0.1) - np.log(background_mean + 0.1)
        log_gap_001 = np.log(target_mean + 0.01) - np.log(background_mean + 0.01)
        ratio = target_mean / max(background_mean, 1e-6)

        result = {
            'seed': seed,
            'sequence': seq,
            'decima_target_mean': target_mean,
            'decima_background_mean': background_mean,
            'decima_gap': gap,
            'decima_log_gap_01': log_gap_01,
            'decima_log_gap_001': log_gap_001,
            'decima_ratio': ratio,
            # AlphaGenome-ft original scores
            'alphagen_log_gap': row.get('log_gap_score', np.nan),
            'alphagen_target_expr': row.get('target_expression', np.nan),
            'alphagen_pareto': row.get('pareto_optimal', False),
        }
        # Add per-celltype predictions
        result.update({f"ct_{name}": val for name, val in celltype_preds.items()})

        results.append(result)

        if idx % 10 == 0 or idx < 3:
            print(f"  [{idx+1}/{len(seq_df)}] seed={seed}: "
                  f"target={target_mean:.3f}, bg={background_mean:.3f}, "
                  f"gap={gap:.3f}, log_gap={log_gap_01:.3f} ({dt:.1f}s)")

        # Clear GPU cache periodically
        if idx % 20 == 0 and torch.cuda.is_available():
            torch.cuda.empty_cache()

    # Save results
    results_df = pd.DataFrame(results)

    # Save full predictions
    pred_path = os.path.join(output_dir, "alphagen_decima_predictions.csv")
    results_df.to_csv(pred_path, index=False)
    print(f"\nSaved predictions: {pred_path}")
    print(f"  Shape: {results_df.shape}")

    # Print summary
    print(f"\n{'='*60}")
    print(f"SUMMARY")
    print(f"{'='*60}")
    print(f"  DanioDecima Target Mean:  {results_df['decima_target_mean'].mean():.3f} "
          f"+/- {results_df['decima_target_mean'].std():.3f}")
    print(f"  DanioDecima Gap:          {results_df['decima_gap'].mean():.3f} "
          f"+/- {results_df['decima_gap'].std():.3f}")
    print(f"  DanioDecima Log-gap:      {results_df['decima_log_gap_01'].mean():.3f} "
          f"+/- {results_df['decima_log_gap_01'].std():.3f}")

    # Generate Pareto plots (can run on CPU)
    print(f"\n--- Generating Pareto plots ---")
    generate_pareto_plots(results_df, output_dir)

    print(f"\nDone! All outputs in: {output_dir}")


# ---------------------------------------------------------------------------
# Plotting (runs on CPU, no GPU needed)
# ---------------------------------------------------------------------------

def generate_pareto_plots(df, output_dir):
    """Generate Pareto front plots comparing AlphaGenome-ft vs DanioDecima metrics."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    fig, axes = plt.subplots(2, 2, figsize=(16, 14))

    # --- Plot 1: DanioDecima Target vs DanioDecima Log-gap ---
    ax = axes[0, 0]
    pareto_mask = df['alphagen_pareto'].astype(bool)

    ax.scatter(df.loc[~pareto_mask, 'decima_target_mean'],
               df.loc[~pareto_mask, 'decima_log_gap_01'],
               c='#2196F3', s=50, alpha=0.7, edgecolors='white', linewidths=0.3,
               label='Non-Pareto')
    ax.scatter(df.loc[pareto_mask, 'decima_target_mean'],
               df.loc[pareto_mask, 'decima_log_gap_01'],
               c='#E53935', s=100, alpha=0.9, edgecolors='black', linewidths=0.8,
               marker='*', label='AlphaGenome Pareto', zorder=10)

    # Pareto front
    targets = df['decima_target_mean'].values
    loggaps = df['decima_log_gap_01'].values
    pareto_idx = _compute_pareto(targets, loggaps)
    if len(pareto_idx) > 1:
        ax.plot(targets[pareto_idx], loggaps[pareto_idx],
                'k-', alpha=0.4, linewidth=1.5, label='DanioDecima Pareto')

    for _, row in df[pareto_mask].iterrows():
        ax.annotate(f"s{int(row['seed'])}", (row['decima_target_mean'], row['decima_log_gap_01']),
                    textcoords="offset points", xytext=(6, 6), fontsize=8, fontweight='bold')

    r = np.corrcoef(targets, loggaps)[0, 1]
    ax.text(0.05, 0.95, f"r = {r:.3f}", transform=ax.transAxes, fontsize=11,
            fontweight='bold', va='top',
            bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))
    ax.set_xlabel("DanioDecima Target Expression", fontsize=12)
    ax.set_ylabel("DanioDecima Log-gap (ε=0.1)", fontsize=12)
    ax.set_title("DanioDecima: Target vs Log-gap", fontsize=13)
    ax.legend(fontsize=9)
    ax.grid(True, alpha=0.15)

    # --- Plot 2: DanioDecima Target vs DanioDecima Gap ---
    ax = axes[0, 1]
    gaps = df['decima_gap'].values

    ax.scatter(df.loc[~pareto_mask, 'decima_target_mean'],
               df.loc[~pareto_mask, 'decima_gap'],
               c='#2196F3', s=50, alpha=0.7, edgecolors='white', linewidths=0.3)
    ax.scatter(df.loc[pareto_mask, 'decima_target_mean'],
               df.loc[pareto_mask, 'decima_gap'],
               c='#E53935', s=100, alpha=0.9, edgecolors='black', linewidths=0.8,
               marker='*', zorder=10)

    pareto_idx_gap = _compute_pareto(targets, gaps)
    if len(pareto_idx_gap) > 1:
        ax.plot(targets[pareto_idx_gap], gaps[pareto_idx_gap], 'k-', alpha=0.4, linewidth=1.5)

    r_gap = np.corrcoef(targets, gaps)[0, 1]
    ax.text(0.05, 0.95, f"r = {r_gap:.3f}", transform=ax.transAxes, fontsize=11,
            fontweight='bold', va='top',
            bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))
    ax.set_xlabel("DanioDecima Target Expression", fontsize=12)
    ax.set_ylabel("DanioDecima Specificity (gap)", fontsize=12)
    ax.set_title("DanioDecima: Target vs Gap", fontsize=13)
    ax.grid(True, alpha=0.15)

    # --- Plot 3: AlphaGenome scores vs DanioDecima scores ---
    ax = axes[1, 0]
    ax.scatter(df['alphagen_target_expr'], df['decima_target_mean'],
               c='#4CAF50', s=50, alpha=0.7, edgecolors='white', linewidths=0.3)
    ax.scatter(df.loc[pareto_mask, 'alphagen_target_expr'],
               df.loc[pareto_mask, 'decima_target_mean'],
               c='#E53935', s=100, alpha=0.9, edgecolors='black', linewidths=0.8,
               marker='*', zorder=10)

    r_cross = np.corrcoef(df['alphagen_target_expr'].values, targets)[0, 1]
    ax.text(0.05, 0.95, f"r = {r_cross:.3f}", transform=ax.transAxes, fontsize=11,
            fontweight='bold', va='top',
            bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))
    ax.set_xlabel("AlphaGenome-ft Target Expression", fontsize=12)
    ax.set_ylabel("DanioDecima Target Expression", fontsize=12)
    ax.set_title("Cross-model: Target Expression Agreement", fontsize=13)
    ax.grid(True, alpha=0.15)

    # --- Plot 4: AlphaGenome log-gap vs DanioDecima log-gap ---
    ax = axes[1, 1]
    ax.scatter(df['alphagen_log_gap'], df['decima_log_gap_01'],
               c='#FF9800', s=50, alpha=0.7, edgecolors='white', linewidths=0.3)
    ax.scatter(df.loc[pareto_mask, 'alphagen_log_gap'],
               df.loc[pareto_mask, 'decima_log_gap_01'],
               c='#E53935', s=100, alpha=0.9, edgecolors='black', linewidths=0.8,
               marker='*', zorder=10)

    r_loggap = np.corrcoef(df['alphagen_log_gap'].values, loggaps)[0, 1]
    ax.text(0.05, 0.95, f"r = {r_loggap:.3f}", transform=ax.transAxes, fontsize=11,
            fontweight='bold', va='top',
            bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))
    ax.set_xlabel("AlphaGenome-ft Log-gap", fontsize=12)
    ax.set_ylabel("DanioDecima Log-gap (ε=0.1)", fontsize=12)
    ax.set_title("Cross-model: Log-gap Agreement", fontsize=13)
    ax.grid(True, alpha=0.15)

    fig.suptitle("AlphaGenome-ft Sequences Evaluated by DanioDecima (MHB, 16hpf)\n"
                 "50 sequences, red stars = AlphaGenome Pareto-optimal",
                 fontsize=14, y=1.02)
    plt.tight_layout()

    out = os.path.join(output_dir, "pareto_alphagen_vs_decima.png")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {out}")


def _compute_pareto(x, y):
    """Compute Pareto front (maximize both). Returns sorted indices."""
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


if __name__ == "__main__":
    main()
