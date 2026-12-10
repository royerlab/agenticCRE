#!/usr/bin/env python3
"""
Compare per-celltype prediction profiles for optimized sequences.

Loads the final optimized sequences from log-gap and bent-mean-gap runs,
predicts activity across all celltypes at 16hpf, and outputs a comparison
table showing which off-targets are "on" vs "off".
"""

import os
import sys
import json
from pathlib import Path

repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

import numpy as np
import pandas as pd
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# ============================================================================
# Configuration
# ============================================================================

CHECKPOINT_DIR = os.environ.get("DECIMA_CHECKPOINT_DIR")
if not CHECKPOINT_DIR:
    raise SystemExit(
        "DECIMA_CHECKPOINT_DIR is not set. Point it at the Decima checkpoint "
        "directory (the trained-weights folder). See docs/reference/DATA.md."
    )

CHROMOSOME = "4"
TSS_START = 29480218
TSS_OFFSET = 163840
WINDOW_SIZE = 524288
TIMEPOINT = "16hpf"
TARGET_CELLTYPE = "midbrain hindbrain boundary"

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

# Sequences to compare — optimized_sequence.txt files
SEQUENCES_TXT = {
    "log_gap": repo_root / "results" / "mhb_log_gap" / "optimized_sequence.txt",
    "bent_mean_gap": repo_root / "results" / "mhb_bent_mean_gap" / "optimized_sequence.txt",
    "similarity_weighted": repo_root / "results" / "mhb_similarity_weighted" / "optimized_sequence.txt",
    "min_gap": repo_root / "results" / "mhb_min_gap" / "optimized_sequence.txt",
    "two_phase": repo_root / "results" / "mhb_two_phase" / "optimized_sequence.txt",
}

# Simple baseline — final sequence is in the trajectory CSV
SIMPLE_BASELINE_CSV = (
    repo_root / "results" / "reproduce-mhb"
    / "evolved_promoter_Human_Decima_0_seed42_midbrain_hindbrain_boundary_16hpf_single.csv"
)

OUTPUT_DIR = repo_root / "results" / "celltype_profile_comparison"


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("CELLTYPE PROFILE COMPARISON")
    print("=" * 80)
    print()

    # Initialize tools
    tools = ZebrafishDecimaTools(
        checkpoint_dir=CHECKPOINT_DIR,
        genome='GRCz11',
        tss_location=(CHROMOSOME, TSS_START),
        window_size=WINDOW_SIZE,
        tss_offset=TSS_OFFSET,
        device='cuda'
    )
    tools._load_model()

    # Get task info
    task_df = tools.task_df.copy()

    # Determine cell type column
    if 'zebrafish_anatomy_ontology_class_fine' in task_df.columns:
        celltype_col = 'zebrafish_anatomy_ontology_class_fine'
    else:
        celltype_col = 'cell_type'

    # Filter to 16hpf tasks
    mask_16hpf = task_df['timepoint'] == TIMEPOINT
    tasks_16hpf = task_df[mask_16hpf].copy()
    print(f"Tasks at {TIMEPOINT}: {len(tasks_16hpf)}")
    print(f"Cell types: {sorted(tasks_16hpf[celltype_col].unique())}")
    print()

    # Also get the random starting sequence for reference
    import grelu.sequence.utils
    start_sequence = grelu.sequence.utils.generate_random_sequences(
        200, seed=42, output_format="strings"
    )[0]

    # Load optimized sequences
    sequences = {"random_start": start_sequence}

    # Load simple baseline from CSV (last row)
    if SIMPLE_BASELINE_CSV.exists():
        baseline_df = pd.read_csv(SIMPLE_BASELINE_CSV)
        baseline_df.columns = [c.lower() for c in baseline_df.columns]
        # Column is 'current_element' in older runs, 'sequence' in newer
        seq_col = "current_element" if "current_element" in baseline_df.columns else "sequence"
        sequences["simple_baseline"] = baseline_df.iloc[-1][seq_col]
        print(f"Loaded simple_baseline from CSV: {sequences['simple_baseline'][:30]}...")
    else:
        print(f"SKIP simple_baseline: {SIMPLE_BASELINE_CSV} not found")

    for name, path in SEQUENCES_TXT.items():
        if path.exists():
            sequences[name] = path.read_text().strip()
            print(f"Loaded {name}: {sequences[name][:30]}...")
        else:
            print(f"SKIP {name}: {path} not found")
    print()

    # Predict for each sequence
    all_predictions = {}
    for name, seq in sequences.items():
        print(f"Predicting {name}...")
        sys.stdout.flush()
        preds = tools.predict_activity(seq, cargo_seq=EBFP_SEQ)
        all_predictions[name] = preds

    # Build comparison table: per-celltype at 16hpf
    rows = []
    for idx in tasks_16hpf.index:
        celltype = tasks_16hpf.loc[idx, celltype_col]
        is_target = (celltype == TARGET_CELLTYPE)
        row = {
            "celltype": celltype,
            "task_idx": idx,
            "is_target": is_target,
        }
        for name in sequences:
            row[name] = float(all_predictions[name][idx])
        rows.append(row)

    df = pd.DataFrame(rows)

    # Aggregate by celltype (mean across tasks if multiple per celltype)
    seq_cols = list(sequences.keys())
    agg_dict = {col: "mean" for col in seq_cols}
    agg_dict["is_target"] = "first"
    agg_dict["task_idx"] = "count"
    df_agg = df.groupby("celltype").agg(agg_dict).rename(columns={"task_idx": "n_tasks"})
    df_agg = df_agg.sort_values("is_target", ascending=False)

    # Print comparison table
    print()
    print("=" * 120)
    print(f"PER-CELLTYPE PREDICTIONS AT {TIMEPOINT}")
    print("=" * 120)
    header = f"{'Cell Type':<35} {'Target?':>7} {'N':>3}"
    for name in seq_cols:
        header += f" {name:>15}"
    # Add fold-change columns for optimized sequences
    opt_cols = [c for c in seq_cols if c != "random_start"]
    for name in opt_cols:
        header += f" {name+'_fc':>15}"
    print(header)
    print("-" * 120)

    for celltype, row in df_agg.iterrows():
        line = f"{celltype:<35} {'*** ' if row['is_target'] else '':>7} {int(row['n_tasks']):>3}"
        for name in seq_cols:
            line += f" {row[name]:>15.4f}"
        for name in opt_cols:
            # fold-change over random start
            fc = row[name] / (row["random_start"] + 0.01)
            line += f" {fc:>15.2f}x"
        print(line)

    # Summary statistics
    print()
    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)

    target_mask = df_agg["is_target"]
    offtarget_mask = ~df_agg["is_target"]

    for name in seq_cols:
        t_val = df_agg.loc[target_mask, name].values[0]
        bg_mean = df_agg.loc[offtarget_mask, name].mean()
        bg_max = df_agg.loc[offtarget_mask, name].max()
        bg_max_ct = df_agg.loc[offtarget_mask, name].idxmax()
        n_above_half_target = (df_agg.loc[offtarget_mask, name] > t_val * 0.5).sum()
        n_above_quarter_target = (df_agg.loc[offtarget_mask, name] > t_val * 0.25).sum()
        n_total_offtarget = offtarget_mask.sum()

        print(f"\n  {name}:")
        print(f"    Target ({TARGET_CELLTYPE}): {t_val:.4f}")
        print(f"    Off-target mean: {bg_mean:.4f}")
        print(f"    Off-target max:  {bg_max:.4f} ({bg_max_ct})")
        print(f"    Target / BG mean ratio: {t_val / (bg_mean + 0.01):.2f}x")
        print(f"    Target / BG max ratio:  {t_val / (bg_max + 0.01):.2f}x")
        print(f"    Off-targets > 50% of target: {n_above_half_target}/{n_total_offtarget}")
        print(f"    Off-targets > 25% of target: {n_above_quarter_target}/{n_total_offtarget}")

    # Save results
    df.to_csv(OUTPUT_DIR / "per_task_predictions.csv", index=False)
    df_agg.to_csv(OUTPUT_DIR / "per_celltype_predictions.csv")
    print(f"\nSaved to {OUTPUT_DIR}")

    # Also save as JSON for easy inspection
    summary = {}
    for name in seq_cols:
        t_val = float(df_agg.loc[target_mask, name].values[0])
        bg_vals = df_agg.loc[offtarget_mask, name]
        summary[name] = {
            "target": t_val,
            "bg_mean": float(bg_vals.mean()),
            "bg_max": float(bg_vals.max()),
            "bg_max_celltype": str(bg_vals.idxmax()),
            "gap": float(t_val - bg_vals.mean()),
            "ratio": float(t_val / (bg_vals.mean() + 0.01)),
            "n_offtargets_above_50pct": int((bg_vals > t_val * 0.5).sum()),
            "n_offtargets_above_25pct": int((bg_vals > t_val * 0.25).sum()),
            "n_total_offtargets": int(len(bg_vals)),
        }

    with open(OUTPUT_DIR / "summary.json", "w") as f:
        json.dump(summary, f, indent=2)


if __name__ == "__main__":
    main()
