#!/usr/bin/env python3
"""
Cross-Locus ISM Optimization Runner.

Single-seed runner that calls the SDK's decima_optimize() directly with
insertion_site support. Supports both random seeds and endogenous gene
start sequences.

Usage:
    # Random seed
    python run_cross_locus_ism.py \
        --target_celltype "midbrain hindbrain boundary" \
        --insertion_site pIGLET14a \
        --seed 42 \
        --rounds 100 \
        --output_dir results/cross-locus/MHB/pIGLET14a/random_seed42

    # Endogenous start sequence
    python run_cross_locus_ism.py \
        --target_celltype "adaxial cell" \
        --insertion_site MHB_default \
        --start_sequence ATCG... \
        --condition_name endogenous_acta1a \
        --rounds 100 \
        --output_dir results/cross-locus/adaxial/MHB_default/endogenous_acta1a
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Cross-Locus ISM Optimization Runner")
    parser.add_argument("--target_celltype", required=True, help="Target cell type")
    parser.add_argument("--insertion_site", required=True,
                        choices=["MHB_default", "pIGLET14a", "pIGLET24b"],
                        help="Insertion site from construct registry")
    parser.add_argument("--seed", type=int, default=None,
                        help="Random seed for starting sequence (mutually exclusive with --start_sequence)")
    parser.add_argument("--start_sequence", type=str, default=None,
                        help="Endogenous start sequence (mutually exclusive with --seed)")
    parser.add_argument("--condition_name", type=str, default=None,
                        help="Condition name for output files (auto-generated if not provided)")
    parser.add_argument("--rounds", type=int, default=100, help="ISM optimization rounds")
    parser.add_argument("--timepoint", type=str, default="16hpf", help="Developmental timepoint")
    parser.add_argument("--element_length", type=int, default=200, help="Element length for random sequences")
    parser.add_argument("--objective_mode", type=str, default="log_gap", help="Objective function mode")
    parser.add_argument("--early_stopping_patience", type=int, default=50, help="Early stopping patience")
    parser.add_argument("--min_improvement", type=float, default=0.001, help="Min improvement threshold")
    parser.add_argument("--output_dir", required=True, help="Output directory for this run")
    args = parser.parse_args()

    # Validate mutually exclusive args
    if args.seed is None and args.start_sequence is None:
        parser.error("Must provide either --seed or --start_sequence")
    if args.seed is not None and args.start_sequence is not None:
        parser.error("Cannot provide both --seed and --start_sequence")

    # Generate condition name
    if args.condition_name is None:
        if args.seed is not None:
            args.condition_name = f"random_seed{args.seed}"
        else:
            args.condition_name = "endogenous_unknown"

    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)

    # Import SDK tools (heavy import — do it after arg parsing)
    from agenticcre.sdk.tools.decima_tools import (
        decima_optimize,
        generate_random_sequence,
        reset_tools_instance,
    )

    # Ensure clean model state (important when running multiple loci in sequence)
    reset_tools_instance()

    # Generate or use provided start sequence
    if args.seed is not None:
        start_sequence = generate_random_sequence(args.element_length, seed=args.seed)
        print(f"Generated random sequence with seed={args.seed}: {start_sequence[:40]}...")
    else:
        start_sequence = args.start_sequence
        print(f"Using endogenous sequence: {start_sequence[:40]}...")

    # Output CSV path
    output_csv = os.path.join(
        args.output_dir,
        f"{args.condition_name}_{args.insertion_site}_{args.timepoint}_optimization.csv"
    )

    # Record start time
    t0 = time.time()

    print(f"\n{'='*60}")
    print(f"Cross-Locus ISM Optimization")
    print(f"{'='*60}")
    print(f"  Cell type:      {args.target_celltype}")
    print(f"  Insertion site:  {args.insertion_site}")
    print(f"  Condition:       {args.condition_name}")
    print(f"  Timepoint:       {args.timepoint}")
    print(f"  Objective:       {args.objective_mode}")
    print(f"  Rounds:          {args.rounds}")
    print(f"  Output CSV:      {output_csv}")
    print(f"{'='*60}\n")

    # Run optimization
    result = decima_optimize(
        target_celltype=args.target_celltype,
        start_sequence=start_sequence,
        timepoint=args.timepoint,
        element_length=args.element_length,
        max_iterations=args.rounds,
        insertion_site=args.insertion_site,
        early_stopping_patience=args.early_stopping_patience,
        min_improvement=args.min_improvement,
        verbose=True,
        output_csv=output_csv,
        objective_mode=args.objective_mode,
    )

    elapsed = time.time() - t0

    # Check for errors
    if "error" in result:
        print(f"\nERROR: {result['error']}")
        sys.exit(1)

    # Compute log_gap from target/background means
    import numpy as np
    target_mean = result["target_mean"]
    background_mean = result["background_mean"]
    epsilon = 0.1  # match experiment parameters
    log_gap = float(np.log(target_mean + epsilon) - np.log(background_mean + epsilon))

    # Save metadata JSON
    metadata = {
        "condition_name": args.condition_name,
        "target_celltype": args.target_celltype,
        "insertion_site": args.insertion_site,
        "timepoint": args.timepoint,
        "objective_mode": args.objective_mode,
        "seed": args.seed,
        "rounds_requested": args.rounds,
        "rounds_completed": result["num_iterations"],
        "converged": result["converged"],
        "start_sequence": start_sequence,
        "best_sequence": result["best_sequence"],
        "start_score": result["start_score"],
        "best_score": result["best_score"],
        "improvement": result["improvement"],
        "target_mean": target_mean,
        "background_mean": background_mean,
        "log_gap": log_gap,
        "log_gap_epsilon": epsilon,
        "elapsed_seconds": elapsed,
        "output_csv": output_csv,
        "timestamp": datetime.now().isoformat(),
        "hostname": os.environ.get("HOSTNAME", "unknown"),
        "slurm_job_id": os.environ.get("SLURM_JOB_ID", "local"),
    }

    metadata_path = os.path.join(args.output_dir, "metadata.json")
    with open(metadata_path, "w") as f:
        json.dump(metadata, f, indent=2)

    print(f"\n{'='*60}")
    print(f"RESULTS")
    print(f"{'='*60}")
    print(f"  Best score (objective):  {result['best_score']:.4f}")
    print(f"  Start score:             {result['start_score']:.4f}")
    print(f"  Improvement:             {result['improvement']:.4f}")
    print(f"  Target mean:             {target_mean:.4f}")
    print(f"  Background mean:         {background_mean:.4f}")
    print(f"  Log-gap (eps={epsilon}):     {log_gap:.4f}")
    print(f"  Rounds completed:        {result['num_iterations']}")
    print(f"  Converged early:         {result['converged']}")
    print(f"  Elapsed time:            {elapsed:.1f}s ({elapsed/60:.1f}m)")
    print(f"  Metadata saved:          {metadata_path}")
    print(f"  Trajectory CSV:          {output_csv}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
