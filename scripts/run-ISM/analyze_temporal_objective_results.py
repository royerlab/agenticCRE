#!/usr/bin/env python3
"""
Compare temporal profiles: cell-type-only (log_gap) vs temporal_log_gap (λ=0.1, 0.3).

For each condition, run forward pass and compare:
1. MHB expression across all timepoints (did temporal penalty reduce off-target TPs?)
2. Off-target fraction at each timepoint
3. Side-by-side line plots and heatmaps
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

ALL_TPS = ["3-4", "5-6", "7-9", "10-12", "14-21", "24-34", "36-46",
           "48-58", "60-70", "72-82", "84-94", "96-106", "108-118", "120"]

TARGET_TPS = ["14-21", "48-58", "72-82"]


def load_all_sequences():
    """Load sequences from cell-type-only and temporal objective runs."""
    sequences = {}

    for tp in TARGET_TPS:
        # Cell-type only (λ=0)
        f = RESULTS / "mhb_temporal" / f"tp_{tp}" / "summary.json"
        if f.exists():
            d = json.load(open(f))
            sequences[(tp, "λ=0")] = d["best_sequence"]

        # Temporal objective λ=0.1 and λ=0.3
        for lam in ["0.1", "0.3"]:
            f = RESULTS / "temporal_objective" / f"tp_{tp}_lambda_{lam}" / "summary.json"
            if f.exists():
                d = json.load(open(f))
                sequences[(tp, f"λ={lam}")] = d["best_sequence"]

    return sequences


def predict_all(tools, sequences):
    """Run forward pass for each sequence."""
    predictions = {}
    for key, seq in sequences.items():
        tp, lam = key
        print(f"  Predicting {tp} {lam}...")
        sys.stdout.flush()
        preds = tools.predict_activity(seq, cargo_seq=EBFP_SEQ)
        predictions[key] = preds
    return predictions


def extract_mhb_profiles(tools, predictions):
    """Extract MHB expression across all timepoints for each sequence."""
    task_df = tools.task_df
    ct_col = 'identity.super' if 'identity.super' in task_df.columns else 'cell_type'
    tp_col = 'stage.group' if 'stage.group' in task_df.columns else 'timepoint'

    records = []
    for (opt_tp, lam_label), preds in predictions.items():
        for tp in ALL_TPS:
            mask = (task_df[ct_col] == 'midbrain-hindbrain boundary') & (task_df[tp_col] == tp)
            if mask.sum() > 0:
                mhb_expr = preds[task_df[mask].index.values].mean()
                # Background mean at this timepoint
                bg_mask = (task_df[ct_col] != 'midbrain-hindbrain boundary') & (task_df[tp_col] == tp)
                bg_expr = preds[task_df[bg_mask].index.values].mean() if bg_mask.sum() > 0 else 0
                n_bg = bg_mask.sum()
                # Off-target fraction
                if n_bg > 0 and mhb_expr > 0.01:
                    bg_vals = preds[task_df[bg_mask].index.values]
                    frac_50 = (bg_vals > 0.5 * mhb_expr).sum() / n_bg * 100
                    frac_25 = (bg_vals > 0.25 * mhb_expr).sum() / n_bg * 100
                else:
                    frac_50 = frac_25 = 0

                records.append({
                    'opt_tp': opt_tp, 'lambda': lam_label, 'timepoint': tp,
                    'mhb_expr': float(mhb_expr), 'bg_mean': float(bg_expr),
                    'n_bg_celltypes': int(n_bg),
                    'frac_50pct': frac_50, 'frac_25pct': frac_25,
                })

    return pd.DataFrame(records)


def plot_temporal_comparison(mhb_df, figs_dir):
    """3-panel comparison: one per target timepoint, lines for each λ."""
    fig, axes = plt.subplots(1, 3, figsize=(18, 6), sharey=True)

    tp_idx_map = {tp: i for i, tp in enumerate(ALL_TPS)}
    colors = {"λ=0": '#888888', "λ=0.1": '#2ca02c', "λ=0.3": '#d62728'}
    styles = {"λ=0": '--', "λ=0.1": '-', "λ=0.3": '-'}

    for ax, opt_tp in zip(axes, TARGET_TPS):
        sub = mhb_df[mhb_df['opt_tp'] == opt_tp]

        for lam in ["λ=0", "λ=0.1", "λ=0.3"]:
            lam_sub = sub[sub['lambda'] == lam].copy()
            if len(lam_sub) == 0:
                continue
            lam_sub['tp_idx'] = lam_sub['timepoint'].map(tp_idx_map)
            lam_sub = lam_sub.sort_values('tp_idx')

            label = f"Cell-type only" if lam == "λ=0" else f"Temporal ({lam})"
            ax.plot(lam_sub['tp_idx'], lam_sub['mhb_expr'],
                    styles[lam], color=colors[lam], linewidth=2.5 if lam != "λ=0" else 1.5,
                    marker='o', markersize=5, label=label, alpha=0.9 if lam != "λ=0" else 0.6)

        # Mark target timepoint
        target_idx = tp_idx_map[opt_tp]
        ax.axvline(x=target_idx, color='gold', linewidth=2, linestyle=':', alpha=0.7, label='Target TP')

        ax.set_xticks(range(len(ALL_TPS)))
        ax.set_xticklabels(ALL_TPS, rotation=45, ha='right', fontsize=7)
        ax.set_title(f'MHB optimized @ {opt_tp} hpf', fontsize=12, fontweight='bold')
        ax.legend(fontsize=8, loc='upper right')
        ax.grid(True, alpha=0.3)

    axes[0].set_ylabel('MHB Predicted Expression', fontsize=11)
    fig.supxlabel('Developmental Stage (hpf)', fontsize=11)
    fig.suptitle('Temporal Penalty Effect on MHB Expression Profiles\n(λ=0: cell-type only | λ>0: joint cell-type + temporal)',
                 fontsize=13)
    plt.tight_layout()
    for ext in ['png', 'pdf']:
        fig.savefig(figs_dir / f'temporal_objective_comparison.{ext}', dpi=200)
    plt.close()
    print(f"  Saved temporal_objective_comparison.png/pdf")


def plot_offtarget_comparison(mhb_df, figs_dir):
    """Compare off-target fractions (>50% MHB) across λ values."""
    fig, axes = plt.subplots(1, 3, figsize=(18, 6), sharey=True)

    tp_idx_map = {tp: i for i, tp in enumerate(ALL_TPS)}
    colors = {"λ=0": '#888888', "λ=0.1": '#2ca02c', "λ=0.3": '#d62728'}
    styles = {"λ=0": '--', "λ=0.1": '-', "λ=0.3": '-'}

    for ax, opt_tp in zip(axes, TARGET_TPS):
        sub = mhb_df[mhb_df['opt_tp'] == opt_tp]

        for lam in ["λ=0", "λ=0.1", "λ=0.3"]:
            lam_sub = sub[sub['lambda'] == lam].copy()
            if len(lam_sub) == 0:
                continue
            lam_sub['tp_idx'] = lam_sub['timepoint'].map(tp_idx_map)
            lam_sub = lam_sub.sort_values('tp_idx')

            label = f"Cell-type only" if lam == "λ=0" else f"Temporal ({lam})"
            ax.plot(lam_sub['tp_idx'], lam_sub['frac_50pct'],
                    styles[lam], color=colors[lam], linewidth=2.5 if lam != "λ=0" else 1.5,
                    marker='o', markersize=5, label=label, alpha=0.9 if lam != "λ=0" else 0.6)

        target_idx = tp_idx_map[opt_tp]
        ax.axvline(x=target_idx, color='gold', linewidth=2, linestyle=':', alpha=0.7)

        ax.set_xticks(range(len(ALL_TPS)))
        ax.set_xticklabels(ALL_TPS, rotation=45, ha='right', fontsize=7)
        ax.set_title(f'MHB optimized @ {opt_tp} hpf', fontsize=12, fontweight='bold')
        ax.legend(fontsize=8, loc='upper right')
        ax.grid(True, alpha=0.3)
        ax.set_ylim(0, 80)

    axes[0].set_ylabel('% cell types > 50% of MHB expression', fontsize=10)
    fig.supxlabel('Developmental Stage (hpf)', fontsize=11)
    fig.suptitle('Off-Target Fraction: Cell-type Only vs Temporal Objective\n(lower = more specific)',
                 fontsize=13)
    plt.tight_layout()
    for ext in ['png', 'pdf']:
        fig.savefig(figs_dir / f'temporal_objective_offtarget.{ext}', dpi=200)
    plt.close()
    print(f"  Saved temporal_objective_offtarget.png/pdf")


def print_summary_table(mhb_df):
    """Print a comparison table focusing on target TP and worst off-target TP."""
    print()
    print("=" * 110)
    print("COMPARISON: CELL-TYPE ONLY (λ=0) vs TEMPORAL OBJECTIVE (λ=0.1, 0.3)")
    print("=" * 110)

    for opt_tp in TARGET_TPS:
        print(f"\n--- MHB @ {opt_tp} hpf ---")
        sub = mhb_df[mhb_df['opt_tp'] == opt_tp]

        for lam in ["λ=0", "λ=0.1", "λ=0.3"]:
            lam_sub = sub[sub['lambda'] == lam]
            if len(lam_sub) == 0:
                continue

            # Target timepoint stats
            target_row = lam_sub[lam_sub['timepoint'] == opt_tp]
            if len(target_row) == 0:
                continue
            target_expr = target_row['mhb_expr'].values[0]
            target_frac50 = target_row['frac_50pct'].values[0]

            # Worst non-target timepoint (highest MHB expression)
            nontarget = lam_sub[lam_sub['timepoint'] != opt_tp]
            if len(nontarget) > 0:
                worst_row = nontarget.loc[nontarget['mhb_expr'].idxmax()]
                worst_tp = worst_row['timepoint']
                worst_expr = worst_row['mhb_expr']
                temporal_ratio = worst_expr / target_expr if target_expr > 0.01 else float('inf')
            else:
                worst_tp = "N/A"
                worst_expr = 0
                temporal_ratio = 0

            # Mean non-target MHB expression
            mean_nontarget = nontarget['mhb_expr'].mean() if len(nontarget) > 0 else 0

            print(f"  {lam:>6s}: target_expr={target_expr:.3f}  offtarget_50%={target_frac50:.0f}%  "
                  f"worst_tp={worst_tp}({worst_expr:.3f})  "
                  f"temporal_leak={temporal_ratio:.1%}  "
                  f"mean_other_TPs={mean_nontarget:.3f}")


def main():
    FIGS_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("TEMPORAL OBJECTIVE COMPARISON ANALYSIS")
    print("=" * 80)

    print("\n[1/4] Loading sequences...")
    sequences = load_all_sequences()
    for (tp, lam), seq in sequences.items():
        print(f"  {tp} {lam}: {seq[:40]}...")

    print(f"\n[2/4] Loading model and running {len(sequences)} forward passes...")
    sys.stdout.flush()
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
    tools = ZebrafishDecimaTools(
        checkpoint_dir=DANIOCELL_CHECKPOINT_DIR,
        genome='GRCz11',
        tss_location=("4", 29480218),
        window_size=524288, tss_offset=163840, device='cuda'
    )
    predictions = predict_all(tools, sequences)

    print(f"\n[3/4] Extracting MHB profiles and computing off-target fractions...")
    mhb_df = extract_mhb_profiles(tools, predictions)
    mhb_df.to_csv(FIGS_DIR / "temporal_objective_comparison.csv", index=False)

    print_summary_table(mhb_df)

    print(f"\n[4/4] Generating plots...")
    plot_temporal_comparison(mhb_df, FIGS_DIR)
    plot_offtarget_comparison(mhb_df, FIGS_DIR)

    print(f"\nDone! Figures at: {FIGS_DIR}")


if __name__ == "__main__":
    main()
