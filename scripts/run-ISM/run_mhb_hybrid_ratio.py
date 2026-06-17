#!/usr/bin/env python3
"""
Design MHB enhancer using hybrid weighted ratio objective (Schema 5).

Uses ratio-based scoring (target / (weighted_bg + epsilon)) with
similarity-weighted off-target penalties and a weight floor to prevent
any off-target from being penalty-free.

Uses the exact same starting sequence (grelu seed=42) and parameters as
the simple baseline for fair comparison.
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
# Configuration (matches the simple baseline exactly)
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
MAX_ITERATIONS = 100
EARLY_STOPPING_PATIENCE = 50

# Schema 5 specific
SIMILARITY_POWER = 2.0
SIMILARITY_FLOOR = 0.15
RATIO_EPSILON = 0.1

# EBFP cargo (same as all other runs)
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

OUTPUT_DIR = repo_root / "results" / "mhb_hybrid_ratio"


def main():
    start_time = time.time()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("MHB ENHANCER DESIGN: HYBRID WEIGHTED RATIO (SCHEMA 5)")
    print("=" * 80)
    print()

    # Generate starting sequence (grelu seed=42, same as simple baseline)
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

    # Run hybrid weighted ratio optimization
    print(f"Running hybrid weighted ratio optimization "
          f"(power={SIMILARITY_POWER}, floor={SIMILARITY_FLOOR}, eps={RATIO_EPSILON})...")
    print()
    sys.stdout.flush()

    result = tools.optimize_sequence(
        start_sequence=start_sequence,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        cargo_seq=EBFP_SEQ,
        max_iterations=MAX_ITERATIONS,
        early_stopping_patience=EARLY_STOPPING_PATIENCE,
        verbose=True,
        output_csv=str(OUTPUT_DIR / "trajectory.csv"),
        objective_mode="hybrid_weighted_ratio",
        similarity_power=SIMILARITY_POWER,
        similarity_floor=SIMILARITY_FLOOR,
        ratio_epsilon=RATIO_EPSILON,
        lambda_offtarget=1.0,
    )

    # Save final sequence
    with open(OUTPUT_DIR / "optimized_sequence.txt", 'w') as f:
        f.write(result['best_sequence'])

    # Save summary
    elapsed = time.time() - start_time
    summary = {
        "target_celltype": TARGET_CELLTYPE,
        "timepoint": TIMEPOINT,
        "objective_mode": "hybrid_weighted_ratio",
        "similarity_power": SIMILARITY_POWER,
        "similarity_floor": SIMILARITY_FLOOR,
        "ratio_epsilon": RATIO_EPSILON,
        "lambda_offtarget": 1.0,
        "seed": 42,
        "start_sequence": start_sequence,
        "best_score": float(result['best_score']),
        "target_mean": float(result['target_mean']),
        "background_mean": float(result['background_mean']),
        "raw_specificity_gap": float(result['target_mean'] - result['background_mean']),
        "num_iterations": result['num_iterations'],
        "elapsed_seconds": elapsed,
        "best_sequence": result['best_sequence'],
    }

    with open(OUTPUT_DIR / "summary.json", 'w') as f:
        json.dump(summary, f, indent=2)

    print()
    print("=" * 80)
    print("RESULTS")
    print("=" * 80)
    print(f"  Objective mode: hybrid_weighted_ratio")
    print(f"    power={SIMILARITY_POWER}, floor={SIMILARITY_FLOOR}, epsilon={RATIO_EPSILON}")
    print(f"  Best score (ratio): {result['best_score']:.6f}")
    print(f"  Target mean: {result['target_mean']:.6f}")
    print(f"  Background mean (simple avg): {result['background_mean']:.6f}")
    print(f"  Raw specificity gap: {result['target_mean'] - result['background_mean']:.6f}")
    print(f"  Iterations: {result['num_iterations']}")
    print(f"  Elapsed: {elapsed/60:.1f} min")
    print()
    print(f"  Output: {OUTPUT_DIR}")
    print("=" * 80)


if __name__ == "__main__":
    main()
