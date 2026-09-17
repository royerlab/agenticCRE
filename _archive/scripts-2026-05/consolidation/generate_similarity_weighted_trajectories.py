#!/usr/bin/env python3
"""
Generate per-celltype activity trajectories for similarity-weighted optimization.

This script reconstructs the sequence at each optimization iteration by parsing
the log file and applying mutations sequentially, then runs Decima predictions
to get per-celltype activities across all rounds.

Input:
  - Log file with mutations: reports/muscle_design_similarity_weighted_25203733.log
  - Start sequence: reports/muscle_promoters_similarity_weighted/*.fasta

Output:
  - Trajectory CSV: reports/muscle_promoters_similarity_weighted/celltype_trajectories_per_round.csv
"""

import sys
import re
from pathlib import Path

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

import pandas as pd
import numpy as np
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

print("=" * 70)
print("GENERATING SIMILARITY-WEIGHTED ACTIVITY TRAJECTORIES")
print("=" * 70)
print()

# ============================================================================
# Configuration
# ============================================================================

# Checkpoint directory (same as design script)
CHECKPOINT_DIR = "/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"

# Genomic location (same as design script)
CHROMOSOME = "4"
TSS_START = 29480218
TSS_OFFSET = 163840
WINDOW_SIZE = 524288

# Target cell type and timepoint
TARGET_CELLTYPE = "myotome"
TIMEPOINT = "16hpf"

# EBFP cargo sequence
EBFP_seq = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCTGCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAGCCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGCACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGAACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTTCAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACAATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTGCTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGTCCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
)

# File paths
log_file = repo_root / "reports" / "muscle_design_similarity_weighted_25203733.log"
fasta_file = repo_root / "reports" / "muscle_promoters_similarity_weighted" / "muscle_enhancer_similarity_weighted.fasta"
output_dir = repo_root / "reports" / "muscle_promoters_similarity_weighted"
output_csv = output_dir / "celltype_trajectories_per_round.csv"

# Celltypes to track (matching simple approach)
CELLTYPES_TO_TRACK = [
    "myotome",
    "adaxial cell",
    "paraxial mesoderm",
    "somite",
    "head mesenchyme",
    "lateral mesoderm",
    "pronephros",
    "brain",
    "heart"
]

print("Configuration:")
print(f"  Checkpoint: {CHECKPOINT_DIR}")
print(f"  Log file: {log_file}")
print(f"  FASTA file: {fasta_file}")
print(f"  Output CSV: {output_csv}")
print()
sys.stdout.flush()

# ============================================================================
# Load Start Sequence
# ============================================================================

print("Loading start sequence from FASTA...")

def load_fasta(fasta_path):
    """Load sequence from FASTA file."""
    with open(fasta_path) as f:
        lines = f.readlines()

    # Find start_sequence entry
    start_seq = None
    in_start = False
    for line in lines:
        line = line.strip()
        if line.startswith(">start_sequence"):
            in_start = True
            continue
        if in_start:
            if line.startswith(">"):
                break
            if not line.startswith("#"):
                start_seq = line
                break

    return start_seq

start_sequence = load_fasta(fasta_file)
print(f"✓ Loaded start sequence: {len(start_sequence)} bp")
print(f"  First 60 bp: {start_sequence[:60]}")
print()
sys.stdout.flush()

# ============================================================================
# Parse Log File to Extract Mutations
# ============================================================================

print("Parsing log file to extract mutations...")

def parse_mutations_from_log(log_path):
    """
    Parse mutations from optimization log.

    Returns:
        List of (iteration, mutation_str) tuples
        e.g., [(1, "T164A"), (2, "T93C"), ...]
    """
    mutations = []

    with open(log_path) as f:
        for line in f:
            # Look for lines like "Iteration 1/50"
            iter_match = re.search(r"Iteration (\d+)/\d+", line)
            if iter_match:
                current_iter = int(iter_match.group(1))
                continue

            # Look for lines like "    Mutation: T164A"
            mut_match = re.search(r"Mutation:\s+([ATCG])(\d+)([ATCG])", line)
            if mut_match:
                from_nuc = mut_match.group(1)
                position = int(mut_match.group(2))
                to_nuc = mut_match.group(3)
                mutation_str = f"{from_nuc}{position}{to_nuc}"
                mutations.append((current_iter, mutation_str))

    return mutations

mutations = parse_mutations_from_log(log_file)
print(f"✓ Found {len(mutations)} mutations across {len(mutations)} iterations")
print(f"  First 5 mutations: {[m[1] for m in mutations[:5]]}")
print()
sys.stdout.flush()

# ============================================================================
# Reconstruct Sequences at Each Iteration
# ============================================================================

print("Reconstructing sequences at each iteration...")

def apply_mutation(sequence, mutation_str):
    """
    Apply a mutation to a sequence.

    Args:
        sequence: DNA sequence string
        mutation_str: Mutation in format "T164A" (from_nuc + position + to_nuc)

    Returns:
        Modified sequence
    """
    match = re.match(r"([ATCG])(\d+)([ATCG])", mutation_str)
    if not match:
        raise ValueError(f"Invalid mutation format: {mutation_str}")

    from_nuc = match.group(1)
    position = int(match.group(2))
    to_nuc = match.group(3)

    # Verify the current nucleotide matches
    if sequence[position] != from_nuc:
        print(f"  WARNING: Expected {from_nuc} at position {position}, found {sequence[position]}")

    # Apply mutation
    mutated = sequence[:position] + to_nuc + sequence[position+1:]
    return mutated

# Build sequence history
sequences = [start_sequence]  # Round 0
current_seq = start_sequence

for iteration, mutation_str in mutations:
    current_seq = apply_mutation(current_seq, mutation_str)
    sequences.append(current_seq)

print(f"✓ Reconstructed {len(sequences)} sequences (rounds 0-{len(sequences)-1})")
print()
sys.stdout.flush()

# ============================================================================
# Initialize Decima Tools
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
# Get Celltype Mapping
# ============================================================================

print("Getting celltype-to-task mapping...")

# Filter tasks by timepoint
target_tasks, background_tasks = tools.filter_celltypes(TARGET_CELLTYPE, TIMEPOINT)

# Get all tasks at this timepoint
all_tasks = pd.concat([target_tasks, background_tasks])

# Create celltype name to task index mapping
celltype_to_task = {}
for idx, row in all_tasks.iterrows():
    celltype_name = row['zebrafish_anatomy_ontology_class_fine']
    celltype_to_task[celltype_name] = idx

print(f"✓ Found {len(celltype_to_task)} celltypes at {TIMEPOINT}")
print()
sys.stdout.flush()

# ============================================================================
# Predict Activities Across All Rounds
# ============================================================================

print(f"Predicting activities for {len(sequences)} rounds...")
print("(This will take ~30-60 minutes)")
print()
sys.stdout.flush()

# Dictionary to store trajectories: {celltype: [activities across rounds]}
trajectories = {ct: [] for ct in CELLTYPES_TO_TRACK}

for round_num, seq in enumerate(sequences):
    if round_num % 5 == 0:
        print(f"  Processing round {round_num}/{len(sequences)-1}...")
        sys.stdout.flush()

    # Predict activity for this sequence
    predictions = tools.predict_activity(seq, cargo_seq=EBFP_seq)

    # Extract activities for tracked celltypes
    for celltype in CELLTYPES_TO_TRACK:
        if celltype in celltype_to_task:
            task_idx = celltype_to_task[celltype]
            activity = predictions[task_idx]
            trajectories[celltype].append(activity)
        else:
            # Celltype not found in this timepoint
            trajectories[celltype].append(np.nan)

print()
print("✓ Completed all predictions")
print()
sys.stdout.flush()

# ============================================================================
# Save Trajectories to CSV
# ============================================================================

print("Saving trajectories to CSV...")

# Create DataFrame
df_data = {"round": list(range(len(sequences)))}
for celltype in CELLTYPES_TO_TRACK:
    # Replace spaces with underscores for column names
    col_name = celltype.replace(" ", "_")
    df_data[col_name] = trajectories[celltype]

df = pd.DataFrame(df_data)

# Save to CSV
output_csv.parent.mkdir(exist_ok=True, parents=True)
df.to_csv(output_csv, index=False)

print(f"✓ Saved trajectories to: {output_csv}")
print()
sys.stdout.flush()

# ============================================================================
# Summary Statistics
# ============================================================================

print("=" * 70)
print("SUMMARY")
print("=" * 70)
print()

print("Final activities (round 50):")
for celltype in CELLTYPES_TO_TRACK:
    final_activity = trajectories[celltype][-1]
    start_activity = trajectories[celltype][0]
    fold_change = final_activity / start_activity if start_activity > 0 else np.inf
    print(f"  {celltype:20s}: {start_activity:6.4f} → {final_activity:6.4f} ({fold_change:6.2f}x)")
print()

print("Target vs Off-target comparison:")
target_final = trajectories["myotome"][-1]
target_start = trajectories["myotome"][0]
print(f"  Target (myotome):           {target_start:.4f} → {target_final:.4f}")

# Calculate mean off-target activity
offtarget_celltypes = [ct for ct in CELLTYPES_TO_TRACK if ct != "myotome"]
offtarget_start = np.mean([trajectories[ct][0] for ct in offtarget_celltypes])
offtarget_final = np.mean([trajectories[ct][-1] for ct in offtarget_celltypes])
print(f"  Off-target (mean):          {offtarget_start:.4f} → {offtarget_final:.4f}")
print(f"  Specificity (target - off): {target_start - offtarget_start:.4f} → {target_final - offtarget_final:.4f}")
print()

print("✓ Done! Ready for plotting.")
print()
