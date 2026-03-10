#!/usr/bin/env python3
"""
Design muscle enhancer using zebrafish-specific Decima with genomic context.

This script uses the alternative approach based on colleague's implementation:
- Full genomic sequence (524kb) as biological context
- Zebrafish-specific Decima checkpoint
- Cell type name + timepoint filtering
- Custom ISM with early stopping
- EBFP cargo sequence for experimental validation

Key differences from design_muscle_enhancer.py:
1. Uses genomic background (more realistic)
2. Filters by cell type name (myotome) instead of task index
3. Adds cargo sequence (EBFP) for cloning/validation
4. Custom ISM implementation
5. Specificity metric (target - background)

Based on: /hpc/projects/data.science/yangjoon.kim/step/decima-applications-main/notebooks/9_design/
"""

import sys
from pathlib import Path

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

import numpy as np
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

print("=" * 70)
print("MUSCLE ENHANCER DESIGN - ZEBRAFISH-SPECIFIC APPROACH")
print("=" * 70)
print()

# ============================================================================
# Configuration
# ============================================================================

# Checkpoint directory
# NOTE: Update this path to your actual Decima experiment directory
CHECKPOINT_DIR = "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# Target cell type and timepoint
TARGET_CELLTYPE = "myotome"  # Muscle tissue
TIMEPOINT = "16hpf"          # 16 hours post fertilization

# Genomic location for insertion
# Using chromosome 4 TSS as background (same as colleague's approach)
CHROMOSOME = "4"
TSS_START = 29480218
TSS_OFFSET = 163840  # Where element will be inserted
WINDOW_SIZE = 524288  # 524kb window

# Design parameters
SEQUENCE_LENGTH = 200
SEED = 42
MAX_ITERATIONS = 50
EARLY_STOPPING_PATIENCE = 10

# EBFP cargo sequence for experimental validation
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

# ============================================================================
# Initialize Zebrafish Decima Tools
# ============================================================================

print("Initializing zebrafish-specific Decima tools...")
print("(This may take 60-90 seconds for model loading + genomic sequence)")
print()

tools = ZebrafishDecimaTools(
    checkpoint_dir=CHECKPOINT_DIR,
    genome='GRCz11',  # Zebrafish genome
    tss_location=(CHROMOSOME, TSS_START),
    window_size=WINDOW_SIZE,
    tss_offset=TSS_OFFSET,
    device='cuda'
)

print("✓ Tools initialized")
print()

# ============================================================================
# Create Start Sequence
# ============================================================================

print("Creating start sequence...")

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

# Filter tasks for target and background
target_tasks, background_tasks = tools.filter_celltypes(
    TARGET_CELLTYPE, TIMEPOINT
)

# Calculate baseline specificity
baseline_target_mean = baseline_predictions[target_tasks.index].mean()
baseline_background_mean = baseline_predictions[background_tasks.index].mean()
baseline_specificity = baseline_target_mean - baseline_background_mean

print(f"✓ Baseline activity:")
print(f"  Target ({TARGET_CELLTYPE}): {baseline_target_mean:.4f}")
print(f"  Background (others): {baseline_background_mean:.4f}")
print(f"  Specificity: {baseline_specificity:.4f}")
print()

# ============================================================================
# Run Optimization
# ============================================================================

print("=" * 70)
print("STARTING OPTIMIZATION")
print("=" * 70)
print()

# Output file
output_dir = repo_root / "reports" / "muscle_promoters_decima_zf"
output_dir.mkdir(exist_ok=True, parents=True)
output_csv = output_dir / f"zebrafish_muscle_enhancer_opt_history.csv"

print("This will take approximately 15-30 minutes...")
print(f"(Testing ~600 mutations per iteration, {MAX_ITERATIONS} iterations max)")
print()

result = tools.optimize_sequence(
    start_sequence=start_sequence,
    target_celltype=TARGET_CELLTYPE,
    timepoint=TIMEPOINT,
    cargo_seq=EBFP_seq,
    max_iterations=MAX_ITERATIONS,
    early_stopping_patience=EARLY_STOPPING_PATIENCE,
    min_improvement=0.001,
    verbose=True,
    output_csv=str(output_csv)
)

designed_sequence = result['best_sequence']
final_specificity = result['best_score']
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

print(f"Specificity improvement: {final_specificity - baseline_specificity:.4f}")
print(f"  Baseline:  {baseline_specificity:.4f}")
print(f"  Optimized: {final_specificity:.4f}")
print()

print(f"Target activity ({TARGET_CELLTYPE}):")
print(f"  Baseline:  {baseline_target_mean:.4f}")
print(f"  Optimized: {result['target_mean']:.4f}")
print(f"  Change: {result['target_mean'] - baseline_target_mean:+.4f}")
print()

print(f"Background activity (other celltypes):")
print(f"  Baseline:  {baseline_background_mean:.4f}")
print(f"  Optimized: {result['background_mean']:.4f}")
print(f"  Change: {result['background_mean'] - baseline_background_mean:+.4f}")
print()

# Sequence changes
n_mutations = sum(s != d for s, d in zip(start_sequence, designed_sequence))
similarity = 1 - (n_mutations / len(start_sequence))

print(f"Sequence changes: {n_mutations} / {len(start_sequence)} bp ({n_mutations/len(start_sequence):.1%})")
print()

print("Sequence comparison (first 100 bp):")
print(f"  Start:    {start_sequence[:100]}")
print(f"  Designed: {designed_sequence[:100]}")
print(f"            {''.join(['^' if s != d else ' ' for s, d in zip(start_sequence[:100], designed_sequence[:100])])}")
print()

print(f"Iterations: {num_iterations} / {MAX_ITERATIONS}")
print()

# ============================================================================
# Save Results
# ============================================================================

print("Saving results...")

# Save FASTA
fasta_path = output_dir / "zebrafish_muscle_enhancer_16hpf.fasta"
with open(fasta_path, 'w') as f:
    f.write(f">zebrafish_muscle_enhancer_{TARGET_CELLTYPE}_{TIMEPOINT}\n")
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
results_path = output_dir / "zebrafish_muscle_enhancer_results.txt"
with open(results_path, 'w') as f:
    f.write("ZEBRAFISH MUSCLE ENHANCER DESIGN RESULTS\n")
    f.write("=" * 70 + "\n\n")

    f.write("Approach: Zebrafish-specific Decima with genomic context\n\n")

    f.write(f"Target: {TARGET_CELLTYPE} at {TIMEPOINT}\n")
    f.write(f"Genomic location: chr{CHROMOSOME}:{TSS_START}\n\n")

    f.write(f"Specificity improvement: {final_specificity - baseline_specificity:.4f}\n")
    f.write(f"  Baseline:  {baseline_specificity:.4f}\n")
    f.write(f"  Optimized: {final_specificity:.4f}\n\n")

    f.write(f"Target activity:\n")
    f.write(f"  Baseline:  {baseline_target_mean:.4f}\n")
    f.write(f"  Optimized: {result['target_mean']:.4f}\n\n")

    f.write(f"Background activity:\n")
    f.write(f"  Baseline:  {baseline_background_mean:.4f}\n")
    f.write(f"  Optimized: {result['background_mean']:.4f}\n\n")

    f.write(f"Mutations: {n_mutations} / {len(start_sequence)} bp\n")
    f.write(f"Iterations: {num_iterations}\n\n")

    f.write("Designed element (200 bp):\n")
    f.write(f"{designed_sequence}\n\n")

    f.write(f"Full construct (element + EBFP, {len(designed_sequence) + len(EBFP_seq)} bp):\n")
    f.write(f"{designed_sequence}{EBFP_seq}\n\n")

    f.write("Experimental validation:\n")
    f.write("1. Clone full construct into expression vector\n")
    f.write("2. Inject into zebrafish embryos (1-cell stage)\n")
    f.write("3. Image EBFP fluorescence at 14-19 hpf\n")
    f.write("4. Check for myotome-specific expression\n")

print(f"✓ Results saved to: {results_path}")
print()

print("=" * 70)
print("DESIGN COMPLETE!")
print("=" * 70)
print()
print("Next steps:")
print(f"1. Review designed sequence: {fasta_path}")
print(f"2. Check optimization history: {output_csv}")
print(f"3. See detailed results: {results_path}")
print("4. Clone full construct (element + EBFP) for experimental validation")
print("5. Test in zebrafish embryos at 14-19 hpf")
print()
print("Comparison:")
print("  - For gReLU approach: see design_muscle_enhancer.py")
print("  - For documentation: see ZEBRAFISH_DECIMA_OPTION.md")
