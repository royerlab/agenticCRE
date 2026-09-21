#!/usr/bin/env python3
"""
Regenerate per-round activity trajectories for simple approach with all 9 celltypes.

This ensures fair comparison with similarity-weighted approach.
Adds brain, heart (which were missing from original trajectories).
"""

import sys
from pathlib import Path
import numpy as np
import pandas as pd

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

print("=" * 70)
print("REGENERATING SIMPLE APPROACH TRAJECTORIES (ALL 9 CELLTYPES)")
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
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCTGCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAGCCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGCACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGAACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTTCAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACAATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTGCTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGTCCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
)

# All 9 cell types (same as similarity-weighted)
SELECTED_CELLTYPES = [
    'myotome',
    'adaxial cell',
    'paraxial mesoderm',
    'somite',
    'head mesenchyme',
    'lateral mesoderm',
    'pronephros',
    'brain',              # ADDED
    'heart'               # ADDED
]

print("Configuration:")
print(f"  Checkpoint: {CHECKPOINT_DIR}")
print(f"  Timepoint: {TIMEPOINT}")
print(f"  Selected cell types: {len(SELECTED_CELLTYPES)}")
for ct in SELECTED_CELLTYPES:
    print(f"    - {ct}")
print()
sys.stdout.flush()

# ============================================================================
# Load optimization history
# ============================================================================

data_dir = repo_root / "reports" / "muscle_promoters_decima_zf"
opt_history = pd.read_csv(data_dir / "zebrafish_muscle_enhancer_opt_history.csv")

print(f"✓ Loaded optimization history: {len(opt_history)} rounds")
print()
sys.stdout.flush()

# ============================================================================
# Initialize tools
# ============================================================================

print("Initializing zebrafish Decima tools...")
print("(This may take 60-90 seconds)")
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
# Get task indices for selected cell types
# ============================================================================

print("Mapping cell types to task indices...")

# Use filter_celltypes to get all tasks at this timepoint
target_tasks, background_tasks = tools.filter_celltypes("myotome", TIMEPOINT)
all_tasks = pd.concat([target_tasks, background_tasks])

# Create celltype name to task index mapping
celltype_to_task = {}
for idx, row in all_tasks.iterrows():
    celltype_name = row['zebrafish_anatomy_ontology_class_fine']
    if celltype_name in SELECTED_CELLTYPES:
        celltype_to_task[celltype_name] = idx
        print(f"  ✓ {celltype_name}: task {idx}")

# Check for missing celltypes
for ct in SELECTED_CELLTYPES:
    if ct not in celltype_to_task:
        print(f"  WARNING: Cell type '{ct}' not found at {TIMEPOINT}")

print()
print(f"✓ Mapped {len(celltype_to_task)}/{len(SELECTED_CELLTYPES)} cell types")
print()
sys.stdout.flush()

# ============================================================================
# Predict activities for each round
# ============================================================================

print(f"Predicting activities for {len(opt_history)} rounds...")
print("(This will take ~30-60 minutes)")
print()
sys.stdout.flush()

# Initialize trajectory storage
trajectories = {ct: [] for ct in SELECTED_CELLTYPES}

for round_idx, row in opt_history.iterrows():
    if round_idx % 5 == 0:
        print(f"  Processing round {round_idx + 1}/{len(opt_history)}...")
        sys.stdout.flush()

    sequence = row['sequence']

    # Predict activity
    predictions = tools.predict_activity(sequence, cargo_seq=EBFP_seq)

    # Extract activities for selected cell types
    for ct in SELECTED_CELLTYPES:
        if ct in celltype_to_task:
            task_idx = celltype_to_task[ct]
            activity = predictions[task_idx]
            trajectories[ct].append(activity)
        else:
            trajectories[ct].append(np.nan)

print()
print("✓ Completed all predictions")
print()
sys.stdout.flush()

# ============================================================================
# Save trajectories
# ============================================================================

print("Saving trajectories to CSV...")

# Create DataFrame
df_data = {"round": list(range(1, len(opt_history) + 1))}  # Rounds start at 1

for ct in SELECTED_CELLTYPES:
    # Keep original naming with spaces for consistency
    df_data[ct] = trajectories[ct]

df = pd.DataFrame(df_data)

# Save
output_path = data_dir / "celltype_trajectories_per_round.csv"
df.to_csv(output_path, index=False)

print(f"✓ Saved: {output_path}")
print()
sys.stdout.flush()

# ============================================================================
# Summary
# ============================================================================

print("=" * 70)
print("SUMMARY")
print("=" * 70)
print()

print("Final activities (round 50):")
for ct in SELECTED_CELLTYPES:
    if len(trajectories[ct]) > 0 and not np.isnan(trajectories[ct][-1]):
        start_activity = trajectories[ct][0]
        final_activity = trajectories[ct][-1]
        fold_change = final_activity / start_activity if start_activity > 0 else np.inf
        print(f"  {ct:20s}: {start_activity:6.4f} → {final_activity:6.4f} ({fold_change:6.2f}x)")
    else:
        print(f"  {ct:20s}: N/A")
print()

# Compare target vs off-targets
target_final = trajectories['myotome'][-1]
target_start = trajectories['myotome'][0]

offtarget_celltypes = [ct for ct in SELECTED_CELLTYPES if ct != 'myotome']
offtarget_start = np.mean([trajectories[ct][0] for ct in offtarget_celltypes if not np.isnan(trajectories[ct][0])])
offtarget_final = np.mean([trajectories[ct][-1] for ct in offtarget_celltypes if not np.isnan(trajectories[ct][-1])])

print("Target vs Off-target:")
print(f"  Target (myotome):    {target_start:.4f} → {target_final:.4f}")
print(f"  Off-target (mean):   {offtarget_start:.4f} → {offtarget_final:.4f}")
print(f"  Specificity:         {target_start - offtarget_start:.4f} → {target_final - offtarget_final:.4f}")
print()

print("✓ Done! Ready for plotting.")
print()
