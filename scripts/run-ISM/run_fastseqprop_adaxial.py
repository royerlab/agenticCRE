#!/usr/bin/env python3
"""
FastSeqProp optimization for adaxial cell @ 16hpf with log_gap objective.

Gradient-based optimization (500 steps) using the same starting sequence
(grelu seed=42) and EBFP cargo as all ISM benchmarks for fair comparison.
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

TARGET_CELLTYPE = "adaxial cell"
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

OUTPUT_DIR = repo_root / "results" / "fastseqprop_adaxial"


def main():
    start_time = time.time()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("ADAXIAL CELL ENHANCER DESIGN: FASTSEQPROP (log_gap)")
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

    # Run FastSeqProp optimization
    print(f"Running FastSeqProp optimization (lr={LEARNING_RATE}, temp={TEMPERATURE}, anneal={TEMPERATURE_ANNEAL})...")
    print()
    sys.stdout.flush()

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
        output_csv=str(OUTPUT_DIR / "trajectory.csv"),
        verbose=True,
        ratio_epsilon=RATIO_EPSILON,
    )

    # Save final sequence
    with open(OUTPUT_DIR / "optimized_sequence.txt", 'w') as f:
        f.write(result['best_sequence'])

    # Count edits
    n_edits = sum(
        1 for a, b in zip(start_sequence, result['best_sequence']) if a != b
    )

    # Save summary
    elapsed = time.time() - start_time
    summary = {
        "method": "fastseqprop",
        "target_celltype": TARGET_CELLTYPE,
        "timepoint": TIMEPOINT,
        "objective_mode": OBJECTIVE_MODE,
        "ratio_epsilon": RATIO_EPSILON,
        "seed": 42,
        "start_sequence": start_sequence,
        "best_score": float(result['best_score']),
        "best_step": int(result['best_step']),
        "target_mean": float(result['target_mean']),
        "background_mean": float(result['background_mean']),
        "n_edits": n_edits,
        "num_eval_steps": int(result['num_iterations']),
        "wall_time_seconds": float(result['wall_time']),
        "elapsed_seconds": elapsed,
        "best_sequence": result['best_sequence'],
        "hyperparams": {
            "max_iterations": MAX_ITERATIONS,
            "learning_rate": LEARNING_RATE,
            "temperature": TEMPERATURE,
            "temperature_anneal": TEMPERATURE_ANNEAL,
            "logit_normalization": LOGIT_NORMALIZATION,
            "entropy_weight": ENTROPY_WEIGHT,
            "eval_every": EVAL_EVERY,
            "early_stopping_patience": EARLY_STOPPING_PATIENCE,
        },
    }

    with open(OUTPUT_DIR / "summary.json", 'w') as f:
        json.dump(summary, f, indent=2)

    print()
    print("=" * 80)
    print("RESULTS")
    print("=" * 80)
    print(f"  Method: FastSeqProp (log_gap)")
    print(f"  Best score: {result['best_score']:.6f} at step {result['best_step']}")
    print(f"  Target mean: {result['target_mean']:.6f}")
    print(f"  Background mean: {result['background_mean']:.6f}")
    print(f"  Edits from start: {n_edits}")
    print(f"  Wall time: {result['wall_time']:.1f}s ({result['wall_time']/60:.1f} min)")
    print(f"  Total elapsed: {elapsed/60:.1f} min")
    print()
    print(f"  Output: {OUTPUT_DIR}")
    print("=" * 80)


if __name__ == "__main__":
    main()
