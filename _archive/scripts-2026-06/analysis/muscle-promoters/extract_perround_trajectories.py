#!/usr/bin/env python3
"""
Extract per-round activity trajectories for selected cell types.

This script predicts activity for specific cell types across all 50 optimization rounds
to create trajectory plots similar to Panel D (target vs background over time).
"""

import sys
from pathlib import Path
import numpy as np
import pandas as pd
from tqdm import tqdm

# Add src to path
repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

print("=" * 70)
print("EXTRACTING PER-ROUND CELL TYPE TRAJECTORIES")
print("=" * 70)
print()

# ============================================================================
# Configuration
# ============================================================================

CHECKPOINT_DIR = "/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
TIMEPOINT = "16hpf"
CHROMOSOME = "4"
TSS_START = 29480218
TSS_OFFSET = 163840
WINDOW_SIZE = 524288

# EBFP cargo
EBFP_seq = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCTGCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAGCCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGCACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGAACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAAGTTCAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACAATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTGCTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGTCCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
)

# Selected cell types
SELECTED_CELLTYPES = [
    'myotome',                 # Target
    'adaxial cell',            # Top 1
    'paraxial mesoderm',       # Top 2
    'somite',                  # Top 3
    'head mesenchyme',         # Bottom 1
    'lateral mesoderm',        # Bottom 2
    'pronephros'               # Bottom 3
]

print("Configuration:")
print(f"  Checkpoint: {CHECKPOINT_DIR}")
print(f"  Timepoint: {TIMEPOINT}")
print(f"  Selected cell types: {len(SELECTED_CELLTYPES)}")
for ct in SELECTED_CELLTYPES:
    print(f"    - {ct}")
print()

# ============================================================================
# Load optimization history
# ============================================================================

data_dir = Path(__file__).parent
opt_history = pd.read_csv(data_dir / "zebrafish_muscle_enhancer_opt_history.csv")

print(f"Loaded optimization history: {len(opt_history)} rounds")
print()

# ============================================================================
# Initialize tools
# ============================================================================

print("Initializing zebrafish Decima tools...")
print("(This may take 60-90 seconds)")
print()

tools = ZebrafishDecimaTools(
    checkpoint_dir=CHECKPOINT_DIR,
    genome='GRCz11',
    tss_location=(CHROMOSOME, TSS_START),
    window_size=WINDOW_SIZE,
    tss_offset=TSS_OFFSET,
    device='cuda'
)

# Load model and task dataframe
tools._load_model()
print()

# ============================================================================
# Get task indices for selected cell types
# ============================================================================

print("Mapping cell types to task indices...")

task_df = tools.task_df
task_df_16hpf = task_df[task_df['timepoint'] == TIMEPOINT].copy()

celltype_indices = {}
for celltype in SELECTED_CELLTYPES:
    mask = task_df_16hpf['zebrafish_anatomy_ontology_class_fine'] == celltype
    indices = task_df_16hpf[mask].index.values
    if len(indices) == 0:
        print(f"  WARNING: No tasks found for '{celltype}' at {TIMEPOINT}")
    else:
        celltype_indices[celltype] = indices
        print(f"  {celltype:30s}: {len(indices)} tasks")

print()

# ============================================================================
# Predict activities for each round
# ============================================================================

print("=" * 70)
print("PREDICTING ACTIVITIES FOR ALL ROUNDS")
print("=" * 70)
print()
print(f"This will take approximately {len(opt_history) * 1.5 / 60:.1f} minutes...")
print(f"({len(opt_history)} sequences × {len(celltype_indices)} cell types)")
print()

results = []

for idx, row in tqdm(opt_history.iterrows(), total=len(opt_history), desc="Processing rounds"):
    round_num = row['round']
    sequence = row['sequence']

    # Predict activity for this sequence
    predictions = tools.predict_activity(
        element_sequence=sequence,
        cargo_seq=EBFP_seq
    )

    # Extract activities for selected cell types
    round_result = {'round': round_num}

    for celltype, indices in celltype_indices.items():
        # Average activity across all tasks for this cell type
        activity = predictions[indices].mean()
        round_result[celltype] = activity

    results.append(round_result)

# ============================================================================
# Create DataFrame and save
# ============================================================================

print()
print("Creating trajectory DataFrame...")

trajectory_df = pd.DataFrame(results)

# Reorder columns: round, then target, then others sorted by final activity
celltype_order = ['round', 'myotome', 'adaxial cell', 'paraxial mesoderm',
                  'somite', 'head mesenchyme', 'lateral mesoderm', 'pronephros']
trajectory_df = trajectory_df[celltype_order]

output_csv = data_dir / "celltype_trajectories_per_round.csv"
trajectory_df.to_csv(output_csv, index=False)

print(f"✓ Saved trajectories: {output_csv}")
print()

# ============================================================================
# Summary statistics
# ============================================================================

print("=" * 70)
print("TRAJECTORY SUMMARY")
print("=" * 70)
print()

for celltype in SELECTED_CELLTYPES:
    if celltype not in trajectory_df.columns:
        continue

    start_val = trajectory_df[celltype].iloc[0]
    final_val = trajectory_df[celltype].iloc[-1]
    fold_change = final_val / (start_val + 1e-8)
    change = final_val - start_val

    is_target = celltype == 'myotome'
    marker = "★ TARGET" if is_target else ""

    print(f"{celltype:30s} {marker}")
    print(f"  Start:  {start_val:.4f}")
    print(f"  Final:  {final_val:.4f}")
    print(f"  Change: {change:+.4f} ({fold_change:.1f}x)")
    print()

# Calculate specificity gaps
print("Specificity gaps (Target - Other):")
print()

target_trajectory = trajectory_df['myotome'].values
for celltype in SELECTED_CELLTYPES:
    if celltype == 'myotome' or celltype not in trajectory_df.columns:
        continue

    other_trajectory = trajectory_df[celltype].values
    start_gap = target_trajectory[0] - other_trajectory[0]
    final_gap = target_trajectory[-1] - other_trajectory[-1]
    gap_improvement = final_gap / (start_gap + 1e-8) if abs(start_gap) > 1e-8 else float('inf')

    print(f"  Target - {celltype:25s}")
    print(f"    Start gap:  {start_gap:+.4f}")
    print(f"    Final gap:  {final_gap:+.4f}")
    print(f"    Improvement: {gap_improvement:.1f}x")
    print()

print("=" * 70)
print("EXTRACTION COMPLETE")
print("=" * 70)
print()
print(f"Generated: {output_csv.name}")
print()
print("Run visualize_perround_trajectories.py to create plots")
