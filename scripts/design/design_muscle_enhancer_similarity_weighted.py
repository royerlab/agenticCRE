#!/usr/bin/env python3
"""
Design muscle enhancer using similarity-weighted loss function.

This script builds on the successful zebrafish-specific approach but uses
a more sophisticated loss function that weights off-target penalties by
celltype dissimilarity. The key insight: activation in dissimilar celltypes
(e.g., brain when targeting myotome) should be penalized more heavily
than activation in similar celltypes (e.g., somite), reflecting biological
reality where activity in related tissues is acceptable.

Key features:
- Similarity-weighted off-target penalties
- Configurable similarity power (amplifies similarity differences)
- Full genomic context (524kb)
- Zebrafish-specific Decima checkpoint
- EBFP cargo sequence for validation

Compared to design_muscle_enhancer_zebrafish.py:
1. Uses SimilarityWeightedLoss instead of simple difference
2. Penalizes dissimilar celltypes (brain, heart) more than similar ones (somite, adaxial)
3. Provides detailed analysis of dissimilarity weights
4. Generates comparison plots
"""

import os
import sys
from pathlib import Path

# Add src to path
repo_root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo_root / "src"))

import json
import numpy as np
import pandas as pd
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
from agenticcre.design.similarity_weighted_loss import (
    SimilarityWeightedLoss,
    load_similarity_data
)

print("=" * 70)
print("MUSCLE ENHANCER DESIGN - SIMILARITY-WEIGHTED APPROACH")
print("=" * 70)
print()
sys.stdout.flush()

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

# Target cell type and timepoint
TARGET_CELLTYPE = "myotome"  # Muscle tissue
TIMEPOINT = "16hpf"          # 16 hours post fertilization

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

# Similarity-weighted loss parameters
LAMBDA_OFFTARGET = 1.0  # Weight for off-target penalty
SIMILARITY_POWER = 2.0  # Amplify similarity differences (1.0=linear, 2.0=quadratic)

# EBFP cargo sequence
EBFP_seq = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCTGCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAGCCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGCACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGAACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTTCAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACAATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTGCTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGTCCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
)

print("Configuration:")
print(f"  Checkpoint: {CHECKPOINT_DIR}")
print(f"  Target: {TARGET_CELLTYPE} at {TIMEPOINT}")
print(f"  Genomic location: chr{CHROMOSOME}:{TSS_START}")
print(f"  Element length: {SEQUENCE_LENGTH} bp")
print(f"  Cargo: EBFP ({len(EBFP_seq)} bp)")
print(f"  Max iterations: {MAX_ITERATIONS}")
print()
print("Similarity-weighted loss:")
print(f"  Lambda (off-target weight): {LAMBDA_OFFTARGET}")
print(f"  Similarity power: {SIMILARITY_POWER}")
print(f"    (Higher power = amplify similarity differences)")
print()
sys.stdout.flush()

# ============================================================================
# Load Similarity Data
# ============================================================================

print("Loading celltype similarity data...")
sys.stdout.flush()

try:
    similarity_matrix, task_to_celltype = load_similarity_data(project_root=repo_root)
    print(f"✓ Loaded similarity matrix: {similarity_matrix.shape}")
    print(f"✓ Loaded task mappings: {len(task_to_celltype)} tasks")
    print()
    sys.stdout.flush()
except FileNotFoundError as e:
    print(f"✗ Error: {e}")
    print()
    print("Please run these scripts first:")
    print("  1. _archive/scripts-2026-05/consolidation/compute_zebrahub_similarity.py")
    print("  2. _archive/scripts-2026-06/inspection/create_task_celltype_mapping.py")
    print("Both generators were archived; they are kept for the record and are not maintained.")
    sys.exit(1)

# ============================================================================
# Initialize Zebrafish Decima Tools
# ============================================================================

print("Initializing zebrafish-specific Decima tools...")
print("(This may take 60-90 seconds for model loading + genomic sequence)")
print()
sys.stdout.flush()

tools = ZebrafishDecimaTools(
    checkpoint_dir=CHECKPOINT_DIR,
    genome='GRCz11',
    tss_location=(CHROMOSOME, TSS_START),
    window_size=WINDOW_SIZE,
    tss_offset=TSS_OFFSET,
    device='cuda'
)

print("✓ Tools initialized")
print()
sys.stdout.flush()

# ============================================================================
# Identify Target and Background Tasks
# ============================================================================

print(f"Identifying {TARGET_CELLTYPE} tasks at {TIMEPOINT}...")

# Filter tasks by celltype and timepoint
target_tasks, background_tasks = tools.filter_celltypes(TARGET_CELLTYPE, TIMEPOINT)

target_indices = target_tasks.index.tolist()
background_indices = background_tasks.index.tolist()

print(f"✓ Found {len(target_indices)} target tasks ({TARGET_CELLTYPE})")
print(f"✓ Found {len(background_indices)} background tasks (others)")
print()

# Show target task details
print("Target tasks:")
for idx in target_indices[:5]:
    if idx in task_to_celltype:
        info = task_to_celltype[idx]
        print(f"  Task {idx}: {info['celltype']} at {info['timepoint']} ({info['n_cells']} cells)")
if len(target_indices) > 5:
    print(f"  ... and {len(target_indices) - 5} more")
print()

# ============================================================================
# Create Similarity-Weighted Loss Function
# ============================================================================

print("Creating similarity-weighted loss function...")

loss_fn = SimilarityWeightedLoss(
    target_task_indices=target_indices,
    offtarget_task_indices=background_indices,
    similarity_matrix=similarity_matrix,
    task_to_celltype=task_to_celltype,
    lambda_offtarget=LAMBDA_OFFTARGET,
    similarity_power=SIMILARITY_POWER
)

print(f"✓ Created loss function: {loss_fn}")
print()

# Show similarity weight distribution
loss_fn.summary(top_k=10)

# ============================================================================
# Create Start Sequence
# ============================================================================

print("\nCreating start sequence...")

def create_start_sequence(length: int = 200, seed: int = 42) -> str:
    """Create semi-random start sequence with TATA box."""
    np.random.seed(seed)
    nucs = ['A', 'T', 'C', 'G']
    seq_list = list(np.random.choice(nucs, size=length))

    # Insert TATA box at position 30
    tata_box = list('TATAAA')
    for i, nuc in enumerate(tata_box):
        if 30 + i < length:
            seq_list[30 + i] = nuc

    return ''.join(seq_list)

start_sequence = create_start_sequence(length=SEQUENCE_LENGTH, seed=SEED)

print(f"✓ Created {len(start_sequence)} bp start sequence")
print(f"  First 60 bp: {start_sequence[:60]}")
print()

# ============================================================================
# Predict Baseline Activity
# ============================================================================

print("Predicting baseline activity with genomic context...")

baseline_predictions = tools.predict_activity(
    element_sequence=start_sequence,
    cargo_seq=EBFP_seq
)

# Calculate baseline specificity using both methods
# Method 1: Simple difference (for comparison)
baseline_target_mean = baseline_predictions[target_indices].mean()
baseline_background_mean = baseline_predictions[background_indices].mean()
baseline_simple_score = baseline_target_mean - baseline_background_mean

# Method 2: Similarity-weighted
baseline_weighted_score = loss_fn.evaluate(baseline_predictions)

print(f"✓ Baseline activity:")
print(f"  Target ({TARGET_CELLTYPE}): {baseline_target_mean:.4f}")
print(f"  Background (others): {baseline_background_mean:.4f}")
print(f"  Simple score (difference): {baseline_simple_score:.4f}")
print(f"  Weighted score: {baseline_weighted_score:.4f}")
print()

# ============================================================================
# Define Custom Optimization with Similarity-Weighted Loss
# ============================================================================

def optimize_with_similarity_weighting(
    tools: ZebrafishDecimaTools,
    start_sequence: str,
    loss_fn: SimilarityWeightedLoss,
    cargo_seq: str,
    max_iterations: int = 50,
    early_stopping_patience: int = 10,
    min_improvement: float = 0.001,
    verbose: bool = True,
    output_csv: str = None
):
    """
    Optimize sequence using similarity-weighted loss.

    This is a custom ISM optimization that uses the similarity-weighted
    loss function to guide mutations.
    """
    current_sequence = start_sequence
    best_sequence = start_sequence
    best_score = loss_fn.evaluate(
        tools.predict_activity(start_sequence, cargo_seq=cargo_seq)
    )

    history = []
    no_improvement_count = 0

    for iteration in range(max_iterations):
        if verbose:
            print(f"Iteration {iteration + 1}/{max_iterations}")
            print(f"  Current score: {best_score:.4f}")
            sys.stdout.flush()

        # Generate all possible single mutations
        improved = False
        candidates = []

        for pos in range(len(current_sequence)):
            current_nuc = current_sequence[pos]
            for new_nuc in ['A', 'T', 'C', 'G']:
                if new_nuc != current_nuc:
                    # Create mutant
                    mutant = current_sequence[:pos] + new_nuc + current_sequence[pos+1:]

                    # Predict activity
                    predictions = tools.predict_activity(mutant, cargo_seq=cargo_seq)

                    # Score with similarity-weighted loss
                    score = loss_fn.evaluate(predictions)

                    candidates.append({
                        'position': pos,
                        'from': current_nuc,
                        'to': new_nuc,
                        'sequence': mutant,
                        'score': score
                    })

        # Find best candidate
        if candidates:
            candidates_df = pd.DataFrame(candidates)
            best_candidate = candidates_df.loc[candidates_df['score'].idxmax()]

            improvement = best_candidate['score'] - best_score

            if improvement > min_improvement:
                current_sequence = best_candidate['sequence']
                best_sequence = current_sequence
                best_score = best_candidate['score']
                improved = True
                no_improvement_count = 0

                if verbose:
                    print(f"  ✓ Improvement: {improvement:+.4f}")
                    print(f"    Mutation: {best_candidate['from']}{best_candidate['position']}{best_candidate['to']}")
                    sys.stdout.flush()
            else:
                no_improvement_count += 1
                if verbose:
                    print(f"  No significant improvement ({no_improvement_count}/{early_stopping_patience})")
                    sys.stdout.flush()

        # Save history
        history.append({
            'iteration': iteration + 1,
            'score': best_score,
            'improved': improved
        })

        # Early stopping
        if no_improvement_count >= early_stopping_patience:
            if verbose:
                print(f"\n✓ Early stopping after {iteration + 1} iterations")
                sys.stdout.flush()
            break

    # Save history to CSV if requested
    if output_csv:
        history_df = pd.DataFrame(history)
        history_df.to_csv(output_csv, index=False)
        if verbose:
            print(f"\n✓ Saved optimization history to {output_csv}")
            sys.stdout.flush()

    # Get final predictions
    final_predictions = tools.predict_activity(best_sequence, cargo_seq=cargo_seq)
    final_target_mean = final_predictions[loss_fn.target_task_indices].mean()
    final_background_mean = final_predictions[loss_fn.offtarget_task_indices].mean()

    return {
        'best_sequence': best_sequence,
        'best_score': best_score,
        'num_iterations': len(history),
        'target_mean': final_target_mean,
        'background_mean': final_background_mean,
        'history': history
    }

# ============================================================================
# Run Optimization
# ============================================================================

print("=" * 70)
print("STARTING SIMILARITY-WEIGHTED OPTIMIZATION")
print("=" * 70)
print()

# Output directory
output_dir = repo_root / "reports" / "muscle_promoters_similarity_weighted"
output_dir.mkdir(exist_ok=True, parents=True)
output_csv = output_dir / f"similarity_weighted_opt_history.csv"

print("This will take approximately 15-30 minutes...")
print(f"(Testing ~600 mutations per iteration, {MAX_ITERATIONS} iterations max)")
print()
sys.stdout.flush()

result = optimize_with_similarity_weighting(
    tools=tools,
    start_sequence=start_sequence,
    loss_fn=loss_fn,
    cargo_seq=EBFP_seq,
    max_iterations=MAX_ITERATIONS,
    early_stopping_patience=EARLY_STOPPING_PATIENCE,
    min_improvement=0.001,
    verbose=True,
    output_csv=str(output_csv)
)

designed_sequence = result['best_sequence']
final_score = result['best_score']
num_iterations = result['num_iterations']

print()
print("=" * 70)
print("OPTIMIZATION COMPLETE")
print("=" * 70)
print()

# ============================================================================
# Display Results
# ============================================================================

print("RESULTS")
print("=" * 70)
print()

print(f"Similarity-weighted score improvement: {final_score - baseline_weighted_score:.4f}")
print(f"  Baseline:  {baseline_weighted_score:.4f}")
print(f"  Optimized: {final_score:.4f}")
print()

print(f"Target activity ({TARGET_CELLTYPE}):")
print(f"  Baseline:  {baseline_target_mean:.4f}")
print(f"  Optimized: {result['target_mean']:.4f}")
print(f"  Change: {result['target_mean'] - baseline_target_mean:+.4f}")
print(f"  Fold change: {result['target_mean'] / baseline_target_mean:.2f}x")
print()

print(f"Background activity (other celltypes):")
print(f"  Baseline:  {baseline_background_mean:.4f}")
print(f"  Optimized: {result['background_mean']:.4f}")
print(f"  Change: {result['background_mean'] - baseline_background_mean:+.4f}")
print()

# Sequence changes
n_mutations = sum(s != d for s, d in zip(start_sequence, designed_sequence))
print(f"Sequence changes: {n_mutations} / {len(start_sequence)} bp ({n_mutations/len(start_sequence):.1%})")
print()

print("Sequence comparison (first 100 bp):")
print(f"  Start:    {start_sequence[:100]}")
print(f"  Designed: {designed_sequence[:100]}")
print(f"            {''.join(['^' if s != d else ' ' for s, d in zip(start_sequence[:100], designed_sequence[:100])])}")
print()

print(f"Iterations: {num_iterations} / {MAX_ITERATIONS}")
print()
sys.stdout.flush()

# ============================================================================
# Comparison: Simple vs Similarity-Weighted
# ============================================================================

print("=" * 70)
print("COMPARISON: SIMPLE vs SIMILARITY-WEIGHTED")
print("=" * 70)
print()

# Calculate simple difference for final sequence
final_predictions = tools.predict_activity(designed_sequence, cargo_seq=EBFP_seq)
final_simple_score = result['target_mean'] - result['background_mean']

print("Baseline scores:")
print(f"  Simple (target - background): {baseline_simple_score:.4f}")
print(f"  Similarity-weighted:          {baseline_weighted_score:.4f}")
print()

print("Optimized scores:")
print(f"  Simple (target - background): {final_simple_score:.4f}")
print(f"  Similarity-weighted:          {final_score:.4f}")
print()

print("Improvement:")
print(f"  Simple approach:       {final_simple_score - baseline_simple_score:.4f}")
print(f"  Similarity-weighted:   {final_score - baseline_weighted_score:.4f}")
print()

# ============================================================================
# Save Results
# ============================================================================

print("Saving results...")

# Save FASTA
fasta_path = output_dir / "muscle_enhancer_similarity_weighted.fasta"
with open(fasta_path, 'w') as f:
    f.write(f">muscle_enhancer_similarity_weighted_{TARGET_CELLTYPE}_{TIMEPOINT}\n")
    f.write(f"{designed_sequence}\n")
    f.write(f"\n")
    f.write(">start_sequence\n")
    f.write(f"{start_sequence}\n")
    f.write(f"\n")
    f.write(">full_construct_for_cloning\n")
    f.write(f"# Element (200 bp) + EBFP cargo ({len(EBFP_seq)} bp)\n")
    f.write(f"{designed_sequence}{EBFP_seq}\n")

print(f"✓ Sequences saved to: {fasta_path}")

# Save detailed results
results_path = output_dir / "similarity_weighted_results.txt"
with open(results_path, 'w') as f:
    f.write("MUSCLE ENHANCER DESIGN - SIMILARITY-WEIGHTED APPROACH\n")
    f.write("=" * 70 + "\n\n")

    f.write("Approach: Similarity-weighted loss with zebrafish Decima\n\n")

    f.write(f"Target: {TARGET_CELLTYPE} at {TIMEPOINT}\n")
    f.write(f"Genomic location: chr{CHROMOSOME}:{TSS_START}\n\n")

    f.write("Loss function parameters:\n")
    f.write(f"  Lambda (off-target weight): {LAMBDA_OFFTARGET}\n")
    f.write(f"  Similarity power: {SIMILARITY_POWER}\n\n")

    f.write(f"Score improvement: {final_score - baseline_weighted_score:.4f}\n")
    f.write(f"  Baseline:  {baseline_weighted_score:.4f}\n")
    f.write(f"  Optimized: {final_score:.4f}\n\n")

    f.write(f"Target activity:\n")
    f.write(f"  Baseline:  {baseline_target_mean:.4f}\n")
    f.write(f"  Optimized: {result['target_mean']:.4f}\n")
    f.write(f"  Fold change: {result['target_mean'] / baseline_target_mean:.2f}x\n\n")

    f.write(f"Background activity:\n")
    f.write(f"  Baseline:  {baseline_background_mean:.4f}\n")
    f.write(f"  Optimized: {result['background_mean']:.4f}\n\n")

    f.write(f"Mutations: {n_mutations} / {len(start_sequence)} bp\n")
    f.write(f"Iterations: {num_iterations}\n\n")

    f.write("Designed element (200 bp):\n")
    f.write(f"{designed_sequence}\n\n")

    f.write(f"Full construct (element + EBFP, {len(designed_sequence) + len(EBFP_seq)} bp):\n")
    f.write(f"{designed_sequence}{EBFP_seq}\n\n")

print(f"✓ Results saved to: {results_path}")

# Save similarity weights analysis
weights_path = output_dir / "similarity_weights_analysis.json"
with open(weights_path, 'w') as f:
    weights_data = {
        'target_tasks': target_indices,
        'offtarget_tasks': background_indices,
        'offtarget_weights': loss_fn.offtarget_weights.tolist(),
        'weight_statistics': {
            'mean': float(loss_fn.offtarget_weights.mean()),
            'std': float(loss_fn.offtarget_weights.std()),
            'min': float(loss_fn.offtarget_weights.min()),
            'max': float(loss_fn.offtarget_weights.max())
        },
        'parameters': {
            'lambda_offtarget': LAMBDA_OFFTARGET,
            'similarity_power': SIMILARITY_POWER
        }
    }
    json.dump(weights_data, f, indent=2)

print(f"✓ Similarity weights saved to: {weights_path}")
print()

print("=" * 70)
print("DESIGN COMPLETE!")
print("=" * 70)
print()
print("Next steps:")
print(f"1. Review designed sequence: {fasta_path}")
print(f"2. Check optimization history: {output_csv}")
print(f"3. See detailed results: {results_path}")
print(f"4. Analyze similarity weights: {weights_path}")
print("5. Compare with simple approach (design_muscle_enhancer_zebrafish.py)")
print()
print("For experimental validation:")
print("  - Clone full construct (element + EBFP) into expression vector")
print("  - Inject into zebrafish embryos (1-cell stage)")
print("  - Image EBFP fluorescence at 14-19 hpf")
print("  - Check for myotome-specific expression")
sys.stdout.flush()
