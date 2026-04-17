#!/usr/bin/env python3
"""
Analyze temporal expression profiles of MHB-optimized sequences.

For each of the 4 temporally-optimized sequences:
1. Run DanioCell model forward pass (all 1,047 tracks)
2. Extract MHB expression across all 10 timepoints
3. Create temporal profile line plots
4. Create cell-type × timepoint heatmaps

Requires GPU.
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors

repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

RESULTS = Path("/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell")
FIGS_DIR = RESULTS / "figures"

DANIOCELL_CHECKPOINT_DIR = (
    "/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/"
    "daniocell_experiments_20260406_114453/"
    "pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
)

EBFP_SEQ = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAAC'
    'GGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCT'
    'GCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAG'
    'CCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGC'
    'ACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGA'
    'ACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTT'
    'CAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACA'
    'ATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTG'
    'CTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGT'
    'CCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
)

# Timepoints we optimized for
OPTIMIZED_TPS = ["14-21", "24-34", "48-58", "72-82"]

# All timepoints in DanioCell
ALL_TPS_ORDERED = ["3-4", "5-6", "7-9", "10-12", "14-21", "24-34", "36-46",
                   "48-58", "60-70", "72-82", "84-94", "96-106", "108-118", "120"]


def load_sequences():
    """Load the 4 temporally-optimized sequences."""
    seqs = {}
    for tp in OPTIMIZED_TPS:
        f = RESULTS / "mhb_temporal" / f"tp_{tp}" / "summary.json"
        d = json.load(open(f))
        seqs[tp] = d["best_sequence"]
    return seqs


def predict_all(tools, seqs):
    """Run forward pass for each sequence, return predictions dict."""
    predictions = {}
    for tp, seq in seqs.items():
        print(f"  Predicting for sequence optimized @ {tp} hpf...")
        sys.stdout.flush()
        t0 = time.time()
        preds = tools.predict_activity(seq, cargo_seq=EBFP_SEQ)
        print(f"    Done in {time.time()-t0:.1f}s, shape={preds.shape}")
        predictions[tp] = preds
    return predictions


def build_expression_table(tools, predictions):
    """
    Build a DataFrame: rows = (celltype, timepoint), columns = optimized_for_tp.
    """
    task_df = tools.task_df.copy()

    # Detect column names
    ct_col = 'identity.super' if 'identity.super' in task_df.columns else 'cell_type'
    tp_col = 'stage.group' if 'stage.group' in task_df.columns else 'timepoint'

    records = []
    for opt_tp, preds in predictions.items():
        for idx in range(len(task_df)):
            records.append({
                'optimized_for': opt_tp,
                'celltype': task_df.iloc[idx][ct_col],
                'timepoint': task_df.iloc[idx][tp_col],
                'predicted_expression': float(preds[idx]),
            })

    df = pd.DataFrame(records)
    return df


def plot_mhb_temporal_profiles(expr_df, figs_dir):
    """
    Line plot: MHB predicted expression across all timepoints,
    one line per optimized sequence.
    """
    mhb_df = expr_df[expr_df['celltype'] == 'midbrain-hindbrain boundary'].copy()

    # Order timepoints
    tp_order = [tp for tp in ALL_TPS_ORDERED if tp in mhb_df['timepoint'].unique()]
    mhb_df['tp_idx'] = mhb_df['timepoint'].map({tp: i for i, tp in enumerate(tp_order)})
    mhb_df = mhb_df.sort_values('tp_idx')

    fig, ax = plt.subplots(figsize=(12, 6))

    colors = {'14-21': '#1f77b4', '24-34': '#ff7f0e', '48-58': '#2ca02c', '72-82': '#d62728'}
    for opt_tp in OPTIMIZED_TPS:
        sub = mhb_df[mhb_df['optimized_for'] == opt_tp]
        ax.plot(sub['tp_idx'], sub['predicted_expression'],
                'o-', color=colors[opt_tp], linewidth=2, markersize=6,
                label=f'Optimized @ {opt_tp} hpf')
        # Mark the target timepoint
        target_row = sub[sub['timepoint'] == opt_tp]
        if len(target_row) > 0:
            ax.plot(target_row['tp_idx'].values[0], target_row['predicted_expression'].values[0],
                    '*', color=colors[opt_tp], markersize=18, zorder=5)

    ax.set_xticks(range(len(tp_order)))
    ax.set_xticklabels([f'{tp}' for tp in tp_order], rotation=45, ha='right')
    ax.set_xlabel('Developmental Stage (hpf)', fontsize=12)
    ax.set_ylabel('Predicted Expression (DanioCell)', fontsize=12)
    ax.set_title('MHB Temporal Expression Profiles\n(star = optimization target timepoint)', fontsize=14)
    ax.legend(fontsize=10, loc='upper left')
    ax.grid(True, alpha=0.3)
    plt.tight_layout()

    for ext in ['png', 'pdf']:
        fig.savefig(figs_dir / f'mhb_temporal_profiles.{ext}', dpi=200)
    plt.close()
    print(f"  Saved mhb_temporal_profiles.png/pdf")


def plot_mhb_vs_background(expr_df, figs_dir):
    """
    Line plot: MHB vs mean background expression across timepoints.
    """
    fig, axes = plt.subplots(2, 2, figsize=(14, 10), sharex=True, sharey=True)

    tp_order = [tp for tp in ALL_TPS_ORDERED if tp in expr_df['timepoint'].unique()]
    tp_idx_map = {tp: i for i, tp in enumerate(tp_order)}

    colors = {'14-21': '#1f77b4', '24-34': '#ff7f0e', '48-58': '#2ca02c', '72-82': '#d62728'}

    for ax, opt_tp in zip(axes.flat, OPTIMIZED_TPS):
        sub = expr_df[expr_df['optimized_for'] == opt_tp].copy()
        sub['tp_idx'] = sub['timepoint'].map(tp_idx_map)
        sub = sub.dropna(subset=['tp_idx'])

        # MHB expression
        mhb = sub[sub['celltype'] == 'midbrain-hindbrain boundary'].sort_values('tp_idx')
        # Background mean (all other cell types)
        bg = sub[sub['celltype'] != 'midbrain-hindbrain boundary'].groupby('tp_idx')['predicted_expression'].mean().reset_index()
        bg = bg.sort_values('tp_idx')

        ax.plot(mhb['tp_idx'], mhb['predicted_expression'], 'o-',
                color=colors[opt_tp], linewidth=2, label='MHB')
        ax.fill_between(bg['tp_idx'], bg['predicted_expression'], alpha=0.3, color='gray', label='Mean background')
        ax.plot(bg['tp_idx'], bg['predicted_expression'], '--', color='gray', linewidth=1)

        # Mark target
        target_row = mhb[mhb['timepoint'] == opt_tp]
        if len(target_row) > 0:
            ax.axvline(x=target_row['tp_idx'].values[0], color=colors[opt_tp],
                       linestyle=':', alpha=0.5, linewidth=2)

        ax.set_title(f'Optimized @ {opt_tp} hpf', fontsize=12, fontweight='bold')
        ax.set_xticks(range(len(tp_order)))
        ax.set_xticklabels([f'{tp}' for tp in tp_order], rotation=45, ha='right', fontsize=8)
        ax.legend(fontsize=9)
        ax.grid(True, alpha=0.3)

    fig.supxlabel('Developmental Stage (hpf)', fontsize=12)
    fig.supylabel('Predicted Expression', fontsize=12)
    fig.suptitle('MHB vs Background Expression — Temporal CREs', fontsize=14)
    plt.tight_layout()

    for ext in ['png', 'pdf']:
        fig.savefig(figs_dir / f'mhb_vs_background_temporal.{ext}', dpi=200)
    plt.close()
    print(f"  Saved mhb_vs_background_temporal.png/pdf")


def plot_celltype_heatmaps(expr_df, figs_dir):
    """
    Heatmap: rows = cell types, columns = timepoints, for each optimized sequence.
    Focus on top cell types by expression variance.
    """
    tp_order = [tp for tp in ALL_TPS_ORDERED if tp in expr_df['timepoint'].unique()]

    fig, axes = plt.subplots(1, 4, figsize=(24, 14), sharey=True)

    # Select top N cell types by max expression across all sequences
    all_max = expr_df.groupby('celltype')['predicted_expression'].max()
    top_celltypes = all_max.nlargest(40).index.tolist()

    for ax, opt_tp in zip(axes.flat, OPTIMIZED_TPS):
        sub = expr_df[(expr_df['optimized_for'] == opt_tp) &
                      (expr_df['celltype'].isin(top_celltypes))].copy()

        pivot = sub.pivot_table(index='celltype', columns='timepoint',
                                values='predicted_expression', aggfunc='first')
        # Reorder columns
        pivot = pivot[[tp for tp in tp_order if tp in pivot.columns]]

        # Sort rows by expression at the optimized timepoint
        if opt_tp in pivot.columns:
            pivot = pivot.sort_values(opt_tp, ascending=True)

        im = ax.imshow(pivot.values, aspect='auto', cmap='YlOrRd',
                        vmin=0, vmax=np.percentile(pivot.values[~np.isnan(pivot.values)], 95))
        ax.set_xticks(range(len(pivot.columns)))
        ax.set_xticklabels(pivot.columns, rotation=45, ha='right', fontsize=7)
        ax.set_title(f'Optimized @ {opt_tp} hpf', fontsize=11, fontweight='bold')

        if ax == axes[0]:
            ax.set_yticks(range(len(pivot.index)))
            ax.set_yticklabels(pivot.index, fontsize=7)
        else:
            ax.set_yticks([])

        # Highlight MHB row
        if 'midbrain-hindbrain boundary' in pivot.index:
            mhb_idx = list(pivot.index).index('midbrain-hindbrain boundary')
            ax.axhline(y=mhb_idx - 0.5, color='cyan', linewidth=1.5)
            ax.axhline(y=mhb_idx + 0.5, color='cyan', linewidth=1.5)

        # Highlight target timepoint column
        if opt_tp in list(pivot.columns):
            col_idx = list(pivot.columns).index(opt_tp)
            ax.axvline(x=col_idx - 0.5, color='cyan', linewidth=1.5, linestyle='--')
            ax.axvline(x=col_idx + 0.5, color='cyan', linewidth=1.5, linestyle='--')

    plt.colorbar(im, ax=axes.tolist(), shrink=0.6, label='Predicted Expression')
    fig.suptitle('Cell Type × Timepoint Expression Heatmaps — Temporal MHB CREs\n(top 40 cell types by max expression; cyan = MHB row, dashed = target timepoint)',
                 fontsize=13)
    plt.tight_layout(rect=[0, 0, 0.95, 0.95])

    for ext in ['png', 'pdf']:
        fig.savefig(figs_dir / f'celltype_timepoint_heatmaps.{ext}', dpi=200)
    plt.close()
    print(f"  Saved celltype_timepoint_heatmaps.png/pdf")


def plot_specificity_heatmap(expr_df, figs_dir):
    """
    Log-ratio heatmap: log(celltype / mean_background) for each (sequence, timepoint).
    Shows specificity rather than raw expression.
    """
    tp_order = [tp for tp in ALL_TPS_ORDERED if tp in expr_df['timepoint'].unique()]

    fig, axes = plt.subplots(1, 4, figsize=(24, 14), sharey=True)

    # Select top cell types
    all_max = expr_df.groupby('celltype')['predicted_expression'].max()
    top_celltypes = all_max.nlargest(40).index.tolist()

    for ax, opt_tp in zip(axes.flat, OPTIMIZED_TPS):
        sub = expr_df[(expr_df['optimized_for'] == opt_tp) &
                      (expr_df['celltype'].isin(top_celltypes))].copy()

        pivot = sub.pivot_table(index='celltype', columns='timepoint',
                                values='predicted_expression', aggfunc='first')
        pivot = pivot[[tp for tp in tp_order if tp in pivot.columns]]

        # Compute log-ratio vs column mean (specificity)
        col_means = pivot.mean(axis=0)
        log_ratio = np.log2((pivot + 0.01) / (col_means + 0.01))

        if opt_tp in pivot.columns:
            log_ratio = log_ratio.sort_values(opt_tp, ascending=True)

        vmax = 3
        im = ax.imshow(log_ratio.values, aspect='auto', cmap='RdBu_r',
                        vmin=-vmax, vmax=vmax)
        ax.set_xticks(range(len(log_ratio.columns)))
        ax.set_xticklabels(log_ratio.columns, rotation=45, ha='right', fontsize=7)
        ax.set_title(f'Optimized @ {opt_tp} hpf', fontsize=11, fontweight='bold')

        if ax == axes[0]:
            ax.set_yticks(range(len(log_ratio.index)))
            ax.set_yticklabels(log_ratio.index, fontsize=7)
        else:
            ax.set_yticks([])

        # Highlight MHB row
        if 'midbrain-hindbrain boundary' in log_ratio.index:
            mhb_idx = list(log_ratio.index).index('midbrain-hindbrain boundary')
            ax.axhline(y=mhb_idx - 0.5, color='lime', linewidth=2)
            ax.axhline(y=mhb_idx + 0.5, color='lime', linewidth=2)

    plt.colorbar(im, ax=axes.tolist(), shrink=0.6, label='log2(expr / mean)')
    fig.suptitle('Specificity Heatmaps (log2 fold over column mean)\n(green = MHB row)',
                 fontsize=13)
    plt.tight_layout(rect=[0, 0, 0.95, 0.95])

    for ext in ['png', 'pdf']:
        fig.savefig(figs_dir / f'specificity_heatmaps.{ext}', dpi=200)
    plt.close()
    print(f"  Saved specificity_heatmaps.png/pdf")


def main():
    FIGS_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("TEMPORAL EXPRESSION PROFILE ANALYSIS")
    print("=" * 80)
    print()

    # Load sequences
    print("[1/5] Loading optimized sequences...")
    seqs = load_sequences()
    for tp, seq in seqs.items():
        print(f"  {tp} hpf: {seq[:40]}...")

    # Load model and predict
    print()
    print("[2/5] Loading DanioCell model and running predictions...")
    sys.stdout.flush()
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
    tools = ZebrafishDecimaTools(
        checkpoint_dir=DANIOCELL_CHECKPOINT_DIR,
        genome='GRCz11',
        tss_location=("4", 29480218),
        window_size=524288,
        tss_offset=163840,
        device='cuda'
    )
    predictions = predict_all(tools, seqs)

    # Build expression table
    print()
    print("[3/5] Building expression table...")
    expr_df = build_expression_table(tools, predictions)
    expr_df.to_csv(FIGS_DIR / "temporal_expression_table.csv", index=False)
    print(f"  Saved temporal_expression_table.csv ({len(expr_df)} rows)")

    # Print MHB temporal profiles summary
    print()
    print("MHB EXPRESSION ACROSS TIMEPOINTS:")
    print("-" * 80)
    mhb = expr_df[expr_df['celltype'] == 'midbrain-hindbrain boundary']
    for opt_tp in OPTIMIZED_TPS:
        sub = mhb[mhb['optimized_for'] == opt_tp].sort_values('timepoint')
        vals = {row['timepoint']: row['predicted_expression'] for _, row in sub.iterrows()}
        line = f"  Opt@{opt_tp:>5s}: "
        for tp in ALL_TPS_ORDERED:
            if tp in vals:
                marker = " **" if tp == opt_tp else ""
                line += f" {tp}={vals[tp]:.2f}{marker}"
        print(line)

    # Generate plots
    print()
    print("[4/5] Generating plots...")
    plot_mhb_temporal_profiles(expr_df, FIGS_DIR)
    plot_mhb_vs_background(expr_df, FIGS_DIR)
    plot_celltype_heatmaps(expr_df, FIGS_DIR)
    plot_specificity_heatmap(expr_df, FIGS_DIR)

    print()
    print("[5/5] Done!")
    print(f"  Figures: {FIGS_DIR}")
    print("=" * 80)


if __name__ == "__main__":
    main()
