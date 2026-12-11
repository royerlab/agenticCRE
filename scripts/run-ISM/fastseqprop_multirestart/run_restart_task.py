#!/usr/bin/env python3
"""
FastSeqProp multi-restart — single-task runner.

Like the HP sweep runner, but each config specifies a different random seed
for the starting sequence. Tests whether multi-restart (best-of-N) can push
the score ceiling higher.

Output: results/fastseqprop_multirestart/config_{id:02d}/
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


def load_config(config_id: int) -> dict:
    """Load a single config from restart_configs.json."""
    config_path = Path(__file__).parent / "restart_configs.json"
    with open(config_path) as f:
        configs = json.load(f)
    for cfg in configs:
        if cfg["config_id"] == config_id:
            return cfg
    raise ValueError(f"Config ID {config_id} not found. Valid: {[c['config_id'] for c in configs]}")


def main():
    parser = argparse.ArgumentParser(description="FastSeqProp multi-restart single-task runner")
    parser.add_argument(
        "--config-id",
        type=int,
        default=int(os.environ.get("SLURM_ARRAY_TASK_ID", "0")),
        help="Config ID from restart_configs.json (default: $SLURM_ARRAY_TASK_ID or 0)",
    )
    args = parser.parse_args()

    cfg = load_config(args.config_id)
    config_id = cfg["config_id"]
    seed = cfg["seed"]

    output_dir = repo_root / "results" / "fastseqprop_multirestart" / f"config_{config_id:02d}"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print(f"FASTSEQPROP MULTI-RESTART — Config {config_id}: {cfg['label']}")
    print("=" * 80)
    print(f"  hp_group:            {cfg['hp_group']}")
    print(f"  seed:                {seed}")
    print(f"  learning_rate:       {cfg['learning_rate']}")
    print(f"  temperature_anneal:  {cfg['temperature_anneal']}")
    print(f"  entropy_weight:      {cfg['entropy_weight']}")
    print(f"  logit_normalization: {cfg['logit_normalization']}")
    print(f"  max_iterations:      {cfg['max_iterations']}")
    print(f"  output:              {output_dir}")
    print()

    # Generate starting sequence with config-specific seed
    import grelu.sequence.utils
    start_sequence = grelu.sequence.utils.generate_random_sequences(
        200, seed=seed, output_format="strings"
    )[0]
    print(f"Start sequence (grelu seed={seed}): {start_sequence[:50]}...")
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
        "method": "fastseqprop",
        "config_id": config_id,
        "label": cfg["label"],
        "hp_group": cfg["hp_group"],
        "seed": seed,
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
    print(f"  HP group:   {cfg['hp_group']}")
    print(f"  Seed:       {seed}")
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
