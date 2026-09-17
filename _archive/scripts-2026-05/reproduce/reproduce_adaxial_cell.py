#!/usr/bin/env python3
"""
Reproduce the baseline run's directed evolution for adaxial_cell specificity.

This script reproduces the greedy ISM optimization from:
  00_evolve_combined.py (launched by 00_submit_evolve_combined.sh)

Reproducing the Human_Decima_0 result from analysis_25ct_20250619:
  - Checkpoint: pretrained_decima-human_rep0 (epoch=5, our default)
  - Starting sequence: grelu random seed=42, 200bp
  - Cargo: EBFP (720bp)
  - Rounds: 100
  - Early stopping patience: 50
  - Objective: target_mean - background_mean
  - Cell type column: zebrafish_anatomy_ontology_class_fine
  - Target: "adaxial cell" at 16hpf

Reference result: Human_Decima_0 achieved specificity ~9.70 after 100 rounds.

Usage:
    python scripts/reproduce/reproduce_adaxial_cell.py [--output-dir DIR] [--verify-only]
"""

import argparse
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Constants matching the baseline's analysis_25ct_20250619 run
# ---------------------------------------------------------------------------

# Human_Decima_0 checkpoint = our default (pretrained_decima-human_rep0, epoch=5)
CHECKPOINT = (
    "/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/"
    "experiments/decima_experiments_20250618_111138/"
    "pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
)

# the baseline's reference CSVs (Human_Decima_0 adaxial_cell from analysis_25ct_20250619)
BASELINE_EVOLUTION_CSV = (
    "/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/design/"
    "evolved_25ct_20250619/evolved_25ct_20250619_220840/"
    "evolved_promoter_Human_Decima_0_seed42_adaxial_cell_16hpf_single.csv"
)
BASELINE_TRAJECTORY_CSV = (
    "/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/design/"
    "analysis_25ct_20250619/analysis_25ct_20250619_220840/"
    "evolved_promoter_Human_Decima_0_seed42_adaxial_cell_16hpf_single_trajectory.csv"
)

# EBFP cargo sequence (same as in the baseline's script and our zebrafish_decima_tools.py)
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

TARGET_CELLTYPE = "adaxial cell"
TIMEPOINT = "16hpf"
SEED = 42
SEQUENCE_LENGTH = 200
MAX_ROUNDS = 100
EARLY_STOPPING_PATIENCE = 50  # Baseline used 50 in 00_submit_evolve_combined.sh
MIN_IMPROVEMENT = 0.001

# Genomic coordinates
CHROM = "4"
TSS_START = 29480218
WINDOW_SIZE = 524288
TSS_OFFSET = 163840


def generate_starting_sequence(length: int = 200, seed: int = 42) -> str:
    """Generate starting sequence using grelu (matching Baseline exactly)."""
    import grelu.sequence.utils
    seq = grelu.sequence.utils.generate_random_sequences(
        length, seed=seed, output_format="strings"
    )[0]
    return seq


def verify_starting_sequence(our_seq: str) -> bool:
    """Verify our starting sequence matches the baseline's Round 1 (pre-mutation).

    Round 1 in the CSV is AFTER the first mutation. So we expect our starting
    sequence to differ from Round 1 at exactly one position (the mutated base).
    """
    ref_csv = BASELINE_EVOLUTION_CSV
    if not os.path.exists(ref_csv):
        print(f"  WARNING: the baseline's CSV not found at {ref_csv}")
        print("  Skipping starting sequence verification.")
        return True

    df = pd.read_csv(ref_csv)
    baseline_round1_seq = df.iloc[0]["Current_Element"]
    round1_pos = int(df.iloc[0]["Position"])
    round1_base = df.iloc[0]["Base"]

    # Check mismatches between our starting seq and the baseline's round 1 (post-mutation)
    mismatches = [
        i for i in range(min(len(our_seq), len(baseline_round1_seq)))
        if our_seq[i] != baseline_round1_seq[i]
    ]

    if len(mismatches) == 1 and mismatches[0] == round1_pos:
        print(f"  Starting sequence VERIFIED!")
        print(f"  Differs from the baseline's Round 1 at position {round1_pos} only")
        print(f"  (Round 1 mutated pos {round1_pos}: '{our_seq[round1_pos]}' -> '{round1_base}')")
        return True
    elif len(mismatches) == 0:
        print(f"  Starting sequence matches the baseline's Round 1 exactly")
        print(f"  (Starting seq already had the Round 1 mutation base)")
        return True
    else:
        print(f"  ERROR: Starting sequence differs at {len(mismatches)} positions!")
        print(f"  Expected 1 mismatch at position {round1_pos}")
        print(f"  Actual mismatches at: {mismatches[:10]}...")
        print(f"  Our sequence:     {our_seq[:60]}...")
        print(f"  Baseline Round 1:  {baseline_round1_seq[:60]}...")
        return False


def run_optimization(output_dir: str, verify_only: bool = False):
    """Run the full directed evolution optimization."""
    print("=" * 70)
    print("Reproducing the baseline's adaxial_cell directed evolution")
    print("  Model: Human_Decima_0 (pretrained_decima-human_rep0, epoch=5)")
    print("  Target: analysis_25ct_20250619 result (specificity ~9.70)")
    print("=" * 70)

    # Step 1: Generate starting sequence
    print("\n--- Step 1: Generate starting sequence ---")
    start_seq = generate_starting_sequence(SEQUENCE_LENGTH, SEED)
    print(f"  Starting sequence ({len(start_seq)}bp): {start_seq[:60]}...")

    # Step 2: Verify against the baseline's data
    print("\n--- Step 2: Verify starting sequence ---")
    seq_ok = verify_starting_sequence(start_seq)
    if not seq_ok:
        print("\nFATAL: Starting sequence mismatch. Aborting.")
        sys.exit(1)

    if verify_only:
        print("\n--verify-only flag set. Exiting after verification.")
        return

    # Step 3: Initialize model
    print("\n--- Step 3: Load DanioDecima model ---")
    print(f"  Checkpoint: {CHECKPOINT}")

    # Add project root to path for imports
    project_root = Path(__file__).resolve().parent.parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root / "src"))

    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    tools = ZebrafishDecimaTools(
        checkpoint_dir=CHECKPOINT,
        genome="GRCz11",
        tss_location=(CHROM, TSS_START),
        window_size=WINDOW_SIZE,
        tss_offset=TSS_OFFSET,
        device="cuda",
    )

    # Step 4: Run optimization
    print("\n--- Step 4: Run directed evolution ---")
    print(f"  Rounds: {MAX_ROUNDS}")
    print(f"  Early stopping patience: {EARLY_STOPPING_PATIENCE}")
    print(f"  Cargo: EBFP ({len(EBFP_SEQ)}bp)")

    os.makedirs(output_dir, exist_ok=True)
    output_csv = os.path.join(output_dir, "optimization_adaxial_cell_16hpf_rep0.csv")

    start_time = time.time()
    result = tools.optimize_sequence(
        start_sequence=start_seq,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        cargo_seq=EBFP_SEQ,
        max_iterations=MAX_ROUNDS,
        early_stopping_patience=EARLY_STOPPING_PATIENCE,
        min_improvement=MIN_IMPROVEMENT,
        verbose=True,
        output_csv=output_csv,
    )
    elapsed = time.time() - start_time

    # Step 5: Print summary
    print("\n" + "=" * 70)
    print("RESULTS SUMMARY")
    print("=" * 70)
    print(f"  Final specificity:  {result['best_score']:.4f}")
    print(f"  Target mean:        {result['target_mean']:.4f}")
    print(f"  Background mean:    {result['background_mean']:.4f}")
    print(f"  Iterations:         {result['num_iterations']}")
    print(f"  Wall time:          {elapsed:.1f}s ({elapsed/60:.1f} min)")
    print(f"  Output CSV:         {output_csv}")
    print(f"  Final sequence:     {result['best_sequence'][:60]}...")

    # Step 6: Quick comparison with Baseline
    print("\n--- Comparison with the baseline's result ---")
    ref_csv = BASELINE_EVOLUTION_CSV
    if os.path.exists(ref_csv):
        baseline_df = pd.read_csv(ref_csv)
        baseline_final = baseline_df.iloc[-1]
        baseline_specificity = float(baseline_final["Specificity"])
        baseline_rounds = int(baseline_final["Round"])
        baseline_seq = baseline_final["Current_Element"]

        print(f"  Baseline final specificity: {baseline_specificity:.4f}")
        print(f"  Our final specificity:     {result['best_score']:.4f}")
        print(f"  Difference:                {abs(result['best_score'] - baseline_specificity):.4f}")
        print(f"  Baseline rounds:            {baseline_rounds}")
        print(f"  Our rounds:                {result['num_iterations']}")

        # Sequence comparison
        our_seq = result["best_sequence"]
        hamming = sum(
            1 for a, b in zip(our_seq, baseline_seq)
            if a != b
        )
        print(f"  Hamming distance:          {hamming}/{len(our_seq)}")

        # Success criteria
        pct_diff = abs(result["best_score"] - baseline_specificity) / abs(baseline_specificity) * 100
        if pct_diff < 1:
            print(f"\n  EXCELLENT: Within 1% of the baseline's result ({pct_diff:.1f}%)")
        elif pct_diff < 5:
            print(f"\n  GOOD: Within 5% of the baseline's result ({pct_diff:.1f}%)")
        else:
            print(f"\n  WARNING: {pct_diff:.1f}% from the baseline's result (target: <5%)")
    else:
        print(f"  the baseline's CSV not found at {ref_csv}")

    print("\nDone.")


def main():
    parser = argparse.ArgumentParser(
        description="Reproduce the baseline's adaxial_cell directed evolution"
    )
    parser.add_argument(
        "--output-dir",
        default="results/reproduce-adaxial-cell",
        help="Output directory (default: results/reproduce-adaxial-cell)",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Only verify starting sequence, don't run optimization",
    )
    args = parser.parse_args()

    run_optimization(args.output_dir, args.verify_only)


if __name__ == "__main__":
    main()
