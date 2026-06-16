#!/usr/bin/env python3
"""
FastSeqProp vs ISM benchmark on MHB @ 16hpf with log_gap objective.

Compares gradient-based FastSeqProp optimization (1 forward + 1 backward per step)
against greedy ISM (O(3L) forward passes per round) on the same starting sequence.

Uses the exact same starting sequence (grelu seed=42) and evaluation protocol
as the ISM benchmarks for fair comparison.
"""

import os
import sys
import json
import time
from pathlib import Path

repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

import numpy as np
import pandas as pd
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# ============================================================================
# Configuration (matches the ISM benchmarks exactly)
# ============================================================================

CHECKPOINT_DIR = os.environ.get("DECIMA_CHECKPOINT_DIR")
if not CHECKPOINT_DIR:
    raise SystemExit(
        "DECIMA_CHECKPOINT_DIR is not set. Point it at the Decima checkpoint "
        "directory (the trained-weights folder). See docs/reference/DATA.md."
    )

TARGET_CELLTYPE = "midbrain hindbrain boundary"
TIMEPOINT = "16hpf"
CHROMOSOME = "4"
TSS_START = 29480218
TSS_OFFSET = 163840
WINDOW_SIZE = 524288

# FastSeqProp hyperparameters
MAX_ITERATIONS = 500
LEARNING_RATE = 0.01
TEMPERATURE = 1.0
TEMPERATURE_ANNEAL = 0.995
LOGIT_NORMALIZATION = True
ENTROPY_WEIGHT = 0.01
EVAL_EVERY = 10
EARLY_STOPPING_PATIENCE = 50

# Objective
OBJECTIVE_MODE = "log_gap"
RATIO_EPSILON = 0.1

# EBFP cargo (same as all ISM runs)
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

OUTPUT_DIR = repo_root / "results" / "mhb_fastseqprop"


def run_fastseqprop(tools, start_sequence):
    """Run FastSeqProp optimization."""
    print("=" * 80)
    print("FASTSEQPROP OPTIMIZATION")
    print("=" * 80)
    print()

    result = tools.optimize_sequence_gradient(
        start_sequence=start_sequence,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        cargo_seq=EBFP_SEQ,
        max_iterations=MAX_ITERATIONS,
        learning_rate=LEARNING_RATE,
        objective_mode=OBJECTIVE_MODE,
        temperature=TEMPERATURE,
        temperature_anneal=TEMPERATURE_ANNEAL,
        logit_normalization=LOGIT_NORMALIZATION,
        entropy_weight=ENTROPY_WEIGHT,
        eval_every=EVAL_EVERY,
        early_stopping_patience=EARLY_STOPPING_PATIENCE,
        output_csv=str(OUTPUT_DIR / "fastseqprop_trajectory.csv"),
        verbose=True,
        ratio_epsilon=RATIO_EPSILON,
    )

    return result


def run_ism_baseline(tools, start_sequence):
    """Run ISM baseline for comparison (100 rounds)."""
    print()
    print("=" * 80)
    print("ISM BASELINE (100 rounds)")
    print("=" * 80)
    print()

    result = tools.optimize_sequence(
        start_sequence=start_sequence,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        cargo_seq=EBFP_SEQ,
        max_iterations=100,
        early_stopping_patience=50,
        verbose=True,
        output_csv=str(OUTPUT_DIR / "ism_trajectory.csv"),
        objective_mode="log_gap",
        ratio_epsilon=RATIO_EPSILON,
    )

    return result


def compute_celltype_profile(tools, sequence, label):
    """Run per-celltype prediction analysis (mandatory protocol)."""
    print(f"\nPer-celltype profile for {label}:")
    print("-" * 60)

    preds = tools.predict_activity(sequence, cargo_seq=EBFP_SEQ)

    # Get task info
    if 'zebrafish_anatomy_ontology_class_fine' in tools.task_df.columns:
        celltype_col = 'zebrafish_anatomy_ontology_class_fine'
    else:
        celltype_col = 'cell_type'

    tp_mask = tools.task_df['timepoint'] == TIMEPOINT
    tp_tasks = tools.task_df[tp_mask]

    # Build per-celltype predictions
    celltype_preds = {}
    for ct in tp_tasks[celltype_col].unique():
        ct_mask = tp_tasks[celltype_col] == ct
        ct_indices = tp_tasks[ct_mask].index.values
        celltype_preds[ct] = float(preds[ct_indices].mean())

    # Sort by prediction (descending)
    sorted_preds = sorted(celltype_preds.items(), key=lambda x: x[1], reverse=True)

    target_pred = celltype_preds.get(TARGET_CELLTYPE, 0.0)

    # Count off-targets above thresholds
    off_target_50 = 0
    off_target_25 = 0
    for ct, pred in sorted_preds:
        is_target = ct == TARGET_CELLTYPE
        marker = " <<<" if is_target else ""
        frac = pred / (target_pred + 1e-10)

        if not is_target:
            if frac > 0.5:
                off_target_50 += 1
            if frac > 0.25:
                off_target_25 += 1

        print(f"  {ct:40s} {pred:8.4f}  ({frac*100:5.1f}% of target){marker}")

    n_celltypes = len(sorted_preds) - 1  # exclude target
    print(f"\n  Off-targets >50% of target: {off_target_50}/{n_celltypes}")
    print(f"  Off-targets >25% of target: {off_target_25}/{n_celltypes}")

    return {
        'celltype_predictions': celltype_preds,
        'off_target_above_50pct': off_target_50,
        'off_target_above_25pct': off_target_25,
        'target_prediction': target_pred,
    }


def main():
    start_time = time.time()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("MHB ENHANCER DESIGN: FASTSEQPROP vs ISM BENCHMARK")
    print("=" * 80)
    print()

    # Generate starting sequence (grelu seed=42, same as all ISM benchmarks)
    import grelu.sequence.utils
    start_sequence = grelu.sequence.utils.generate_random_sequences(
        200, seed=42, output_format="strings"
    )[0]
    print(f"Start sequence (grelu seed=42): {start_sequence[:50]}...")
    print(f"Length: {len(start_sequence)}")
    print()

    # Initialize tools
    print("Initializing Decima tools...")
    sys.stdout.flush()

    tools = ZebrafishDecimaTools(
        checkpoint_dir=CHECKPOINT_DIR,
        genome='GRCz11',
        tss_location=(CHROMOSOME, TSS_START),
        window_size=WINDOW_SIZE,
        tss_offset=TSS_OFFSET,
        device='cuda'
    )
    print()
    sys.stdout.flush()

    # --- Run FastSeqProp ---
    fsp_result = run_fastseqprop(tools, start_sequence)

    # --- Run ISM baseline ---
    ism_result = run_ism_baseline(tools, start_sequence)

    # --- Per-celltype profiles (mandatory protocol) ---
    fsp_profile = compute_celltype_profile(
        tools, fsp_result['best_sequence'], "FastSeqProp"
    )
    ism_profile = compute_celltype_profile(
        tools, ism_result['best_sequence'], "ISM"
    )

    # Save sequences
    with open(OUTPUT_DIR / "fastseqprop_sequence.txt", 'w') as f:
        f.write(fsp_result['best_sequence'])
    with open(OUTPUT_DIR / "ism_sequence.txt", 'w') as f:
        f.write(ism_result['best_sequence'])

    # Count edits
    fsp_edits = sum(
        1 for a, b in zip(start_sequence, fsp_result['best_sequence'])
        if a != b
    )
    ism_edits = sum(
        1 for a, b in zip(start_sequence, ism_result['best_sequence'])
        if a != b
    )

    # Comparison summary
    elapsed = time.time() - start_time
    summary = {
        "target_celltype": TARGET_CELLTYPE,
        "timepoint": TIMEPOINT,
        "objective_mode": OBJECTIVE_MODE,
        "seed": 42,
        "start_sequence": start_sequence,
        "fastseqprop": {
            "best_score": float(fsp_result['best_score']),
            "target_mean": float(fsp_result['target_mean']),
            "background_mean": float(fsp_result['background_mean']),
            "best_step": int(fsp_result['best_step']),
            "num_eval_steps": int(fsp_result['num_iterations']),
            "wall_time_seconds": float(fsp_result['wall_time']),
            "n_edits": fsp_edits,
            "best_sequence": fsp_result['best_sequence'],
            "off_target_above_50pct": fsp_profile['off_target_above_50pct'],
            "off_target_above_25pct": fsp_profile['off_target_above_25pct'],
            "hyperparams": {
                "max_iterations": MAX_ITERATIONS,
                "learning_rate": LEARNING_RATE,
                "temperature": TEMPERATURE,
                "temperature_anneal": TEMPERATURE_ANNEAL,
                "logit_normalization": LOGIT_NORMALIZATION,
                "entropy_weight": ENTROPY_WEIGHT,
                "eval_every": EVAL_EVERY,
                "ratio_epsilon": RATIO_EPSILON,
            },
        },
        "ism": {
            "best_score": float(ism_result['best_score']),
            "target_mean": float(ism_result['target_mean']),
            "background_mean": float(ism_result['background_mean']),
            "num_iterations": int(ism_result['num_iterations']),
            "wall_time_seconds": float(ism_result['history']['time_elapsed'].iloc[-1]),
            "n_edits": ism_edits,
            "best_sequence": ism_result['best_sequence'],
            "off_target_above_50pct": ism_profile['off_target_above_50pct'],
            "off_target_above_25pct": ism_profile['off_target_above_25pct'],
        },
        "total_elapsed_seconds": elapsed,
    }

    with open(OUTPUT_DIR / "benchmark_summary.json", 'w') as f:
        json.dump(summary, f, indent=2)

    # Print comparison
    print()
    print("=" * 80)
    print("BENCHMARK COMPARISON")
    print("=" * 80)
    print(f"{'Metric':<30s} {'FastSeqProp':>15s} {'ISM':>15s}")
    print("-" * 62)
    print(f"{'Best score (log_gap)':<30s} {fsp_result['best_score']:>15.4f} {ism_result['best_score']:>15.4f}")
    print(f"{'Target mean':<30s} {fsp_result['target_mean']:>15.4f} {ism_result['target_mean']:>15.4f}")
    print(f"{'Background mean':<30s} {fsp_result['background_mean']:>15.4f} {ism_result['background_mean']:>15.4f}")
    print(f"{'Edits from start':<30s} {fsp_edits:>15d} {ism_edits:>15d}")
    print(f"{'Wall time (min)':<30s} {fsp_result['wall_time']/60:>15.1f} {ism_result['history']['time_elapsed'].iloc[-1]/60:>15.1f}")
    print(f"{'Off-targets >50% target':<30s} {fsp_profile['off_target_above_50pct']:>15d} {ism_profile['off_target_above_50pct']:>15d}")
    print(f"{'Off-targets >25% target':<30s} {fsp_profile['off_target_above_25pct']:>15d} {ism_profile['off_target_above_25pct']:>15d}")
    print()
    print(f"  Output: {OUTPUT_DIR}")
    print("=" * 80)


if __name__ == "__main__":
    main()
