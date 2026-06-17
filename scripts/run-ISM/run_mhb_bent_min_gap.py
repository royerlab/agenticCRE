#!/usr/bin/env python3
"""
Design MHB enhancer using bent min-gap objective (CODA-style, Gosai et al. Nature 2024).

Uses the bending function g(x) = x - exp(-x) + 1 which asymmetrically rewards
driving off-targets down more than pushing the target up. Combined with prediction
clamping to [0.0, 10.0] to prevent exploitation of model artifacts at extremes.

Hypothesis: The bending function fixes the low-expression collapse seen in unbent
min_gap (target=0.43) by providing stronger gradient signal near zero.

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

# CODA-style bent min-gap parameters
BENDING_FACTOR = 1.0      # g(x) = x - 1.0*(exp(-x) - 1)
TARGET_ALPHA = 1.0         # No target scaling (CODA default)
MIN_GAP_TOP_K = 1          # Strict max (CODA-style: worst single off-target)
PRED_CLIP_MIN = 0.0        # Expression can't be negative
PRED_CLIP_MAX = 10.0       # Headroom above max observed (4.94)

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

OUTPUT_DIR = repo_root / "results" / "mhb_bent_min_gap"


def main():
    start_time = time.time()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print("MHB ENHANCER DESIGN: BENT MIN-GAP OBJECTIVE (CODA-STYLE)")
    print("=" * 80)
    print()

    # Verify bending function sanity
    def _bend(x):
        return x - BENDING_FACTOR * (np.exp(-x) - 1)
    print(f"Bending function sanity check:")
    print(f"  g(0)  = {_bend(0):.4f}  (expected ~0)")
    print(f"  g(3)  = {_bend(3):.4f}  (expected ~3.95)")
    print(f"  g(-1) = {_bend(-1):.4f}  (expected ~-2.72)")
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

    # Run bent min-gap optimization
    print(f"Running bent min-gap optimization...")
    print(f"  bending_factor={BENDING_FACTOR}, target_alpha={TARGET_ALPHA}")
    print(f"  min_gap_top_k={MIN_GAP_TOP_K} (strict max, CODA-style)")
    print(f"  pred_clip=[{PRED_CLIP_MIN}, {PRED_CLIP_MAX}]")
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
        objective_mode="bent_min_gap",
        min_gap_top_k=MIN_GAP_TOP_K,
        bending_factor=BENDING_FACTOR,
        target_alpha=TARGET_ALPHA,
        pred_clip_min=PRED_CLIP_MIN,
        pred_clip_max=PRED_CLIP_MAX,
    )

    # Save final sequence
    with open(OUTPUT_DIR / "optimized_sequence.txt", 'w') as f:
        f.write(result['best_sequence'])

    # Save summary
    elapsed = time.time() - start_time
    summary = {
        "target_celltype": TARGET_CELLTYPE,
        "timepoint": TIMEPOINT,
        "objective_mode": "bent_min_gap",
        "bending_factor": BENDING_FACTOR,
        "target_alpha": TARGET_ALPHA,
        "min_gap_top_k": MIN_GAP_TOP_K,
        "pred_clip_min": PRED_CLIP_MIN,
        "pred_clip_max": PRED_CLIP_MAX,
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
    print(f"  Objective mode: bent_min_gap (CODA-style)")
    print(f"  bending_factor={BENDING_FACTOR}, target_alpha={TARGET_ALPHA}")
    print(f"  min_gap_top_k={MIN_GAP_TOP_K}, pred_clip=[{PRED_CLIP_MIN}, {PRED_CLIP_MAX}]")
    print(f"  Best score (bent min-gap): {result['best_score']:.6f}")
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
