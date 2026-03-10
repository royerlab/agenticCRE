#!/usr/bin/env python3
"""
Design eye-specific enhancer at 24hpf using similarity-weighted loss.

Target: optic cup (929 cells, task index 132)
Timepoint: 24hpf

This script uses the similarity-weighted loss function to:
- Maximize target activity in optic cup
- Penalize off-target activity with dissimilarity weighting
- Amplify penalties for dissimilar cell types (e.g., muscle, heart)

Expected eye-specific TFs: PAX6, SOX2, RAX, SIX3, OTX2
"""

import sys
from pathlib import Path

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

print("=" * 70)
print("EYE-SPECIFIC ENHANCER DESIGN - SIMILARITY-WEIGHTED APPROACH")
print("=" * 70)
print()
print("AgenticCRE V2 - Agentic Framework")
print()
sys.stdout.flush()

# ============================================================================
# Configuration
# ============================================================================

# Checkpoint directory
CHECKPOINT_DIR = "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# Target cell type and timepoint
TARGET_CELLTYPE = "optic cup"
TIMEPOINT = "24hpf"

# Genomic location for insertion (generic safe harbor)
CHROMOSOME = "4"
TSS_START = 29480218
TSS_OFFSET = 163840
WINDOW_SIZE = 524288

# Design parameters
SEQUENCE_LENGTH = 200
SEED = 42
MAX_ITERATIONS = 50  # User-confirmed parameter
EARLY_STOPPING_PATIENCE = 10

# Similarity-weighted loss parameters (user-confirmed)
LAMBDA_OFFTARGET = 1.0
SIMILARITY_POWER = 2.0  # Quadratic penalty for dissimilar cells

# Output directory
OUTPUT_DIR = repo_root / "results" / "eye_enhancer_24hpf_agentV2"
OUTPUT_DIR.mkdir(exist_ok=True, parents=True)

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
print(f"  Output: {OUTPUT_DIR}")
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
    print("  1. scripts/compute_zebrahub_similarity.py")
    print("  2. scripts/create_task_celltype_mapping.py")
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

# Show some background tasks (eye-related vs distant)
print("Sample background tasks:")
eye_related = []
distant = []
for idx in background_indices:
    if idx in task_to_celltype:
        info = task_to_celltype[idx]
        celltype = info['celltype'].lower()
        if 'lens' in celltype or 'retina' in celltype or 'eye' in celltype:
            eye_related.append((idx, info))
        elif 'myotome' in celltype or 'muscle' in celltype or 'heart' in celltype:
            distant.append((idx, info))

print("  Eye-related (should have lower penalty):")
for idx, info in eye_related[:3]:
    print(f"    Task {idx}: {info['celltype']} ({info['n_cells']} cells)")

print("  Distant tissues (should have higher penalty):")
for idx, info in distant[:3]:
    print(f"    Task {idx}: {info['celltype']} ({info['n_cells']} cells)")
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
    """Create random start sequence."""
    np.random.seed(seed)
    nucs = ['A', 'T', 'C', 'G']
    seq_list = list(np.random.choice(nucs, size=length))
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
baseline_target_mean = baseline_predictions[target_indices].mean()
baseline_background_mean = baseline_predictions[background_indices].mean()
baseline_simple_score = baseline_target_mean - baseline_background_mean

# Similarity-weighted
baseline_weighted_score = loss_fn.evaluate(baseline_predictions)

print(f"✓ Baseline activity:")
print(f"  Target ({TARGET_CELLTYPE}): {baseline_target_mean:.4f}")
print(f"  Background (others): {baseline_background_mean:.4f}")
print(f"  Simple score (difference): {baseline_simple_score:.4f}")
print(f"  Weighted score: {baseline_weighted_score:.4f}")
print()

# ============================================================================
# Custom Optimization with Similarity-Weighted Loss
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
        'history': history,
        'final_predictions': final_predictions
    }

# ============================================================================
# Run Optimization
# ============================================================================

print("=" * 70)
print("STARTING SIMILARITY-WEIGHTED OPTIMIZATION FOR OPTIC CUP")
print("=" * 70)
print()

output_csv = OUTPUT_DIR / "optimization_history.csv"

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

# Calculate simple specificity
final_simple_score = result['target_mean'] - result['background_mean']

print(f"Similarity-weighted score improvement: {final_score - baseline_weighted_score:.4f}")
print(f"  Baseline:  {baseline_weighted_score:.4f}")
print(f"  Optimized: {final_score:.4f}")
print()

print(f"Simple specificity (target - background):")
print(f"  Baseline:  {baseline_simple_score:.4f}")
print(f"  Optimized: {final_simple_score:.4f}")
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
# Comparison with Baseline V1
# ============================================================================

print("=" * 70)
print("COMPARISON WITH BASELINE (V1 without similarity weighting)")
print("=" * 70)
print()

# Load V1 baseline if exists
v1_result_path = repo_root / "results" / "eye_enhancer_24hpf" / "design_result.json"
if v1_result_path.exists():
    with open(v1_result_path) as f:
        v1_result = json.load(f)
    print("V1 baseline (simple loss):")
    print(f"  Specificity: {v1_result['specificity_score']:.4f}")
    print(f"  Target activity: {v1_result['target_mean']:.4f}")
    print(f"  Background activity: {v1_result['background_mean']:.4f}")
    print()
    print("V2 (similarity-weighted):")
    print(f"  Specificity: {final_simple_score:.4f}")
    print(f"  Target activity: {result['target_mean']:.4f}")
    print(f"  Background activity: {result['background_mean']:.4f}")
    print()
    print(f"Improvement over V1: {final_simple_score - v1_result['specificity_score']:+.4f}")
else:
    print("No V1 baseline found for comparison")
print()

# ============================================================================
# Save Results
# ============================================================================

print("Saving results...")

# Save designed sequence
seq_path = OUTPUT_DIR / "optimized_sequence.txt"
with open(seq_path, 'w') as f:
    f.write(designed_sequence)
print(f"✓ Sequence saved to: {seq_path}")

# Save FASTA
fasta_path = OUTPUT_DIR / "eye_enhancer_similarity_weighted.fasta"
with open(fasta_path, 'w') as f:
    f.write(f">eye_enhancer_optic_cup_24hpf_v2\n")
    f.write(f"{designed_sequence}\n")
    f.write(f"\n")
    f.write(">start_sequence\n")
    f.write(f"{start_sequence}\n")
    f.write(f"\n")
    f.write(">full_construct_for_cloning\n")
    f.write(f"# Element (200 bp) + EBFP cargo ({len(EBFP_seq)} bp)\n")
    f.write(f"{designed_sequence}{EBFP_seq}\n")
print(f"✓ FASTA saved to: {fasta_path}")

# Save JSON results
results_json = {
    'target_celltype': TARGET_CELLTYPE,
    'timepoint': TIMEPOINT,
    'designed_sequence': designed_sequence,
    'starting_sequence': start_sequence,
    'specificity_score': float(final_simple_score),
    'weighted_score': float(final_score),
    'target_mean': float(result['target_mean']),
    'background_mean': float(result['background_mean']),
    'baseline_specificity': float(baseline_simple_score),
    'baseline_weighted': float(baseline_weighted_score),
    'baseline_target_mean': float(baseline_target_mean),
    'baseline_background_mean': float(baseline_background_mean),
    'num_iterations': num_iterations,
    'n_mutations': n_mutations,
    'seed': SEED,
    'parameters': {
        'max_iterations': MAX_ITERATIONS,
        'lambda_offtarget': LAMBDA_OFFTARGET,
        'similarity_power': SIMILARITY_POWER,
        'sequence_length': SEQUENCE_LENGTH
    }
}

json_path = OUTPUT_DIR / "design_result.json"
with open(json_path, 'w') as f:
    json.dump(results_json, f, indent=2)
print(f"✓ Results JSON saved to: {json_path}")

# Save similarity weights analysis
weights_path = OUTPUT_DIR / "similarity_weights_analysis.json"
with open(weights_path, 'w') as f:
    weights_data = {
        'target_tasks': target_indices,
        'n_offtarget_tasks': len(background_indices),
        'offtarget_weight_stats': {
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

# Save specificity report
specificity_path = OUTPUT_DIR / "specificity_report.json"
final_preds = result['final_predictions']

# Get per-celltype activity
celltype_activity = {}
for idx in range(len(final_preds)):
    if idx in task_to_celltype:
        ct = task_to_celltype[idx]['celltype']
        tp = task_to_celltype[idx]['timepoint']
        key = f"{ct}_{tp}"
        celltype_activity[key] = float(final_preds[idx])

# Sort by activity
sorted_activity = sorted(celltype_activity.items(), key=lambda x: x[1], reverse=True)

specificity_report = {
    'target_celltype': TARGET_CELLTYPE,
    'target_activity': float(result['target_mean']),
    'background_activity': float(result['background_mean']),
    'specificity': float(final_simple_score),
    'top_10_celltypes': dict(sorted_activity[:10]),
    'bottom_10_celltypes': dict(sorted_activity[-10:])
}

with open(specificity_path, 'w') as f:
    json.dump(specificity_report, f, indent=2)
print(f"✓ Specificity report saved to: {specificity_path}")

print()
print("=" * 70)
print("DESIGN COMPLETE!")
print("=" * 70)
print()
print(f"Output directory: {OUTPUT_DIR}")
print()
print("Files generated:")
print("  - optimized_sequence.txt")
print("  - eye_enhancer_similarity_weighted.fasta")
print("  - design_result.json")
print("  - optimization_history.csv")
print("  - similarity_weights_analysis.json")
print("  - specificity_report.json")
print()
print("Next steps:")
print("  1. Run JASPAR motif analysis")
print("  2. Validate eye-specific TFs (PAX6, SOX2, RAX, SIX3, OTX2)")
print("  3. Score naturalness with Polygraph")
print()
sys.stdout.flush()
