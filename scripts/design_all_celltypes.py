#!/usr/bin/env python3
"""
Design enhancers for all 25 celltypes at 16hpf using both approaches.

This script systematically generates synthetic regulatory elements for each
celltype using two approaches:
1. Simple approach: Equal off-target penalization
2. Similarity-weighted approach: Dissimilarity-based penalization

Designed to be run as SLURM array job where each job handles ONE design
(celltype + approach combination).

Usage:
    # Run single design locally
    python design_all_celltypes.py --celltype myotome --approach simple

    # Run as SLURM array job (50 jobs: 25 celltypes × 2 approaches)
    sbatch submit_all_celltypes.sh
"""

import sys
import argparse
import time
from pathlib import Path
from typing import Dict, Any

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

import json
import numpy as np
import pandas as pd
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
from agenticcre.design.similarity_weighted_loss import (
    SimilarityWeightedLoss,
    load_similarity_data
)
from agenticcre.design.simple_loss import SimpleLoss

# ============================================================================
# Configuration
# ============================================================================

# Checkpoint directory
CHECKPOINT_DIR = "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# Timepoint for all designs
TIMEPOINT = "16hpf"

# All 25 celltypes at 16hpf (tasks 60-84)
CELLTYPES_16HPF = [
    "adaxial cell",              # task 60
    "brain",                     # task 61
    "common myeloid progenitor", # task 62
    "ectodermal cell",           # task 63
    "floor plate",               # task 64
    "hatching gland cell",       # task 65
    "head mesenchyme",           # task 66
    "heart",                     # task 67
    "hematopoietic system",      # task 68
    "lateral mesoderm",          # task 69
    "lens placode",              # task 70
    "midbrain hindbrain boundary", # task 71
    "myotome",                   # task 72
    "neural crest",              # task 73
    "neural tube",               # task 74
    "notochord",                 # task 75
    "optic vesicle",             # task 76
    "otic placode",              # task 77
    "paraxial mesoderm",         # task 78
    "periderm",                  # task 79
    "pronephros",                # task 80
    "somite",                    # task 81
    "spinal cord neural tube",   # task 82
    "telencephalon",             # task 83
    "trigeminal placode",        # task 84
]

# Genomic location for insertion
CHROMOSOME = "4"
TSS_START = 29480218
TSS_OFFSET = 163840
WINDOW_SIZE = 524288

# Design parameters
SEQUENCE_LENGTH = 200
SEED = 42
MAX_ITERATIONS = 50
EARLY_STOPPING_PATIENCE = 10

# Loss function parameters
LAMBDA_OFFTARGET = 1.0      # Weight for off-target penalty
SIMILARITY_POWER = 2.0      # Amplify similarity differences (for weighted approach)

# EBFP cargo sequence
EBFP_seq = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCTGCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAGCCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGCACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGAACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTTCAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACAATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTGCTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGTCCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
)

# Celltypes to track trajectories for (all 25 at 16hpf)
CELLTYPES_TO_TRACK = CELLTYPES_16HPF

# Output directory
OUTPUT_BASE = repo_root / "results" / "directed_evo_celltypes_16hpf" / "designs"

# ============================================================================
# Helper Functions
# ============================================================================

def create_start_sequence(length: int = 200, seed: int = 42) -> str:
    """Create semi-random start sequence with TATA box."""
    np.random.seed(seed)
    nucs = ['A', 'T', 'C', 'G']
    seq_list = list(np.random.choice(nucs, size=length))

    # Insert TATA box at position 30
    tata_box = list('TATAAA')
    seq_list[30:30+len(tata_box)] = tata_box

    return ''.join(seq_list)


def create_output_directory(celltype: str, approach: str, suffix: str = "") -> Path:
    """Create output directory for this design."""
    # Sanitize celltype name for filesystem
    celltype_safe = celltype.replace(" ", "_").replace("/", "_")
    output_dir = OUTPUT_BASE / f"{celltype_safe}_{approach}{suffix}"
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def save_trajectories(history: list, output_dir: Path, task_to_celltype: dict,
                     celltypes_to_track: list, timepoint: str, tools):
    """Save celltype trajectories per round."""

    # Build celltype -> task index mapping for this timepoint
    celltype_to_task = {}
    for task_idx, info in task_to_celltype.items():
        if info['timepoint'] == timepoint and info['celltype'] in celltypes_to_track:
            celltype_to_task[info['celltype']] = task_idx

    # Initialize trajectory storage
    trajectories = {ct: [] for ct in celltypes_to_track}

    # Extract sequence at each round
    sequences = []
    for entry in history:
        sequences.append(entry['sequence'])

    # Predict activities for each round
    print(f"  Computing trajectories for {len(sequences)} rounds...")
    for round_num, seq in enumerate(sequences):
        if round_num % 10 == 0:
            print(f"    Round {round_num}/{len(sequences)}")
            sys.stdout.flush()

        predictions = tools.predict_activity(seq, cargo_seq=EBFP_seq)

        for celltype in celltypes_to_track:
            task_idx = celltype_to_task.get(celltype)
            if task_idx is not None:
                activity = predictions[task_idx]
                trajectories[celltype].append(activity)
            else:
                trajectories[celltype].append(np.nan)

    # Create DataFrame
    df = pd.DataFrame(trajectories)
    df.insert(0, 'round', range(len(sequences)))

    # Save
    output_file = output_dir / "celltype_trajectories_per_round.csv"
    df.to_csv(output_file, index=False)
    print(f"  ✓ Saved trajectories: {output_file}")

    return df


def save_optimization_history(history: list, output_dir: Path):
    """Save full optimization history."""
    df = pd.DataFrame(history)
    output_file = output_dir / "optimization_history.csv"
    df.to_csv(output_file, index=False)
    print(f"  ✓ Saved history: {output_file}")


def save_final_sequence(sequence: str, output_dir: Path):
    """Save final optimized sequence."""
    output_file = output_dir / "optimized_sequence.txt"
    with open(output_file, 'w') as f:
        f.write(sequence)
    print(f"  ✓ Saved sequence: {output_file}")


# ============================================================================
# Custom ISM Optimization with Custom Loss Functions
# ============================================================================

def optimize_with_custom_loss(
    tools,
    start_sequence: str,
    loss_fn,
    cargo_seq: str = '',
    max_iterations: int = 50,
    early_stopping_patience: int = 10,
    min_improvement: float = 0.001,
    verbose: bool = True
) -> Dict[str, Any]:
    """
    Custom ISM optimization using a custom loss function.

    This replicates the logic from ZebrafishDecimaTools.optimize_sequence()
    but allows using custom loss functions (SimpleLoss or SimilarityWeightedLoss).
    """
    from grelu.sequence.mutate import mutate
    from collections import deque
    from tqdm import tqdm
    import torch

    # Place initial sequence in genomic context
    full_inserted = tools._place_sequence(
        start_sequence + cargo_seq,
        tools.tss_offset
    )

    current_sequence = full_inserted
    element_length = len(start_sequence)

    # Track progress
    specificity_history = deque(maxlen=early_stopping_patience * 2)
    results = []
    start_time_opt = time.time()

    if verbose:
        print(f"Starting custom ISM optimization:")
        print(f"  Element length: {element_length} bp")
        print(f"  Max iterations: {max_iterations}")
        print(f"  Loss function: {loss_fn.__class__.__name__}")

    # Optimization loop
    for round_num in tqdm(range(max_iterations), desc="Optimization", disable=not verbose):
        round_start = time.time()

        # IMPORTANT: We want to MAXIMIZE specificity (target - background)
        # SimpleLoss computes: score = target_mean - lambda * background_mean
        # With lambda=1.0, this is exactly (target - background)
        # So we initialize to -inf and look for score > best to MAXIMIZE
        best_mutation = {
            'position': -1,
            'base': '',
            'score': float('-inf'),  # MAXIMIZE score (target - background)
            'target_mean': 0,
            'background_mean': 0
        }

        # Test all single-nucleotide mutations
        for position in range(tools.tss_offset, tools.tss_offset + element_length):
            current_base = current_sequence[position]

            for base in ['A', 'T', 'G', 'C']:
                if base == current_base:
                    continue

                # Create mutated sequence
                mutated_seq = mutate(current_sequence, allele=base, pos=position)
                current_element = mutated_seq[tools.tss_offset:tools.tss_offset + element_length]

                # Predict with genomic context
                predictions = tools.predict_activity(
                    element_sequence=current_element,
                    cargo_seq=cargo_seq
                )

                # Convert to torch tensor for loss function
                predictions_tensor = torch.tensor(predictions, dtype=torch.float32)

                # Calculate specificity score using SimpleLoss
                # SimpleLoss computes: score = target_mean - lambda * background_mean
                # Higher score = better specificity (we want to MAXIMIZE this)
                score = loss_fn(predictions_tensor)

                # Also track target and background means for logging
                target_mean = predictions[loss_fn.target_task_indices].mean()
                background_mean = predictions[loss_fn.offtarget_task_indices].mean()

                # Track best mutation (HIGHEST score = best specificity)
                # score = target - background, so higher is better
                if score > best_mutation['score']:
                    best_mutation.update({
                        'position': position,
                        'base': base,
                        'score': score,
                        'target_mean': target_mean,
                        'background_mean': background_mean
                    })

        # Apply best mutation
        current_sequence = mutate(
            current_sequence,
            allele=best_mutation['base'],
            pos=best_mutation['position']
        )
        current_element = current_sequence[tools.tss_offset:tools.tss_offset + element_length]

        # Track score history for early stopping
        # score IS specificity (target - background), higher is better
        specificity = best_mutation['score']
        specificity_history.append(specificity)

        # Check convergence
        converged = False
        if len(specificity_history) >= early_stopping_patience:
            recent_avg = np.mean(list(specificity_history)[-early_stopping_patience//2:])
            older_avg = np.mean(list(specificity_history)[-early_stopping_patience:-early_stopping_patience//2])
            improvement = recent_avg - older_avg
            converged = improvement < min_improvement

        # Record results
        round_time = time.time() - round_start
        results.append({
            'round': round_num + 1,
            'position': best_mutation['position'] - tools.tss_offset,
            'base': best_mutation['base'],
            'score': best_mutation['score'],  # score = target - background
            'specificity': specificity,  # Same as score (for backwards compatibility)
            'target_mean': best_mutation['target_mean'],
            'background_mean': best_mutation['background_mean'],
            'sequence': current_element,
            'time_elapsed': time.time() - start_time_opt,
            'converged': converged
        })

        # Progress reporting
        if verbose and (round_num % 10 == 0 or round_num < 5):
            print(f"Round {round_num + 1}: "
                  f"Specificity = {best_mutation['score']:.4f}, "
                  f"Position = {best_mutation['position'] - tools.tss_offset}, "
                  f"Base = {best_mutation['base']}")

        # Early stopping
        if converged and round_num >= early_stopping_patience:
            if verbose:
                print(f"Early stopping at round {round_num + 1}")
            break

    # Create history DataFrame
    history_df = pd.DataFrame(results)

    final_time = time.time() - start_time_opt
    if verbose:
        print(f"✓ Optimization complete in {final_time:.1f}s")
        print(f"  Final specificity: {specificity:.4f} (target - background)")
        print(f"  Iterations: {len(results)}")

    return {
        'best_sequence': current_element,
        'best_score': specificity,  # specificity = target_mean - background_mean
        'history': history_df,
        'num_iterations': len(results),
        'target_mean': best_mutation['target_mean'],
        'background_mean': best_mutation['background_mean']
    }


# ============================================================================
# Main Design Function
# ============================================================================

def design_enhancer(celltype: str, approach: str, similarity_power: float = 2.0,
                    output_suffix: str = ""):
    """Design enhancer for specified celltype using specified approach."""

    start_time = time.time()

    print("=" * 80)
    print(f"ENHANCER DESIGN: {celltype.upper()} ({approach.upper()} APPROACH)")
    print("=" * 80)
    print()

    # Create output directory
    output_dir = create_output_directory(celltype, approach, output_suffix)
    print(f"Output directory: {output_dir}")
    print()
    sys.stdout.flush()

    # Load similarity data (needed for weighted approach and for saving)
    print("Loading similarity data...")
    try:
        similarity_matrix, task_to_celltype = load_similarity_data(project_root=repo_root)
        print(f"  ✓ Loaded similarity matrix: {similarity_matrix.shape}")
        print(f"  ✓ Loaded task mappings: {len(task_to_celltype)} tasks")
    except FileNotFoundError as e:
        print(f"  ✗ Error: {e}")
        print("  Please run scripts/compute_zebrahub_similarity.py first")
        sys.exit(1)
    print()
    sys.stdout.flush()

    # Initialize Decima tools
    print("Initializing Decima tools...")
    print("  (This may take 60-90 seconds)")
    sys.stdout.flush()

    tools = ZebrafishDecimaTools(
        checkpoint_dir=CHECKPOINT_DIR,
        genome='GRCz11',
        tss_location=(CHROMOSOME, TSS_START),
        window_size=WINDOW_SIZE,
        tss_offset=TSS_OFFSET,
        device='cuda'
    )
    print("  ✓ Tools initialized")
    print()
    sys.stdout.flush()

    # Identify target and background tasks
    print(f"Identifying tasks for {celltype} at {TIMEPOINT}...")
    target_tasks, background_tasks = tools.filter_celltypes(celltype, TIMEPOINT)

    target_indices = target_tasks.index.tolist()
    background_indices = background_tasks.index.tolist()

    print(f"  ✓ Target tasks: {len(target_indices)}")
    print(f"  ✓ Background tasks: {len(background_indices)}")
    print()
    sys.stdout.flush()

    # Create loss function based on approach
    print(f"Creating loss function ({approach})...")

    if approach == "simple":
        loss_fn = SimpleLoss(
            target_task_indices=target_indices,
            offtarget_task_indices=background_indices,
            lambda_offtarget=LAMBDA_OFFTARGET
        )
        print(f"  ✓ Simple loss (equal off-target penalties)")

    elif approach == "weighted":
        loss_fn = SimilarityWeightedLoss(
            target_task_indices=target_indices,
            offtarget_task_indices=background_indices,
            similarity_matrix=similarity_matrix,
            task_to_celltype=task_to_celltype,
            lambda_offtarget=LAMBDA_OFFTARGET,
            similarity_power=similarity_power
        )
        print(f"  ✓ Similarity-weighted loss (dissimilarity-based penalties)")
        print(f"  ✓ Similarity power: {similarity_power}")

    else:
        raise ValueError(f"Unknown approach: {approach}")

    print()
    sys.stdout.flush()

    # Create start sequence
    print("Creating start sequence...")
    start_sequence = create_start_sequence(length=SEQUENCE_LENGTH, seed=SEED)
    print(f"  ✓ Length: {len(start_sequence)} bp")
    print(f"  ✓ Preview: {start_sequence[:50]}...")
    print()
    sys.stdout.flush()

    # Run optimization
    print(f"Running optimization ({MAX_ITERATIONS} iterations max)...")
    print()
    sys.stdout.flush()

    # Use custom optimization with the appropriate loss function
    result = optimize_with_custom_loss(
        tools=tools,
        start_sequence=start_sequence,
        loss_fn=loss_fn,
        cargo_seq=EBFP_seq,
        max_iterations=MAX_ITERATIONS,
        early_stopping_patience=EARLY_STOPPING_PATIENCE,
        verbose=True
    )

    print()
    print("Optimization complete!")
    print(f"  Final score: {result['best_score']:.6f}")
    print(f"  Iterations: {result['num_iterations']}")
    print()
    sys.stdout.flush()

    # Save outputs
    print("Saving outputs...")
    save_final_sequence(result['best_sequence'], output_dir)

    # Convert DataFrame history to list format for compatibility
    history_list = result['history'].to_dict('records')
    save_optimization_history(history_list, output_dir)
    save_trajectories(
        history_list,
        output_dir,
        task_to_celltype,
        CELLTYPES_TO_TRACK,
        TIMEPOINT,
        tools
    )
    print()

    # Runtime summary
    elapsed = time.time() - start_time
    print(f"Total runtime: {elapsed/60:.1f} minutes")
    print("=" * 80)
    print()

    return result


# ============================================================================
# Command-Line Interface
# ============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Design enhancers for all 25 celltypes at 16hpf"
    )
    parser.add_argument(
        "--celltype",
        type=str,
        required=True,
        choices=CELLTYPES_16HPF,
        help="Target celltype"
    )
    parser.add_argument(
        "--approach",
        type=str,
        required=True,
        choices=["simple", "weighted"],
        help="Penalization approach (simple or weighted)"
    )
    parser.add_argument(
        "--job-id",
        type=int,
        default=None,
        help="SLURM array job ID (for logging)"
    )
    parser.add_argument(
        "--similarity-power",
        type=float,
        default=2.0,
        help="Similarity power for weighting (default: 2.0). "
             "1.0=linear, 2.0=quadratic, 0.5=square root"
    )
    parser.add_argument(
        "--output-suffix",
        type=str,
        default="",
        help="Suffix to add to output directory name (e.g., '_power_1')"
    )

    args = parser.parse_args()

    # Log job info if provided
    if args.job_id is not None:
        print(f"SLURM Job ID: {args.job_id}")
        print()

    # Run design
    design_enhancer(args.celltype, args.approach,
                    similarity_power=args.similarity_power,
                    output_suffix=args.output_suffix)


if __name__ == "__main__":
    main()
