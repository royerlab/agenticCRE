#!/usr/bin/env python3
"""
Benchmark: Similarity-Weighted vs Simple Objective for CRE Specificity

Runs optimization for selected celltypes under multiple objective settings
to test the hypothesis that similarity-weighted off-target penalties improve
specificity for hard celltypes.

Designed as a SLURM array job: --array=0-19 (5 celltypes x 4 settings).

Usage:
    # Run single configuration locally
    python benchmark_similarity_weighted.py --array-index 0

    # Run as SLURM array
    sbatch scripts/run-ISM/submit_benchmark_similarity.sh
"""

import os
import sys
import argparse
import json
import time
from pathlib import Path

# Add src to path
repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

import numpy as np
import pandas as pd
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# ============================================================================
# Configuration
# ============================================================================

# Checkpoint directory
CHECKPOINT_DIR = os.environ.get("DECIMA_CHECKPOINT_DIR")
if not CHECKPOINT_DIR:
    raise SystemExit(
        "DECIMA_CHECKPOINT_DIR is not set. Point it at the Decima checkpoint "
        "directory (the trained-weights folder). See docs/reference/DATA.md."
    )

TIMEPOINT = "16hpf"
CHROMOSOME = "4"
TSS_START = 29480218
TSS_OFFSET = 163840
WINDOW_SIZE = 524288
SEQUENCE_LENGTH = 200
SEED = 42
MAX_ITERATIONS = 100
EARLY_STOPPING_PATIENCE = 10

# EBFP cargo sequence (same as design_all_celltypes.py)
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

# Benchmark celltypes: mix of low/medium/high specificity
BENCHMARK_CELLTYPES = [
    "midbrain hindbrain boundary",  # Low specificity (2.82)
    "notochord",                     # Low specificity (2.27)
    "head mesenchyme",               # Medium specificity (3.50)
    "otic placode",                  # Medium specificity (3.22)
    "myotome",                       # High specificity (8.20) - control
]

# Settings to test (4 per celltype)
SETTINGS = [
    {"id": "A", "objective_mode": "simple",              "similarity_power": None, "lambda_offtarget": 1.0},
    {"id": "B", "objective_mode": "similarity_weighted",  "similarity_power": 1.0,  "lambda_offtarget": 1.0},
    {"id": "C", "objective_mode": "similarity_weighted",  "similarity_power": 2.0,  "lambda_offtarget": 1.0},
    {"id": "D", "objective_mode": "similarity_weighted",  "similarity_power": 2.0,  "lambda_offtarget": 1.5},
]

# Total jobs: 5 celltypes x 4 settings = 20
N_CELLTYPES = len(BENCHMARK_CELLTYPES)
N_SETTINGS = len(SETTINGS)
TOTAL_JOBS = N_CELLTYPES * N_SETTINGS

# Output
OUTPUT_BASE = repo_root / "results" / "benchmark_similarity"


# ============================================================================
# Helper Functions
# ============================================================================

def create_start_sequence(length: int = 200, seed: int = 42) -> str:
    """Create semi-random start sequence with TATA box (same as design_all_celltypes.py)."""
    np.random.seed(seed)
    nucs = ['A', 'T', 'C', 'G']
    seq_list = list(np.random.choice(nucs, size=length))
    tata_box = list('TATAAA')
    seq_list[30:30+len(tata_box)] = tata_box
    return ''.join(seq_list)


def get_job_config(array_index: int) -> dict:
    """Map SLURM array index to (celltype, setting) configuration."""
    if array_index < 0 or array_index >= TOTAL_JOBS:
        raise ValueError(f"Array index {array_index} out of range [0, {TOTAL_JOBS})")

    celltype_idx = array_index // N_SETTINGS
    setting_idx = array_index % N_SETTINGS

    celltype = BENCHMARK_CELLTYPES[celltype_idx]
    setting = SETTINGS[setting_idx]

    return {
        "array_index": array_index,
        "celltype": celltype,
        "celltype_idx": celltype_idx,
        "setting": setting,
        "setting_idx": setting_idx,
    }


# ============================================================================
# Main
# ============================================================================

def run_benchmark(array_index: int):
    """Run a single benchmark configuration."""
    start_time = time.time()

    config = get_job_config(array_index)
    celltype = config["celltype"]
    setting = config["setting"]

    celltype_safe = celltype.replace(" ", "_")
    setting_id = setting["id"]

    print("=" * 80)
    print(f"BENCHMARK: {celltype.upper()} / Setting {setting_id}")
    print("=" * 80)
    print()
    print(f"Array index: {array_index}")
    print(f"Celltype: {celltype}")
    print(f"Objective mode: {setting['objective_mode']}")
    print(f"Similarity power: {setting['similarity_power']}")
    print(f"Lambda offtarget: {setting['lambda_offtarget']}")
    print()
    sys.stdout.flush()

    # Create output directory
    output_dir = OUTPUT_BASE / f"{celltype_safe}_{setting_id}"
    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"Output: {output_dir}")
    print()
    sys.stdout.flush()

    # Save config
    config_path = output_dir / "config.json"
    with open(config_path, 'w') as f:
        json.dump({
            "array_index": array_index,
            "celltype": celltype,
            "timepoint": TIMEPOINT,
            "objective_mode": setting["objective_mode"],
            "similarity_power": setting["similarity_power"],
            "lambda_offtarget": setting["lambda_offtarget"],
            "setting_id": setting_id,
            "seed": SEED,
            "sequence_length": SEQUENCE_LENGTH,
            "max_iterations": MAX_ITERATIONS,
            "early_stopping_patience": EARLY_STOPPING_PATIENCE,
        }, f, indent=2)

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

    # Create start sequence (same across all settings for fair comparison)
    start_sequence = create_start_sequence(length=SEQUENCE_LENGTH, seed=SEED)
    print(f"Start sequence: {start_sequence[:50]}...")
    print()
    sys.stdout.flush()

    # Build optimize_sequence kwargs
    opt_kwargs = dict(
        start_sequence=start_sequence,
        target_celltype=celltype,
        timepoint=TIMEPOINT,
        cargo_seq=EBFP_SEQ,
        max_iterations=MAX_ITERATIONS,
        early_stopping_patience=EARLY_STOPPING_PATIENCE,
        verbose=True,
        output_csv=str(output_dir / "trajectory.csv"),
        objective_mode=setting["objective_mode"],
        lambda_offtarget=setting["lambda_offtarget"],
    )

    # Add similarity_power only for similarity_weighted mode
    if setting["objective_mode"] == "similarity_weighted":
        opt_kwargs["similarity_power"] = setting["similarity_power"]

    # Run optimization
    print("Running optimization...")
    print()
    sys.stdout.flush()

    result = tools.optimize_sequence(**opt_kwargs)

    # Save final sequence
    with open(output_dir / "optimized_sequence.txt", 'w') as f:
        f.write(result['best_sequence'])

    # Save summary
    elapsed = time.time() - start_time
    summary = {
        "celltype": celltype,
        "setting_id": setting_id,
        "objective_mode": setting["objective_mode"],
        "similarity_power": setting["similarity_power"],
        "lambda_offtarget": setting["lambda_offtarget"],
        "best_score": float(result['best_score']),
        "target_mean": float(result['target_mean']),
        "background_mean": float(result['background_mean']),
        "raw_specificity_gap": float(result['target_mean'] - result['background_mean']),
        "num_iterations": result['num_iterations'],
        "elapsed_seconds": elapsed,
        "best_sequence": result['best_sequence'],
    }

    with open(output_dir / "summary.json", 'w') as f:
        json.dump(summary, f, indent=2)

    print()
    print("=" * 80)
    print(f"BENCHMARK COMPLETE: {celltype} / Setting {setting_id}")
    print(f"  Best score: {result['best_score']:.6f}")
    print(f"  Target mean: {result['target_mean']:.6f}")
    print(f"  Background mean: {result['background_mean']:.6f}")
    print(f"  Raw specificity gap: {result['target_mean'] - result['background_mean']:.6f}")
    print(f"  Iterations: {result['num_iterations']}")
    print(f"  Elapsed: {elapsed/60:.1f} min")
    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(
        description="Benchmark similarity-weighted vs simple objective"
    )
    parser.add_argument(
        "--array-index",
        type=int,
        required=True,
        help=f"SLURM array index (0-{TOTAL_JOBS - 1}). "
             f"Maps to celltype/setting combination."
    )
    args = parser.parse_args()

    run_benchmark(args.array_index)


if __name__ == "__main__":
    main()
