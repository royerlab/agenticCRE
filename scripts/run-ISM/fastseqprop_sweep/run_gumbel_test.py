#!/usr/bin/env python3
"""
Gumbel-softmax vs STE comparison — single-task runner.

Tests whether Gumbel-softmax can break the ~2.0 log_gap ceiling that
the deterministic STE hits for adaxial cell.

4 configs:
  0: ste_control        — STE baseline (expect ~1.97)
  1: gumbel_fast        — Gumbel with sweep-best HP
  2: gumbel_moderate    — Gumbel with moderate LR
  3: gumbel_faster_anneal — Gumbel with faster annealing

Output: results/fastseqprop_gumbel_test/config_{id}/
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

repo_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

import numpy as np
import pandas as pd
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# ============================================================================
# Constants (identical to all ISM/FSP benchmarks)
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

# ============================================================================
# Config table
# ============================================================================

CONFIGS = [
    {
        "config_id": 0,
        "label": "ste_control",
        "use_gumbel": False,
        "learning_rate": 0.1,
        "temperature_anneal": 0.999,
        "description": "STE baseline (expect ~1.97)",
    },
    {
        "config_id": 1,
        "label": "gumbel_fast",
        "use_gumbel": True,
        "learning_rate": 0.1,
        "temperature_anneal": 0.999,
        "description": "Gumbel with sweep-best HP",
    },
    {
        "config_id": 2,
        "label": "gumbel_moderate",
        "use_gumbel": True,
        "learning_rate": 0.05,
        "temperature_anneal": 0.999,
        "description": "Gumbel with moderate LR",
    },
    {
        "config_id": 3,
        "label": "gumbel_faster_anneal",
        "use_gumbel": True,
        "learning_rate": 0.05,
        "temperature_anneal": 0.995,
        "description": "Gumbel with faster annealing",
    },
]

# Shared defaults
SHARED = {
    "seed": 42,
    "max_iterations": 1000,
    "objective_mode": "log_gap",
    "temperature": 1.0,
    "logit_normalization": True,
    "entropy_weight": 0.01,
    "eval_every": 10,
    "early_stopping_patience": 100,
    "ratio_epsilon": 0.01,
}


def get_config(config_id: int) -> dict:
    """Get config by ID, merged with shared defaults."""
    for cfg in CONFIGS:
        if cfg["config_id"] == config_id:
            return {**SHARED, **cfg}
    valid = [c["config_id"] for c in CONFIGS]
    raise ValueError(f"Config ID {config_id} not found. Valid: {valid}")


def main():
    parser = argparse.ArgumentParser(description="Gumbel-softmax vs STE test runner")
    parser.add_argument(
        "--config-id",
        type=int,
        default=int(os.environ.get("SLURM_ARRAY_TASK_ID", "0")),
        help="Config ID (0-3, default: $SLURM_ARRAY_TASK_ID or 0)",
    )
    args = parser.parse_args()

    cfg = get_config(args.config_id)
    config_id = cfg["config_id"]

    output_dir = repo_root / "results" / "fastseqprop_gumbel_test" / f"config_{config_id}"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print(f"GUMBEL-SOFTMAX TEST — Config {config_id}: {cfg['label']}")
    print("=" * 80)
    print(f"  description:         {cfg['description']}")
    print(f"  use_gumbel:          {cfg['use_gumbel']}")
    print(f"  seed:                {cfg['seed']}")
    print(f"  learning_rate:       {cfg['learning_rate']}")
    print(f"  temperature_anneal:  {cfg['temperature_anneal']}")
    print(f"  entropy_weight:      {cfg['entropy_weight']}")
    print(f"  logit_normalization: {cfg['logit_normalization']}")
    print(f"  max_iterations:      {cfg['max_iterations']}")
    print(f"  patience:            {cfg['early_stopping_patience']}")
    print(f"  output:              {output_dir}")
    print()

    # Generate starting sequence with fixed seed
    import grelu.sequence.utils
    start_sequence = grelu.sequence.utils.generate_random_sequences(
        200, seed=cfg["seed"], output_format="strings"
    )[0]
    print(f"Start sequence (grelu seed={cfg['seed']}): {start_sequence[:50]}...")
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
        device='cuda',
    )
    print()
    sys.stdout.flush()

    # Run optimization
    start_time = time.time()

    result = tools.optimize_sequence_gradient(
        start_sequence=start_sequence,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        cargo_seq=EBFP_SEQ,
        max_iterations=cfg["max_iterations"],
        learning_rate=cfg["learning_rate"],
        objective_mode=cfg["objective_mode"],
        temperature=cfg["temperature"],
        temperature_anneal=cfg["temperature_anneal"],
        logit_normalization=cfg["logit_normalization"],
        entropy_weight=cfg["entropy_weight"],
        use_gumbel=cfg["use_gumbel"],
        eval_every=cfg["eval_every"],
        early_stopping_patience=cfg["early_stopping_patience"],
        output_csv=str(output_dir / "trajectory.csv"),
        verbose=True,
        ratio_epsilon=cfg["ratio_epsilon"],
    )

    # Save final sequence
    with open(output_dir / "optimized_sequence.txt", 'w') as f:
        f.write(result['best_sequence'])

    # Count edits
    n_edits = sum(1 for a, b in zip(start_sequence, result['best_sequence']) if a != b)

    # Save summary
    elapsed = time.time() - start_time
    summary = {
        "method": result['method'],
        "config_id": config_id,
        "label": cfg["label"],
        "use_gumbel": cfg["use_gumbel"],
        "seed": cfg["seed"],
        "target_celltype": TARGET_CELLTYPE,
        "timepoint": TIMEPOINT,
        "objective_mode": cfg["objective_mode"],
        "ratio_epsilon": cfg["ratio_epsilon"],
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
            "max_iterations": cfg["max_iterations"],
            "learning_rate": cfg["learning_rate"],
            "temperature": cfg["temperature"],
            "temperature_anneal": cfg["temperature_anneal"],
            "logit_normalization": cfg["logit_normalization"],
            "entropy_weight": cfg["entropy_weight"],
            "use_gumbel": cfg["use_gumbel"],
            "eval_every": cfg["eval_every"],
            "early_stopping_patience": cfg["early_stopping_patience"],
        },
    }

    with open(output_dir / "summary.json", 'w') as f:
        json.dump(summary, f, indent=2)

    print()
    print("=" * 80)
    print("RESULTS")
    print("=" * 80)
    print(f"  Config:     {config_id} ({cfg['label']})")
    print(f"  Method:     {result['method']}")
    print(f"  Best score: {result['best_score']:.6f} at step {result['best_step']}")
    print(f"  Target mean:     {result['target_mean']:.6f}")
    print(f"  Background mean: {result['background_mean']:.6f}")
    print(f"  Edits from start: {n_edits}")
    print(f"  Wall time: {result['wall_time']:.1f}s ({result['wall_time']/60:.1f} min)")
    print(f"  Total elapsed: {elapsed/60:.1f} min")
    print()
    print(f"  Output: {output_dir}")
    print("=" * 80)


if __name__ == "__main__":
    main()
