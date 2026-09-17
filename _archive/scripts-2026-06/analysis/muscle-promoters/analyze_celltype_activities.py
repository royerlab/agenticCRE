#!/usr/bin/env python3
"""
Extract and analyze per-cell-type activities from muscle enhancer optimization.

This script:
1. Loads the optimized sequence from the optimization history
2. Predicts activity across ALL individual cell types (not just aggregates)
3. Saves detailed per-cell-type data
4. Creates visualizations showing:
   - Per-cell-type activity profiles
   - Leakiness assessment (off-target expression)
   - Comparison of muscle-related vs other cell types
   - Enhanced specificity gap visualization
"""

import sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# Add src to path
repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# Set style
sns.set_style("whitegrid")
plt.rcParams['figure.dpi'] = 300
plt.rcParams['font.size'] = 9

# ============================================================================
# Configuration
# ============================================================================

CHECKPOINT_DIR = "/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
TARGET_CELLTYPE = "myotome"
TIMEPOINT = "16hpf"
CHROMOSOME = "4"
TSS_START = 29480218
TSS_OFFSET = 163840
WINDOW_SIZE = 524288

# EBFP cargo
EBFP_seq = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCTGCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAGCCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGCACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGAACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAAGTTCAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACAATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTGCTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGTCCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG'
)

print("=" * 70)
print("PER-CELL-TYPE ACTIVITY ANALYSIS")
print("=" * 70)
print()

# ============================================================================
# Load optimization history
# ============================================================================

data_dir = Path(__file__).parent
opt_history = pd.read_csv(data_dir / "zebrafish_muscle_enhancer_opt_history.csv")

start_sequence = opt_history.iloc[0]['sequence']
final_sequence = opt_history.iloc[-1]['sequence']

print(f"Loaded optimization history: {len(opt_history)} rounds")
print(f"Start sequence: {start_sequence[:60]}...")
print(f"Final sequence: {final_sequence[:60]}...")
print()

# ============================================================================
# Initialize tools and load model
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

print()

# ============================================================================
# Predict activities for ALL cell types
# ============================================================================

print("Predicting activities across all cell types...")
print()

# Predict for start sequence
print("  1/2: Start sequence...")
start_predictions = tools.predict_activity(
    element_sequence=start_sequence,
    cargo_seq=EBFP_seq
)

# Predict for final sequence
print("  2/2: Final sequence...")
final_predictions = tools.predict_activity(
    element_sequence=final_sequence,
    cargo_seq=EBFP_seq
)

print(f"✓ Predictions complete")
print(f"  Tasks: {len(start_predictions)}")
print()

# ============================================================================
# Create detailed per-cell-type DataFrame
# ============================================================================

print("Creating per-cell-type activity DataFrame...")

# Get task metadata
task_df = tools.task_df.copy()

# Add predictions
task_df['start_activity'] = start_predictions
task_df['final_activity'] = final_predictions
task_df['activity_change'] = final_predictions - start_predictions
task_df['fold_change'] = final_predictions / (start_predictions + 1e-8)

# Add target flag
task_df['is_target'] = (
    (task_df['zebrafish_anatomy_ontology_class_fine'] == TARGET_CELLTYPE) &
    (task_df['timepoint'] == TIMEPOINT)
)

# Filter for 16hpf only (for cleaner visualization)
task_df_16hpf = task_df[task_df['timepoint'] == TIMEPOINT].copy()

print(f"✓ Created activity DataFrame")
print(f"  Total tasks: {len(task_df)}")
print(f"  Tasks at {TIMEPOINT}: {len(task_df_16hpf)}")
print(f"  Target tasks: {task_df['is_target'].sum()}")
print()

# ============================================================================
# Save detailed results
# ============================================================================

print("Saving detailed per-cell-type activities...")

# Save all timepoints
output_all = data_dir / "celltype_activities_all_timepoints.csv"
task_df.to_csv(output_all, index=False)
print(f"✓ Saved all timepoints: {output_all}")

# Save 16hpf only
output_16hpf = data_dir / "celltype_activities_16hpf.csv"
task_df_16hpf.to_csv(output_16hpf, index=False)
print(f"✓ Saved 16hpf only: {output_16hpf}")
print()

# ============================================================================
# Summary statistics
# ============================================================================

print("=" * 70)
print("SUMMARY STATISTICS")
print("=" * 70)
print()

# Target cell type
target_mask = task_df_16hpf['is_target']
print(f"Target ({TARGET_CELLTYPE} at {TIMEPOINT}):")
print(f"  Start activity: {task_df_16hpf.loc[target_mask, 'start_activity'].mean():.4f}")
print(f"  Final activity: {task_df_16hpf.loc[target_mask, 'final_activity'].mean():.4f}")
print(f"  Fold change: {task_df_16hpf.loc[target_mask, 'fold_change'].mean():.1f}x")
print()

# Background (non-target at 16hpf)
bg_mask = ~target_mask
print(f"Background (non-{TARGET_CELLTYPE} at {TIMEPOINT}):")
print(f"  Start activity: {task_df_16hpf.loc[bg_mask, 'start_activity'].mean():.4f}")
print(f"  Final activity: {task_df_16hpf.loc[bg_mask, 'final_activity'].mean():.4f}")
print(f"  Fold change: {task_df_16hpf.loc[bg_mask, 'fold_change'].mean():.1f}x")
print()

# Specificity
start_spec = task_df_16hpf.loc[target_mask, 'start_activity'].mean() - task_df_16hpf.loc[bg_mask, 'start_activity'].mean()
final_spec = task_df_16hpf.loc[target_mask, 'final_activity'].mean() - task_df_16hpf.loc[bg_mask, 'final_activity'].mean()
print(f"Specificity (target - background):")
print(f"  Start: {start_spec:.4f}")
print(f"  Final: {final_spec:.4f}")
print(f"  Improvement: {final_spec - start_spec:.4f} ({final_spec/start_spec:.1f}x)")
print()

# Top leaky cell types (highest final activity among non-target)
print("Top 10 'leaky' cell types (highest off-target expression):")
leaky_celltypes = (
    task_df_16hpf[~target_mask]
    .groupby('zebrafish_anatomy_ontology_class_fine')['final_activity']
    .mean()
    .sort_values(ascending=False)
    .head(10)
)
for celltype, activity in leaky_celltypes.items():
    print(f"  {celltype:40s}: {activity:.4f}")
print()

# Muscle-related cell types (if any besides myotome)
muscle_keywords = ['muscle', 'myotome', 'somite', 'myofiber']
muscle_related = task_df_16hpf[
    task_df_16hpf['zebrafish_anatomy_ontology_class_fine'].str.contains('|'.join(muscle_keywords), case=False, na=False) &
    ~target_mask
]
if len(muscle_related) > 0:
    print("Muscle-related cell types (non-target):")
    for celltype in muscle_related['zebrafish_anatomy_ontology_class_fine'].unique():
        ct_activity = muscle_related[muscle_related['zebrafish_anatomy_ontology_class_fine'] == celltype]['final_activity'].mean()
        print(f"  {celltype:40s}: {ct_activity:.4f}")
    print()

print("=" * 70)
print("ANALYSIS COMPLETE")
print("=" * 70)
print()
print("Generated files:")
print(f"  - {output_all.name}")
print(f"  - {output_16hpf.name}")
print()
print("Run visualize_celltype_activities.py to create plots")
