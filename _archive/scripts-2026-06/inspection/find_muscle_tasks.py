#!/usr/bin/env python3
"""
Find muscle-related tasks in the 14-19 hpf time window.
"""

import anndata as ad
import pandas as pd

# Load the h5ad file
h5ad_path = "/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0/data_out_decima_pretrained_decima-human_rep0_lr3e-05_seed42_20250619_Human_Decima_0.h5ad"

print("Loading Decima data...")
adata = ad.read_h5ad(h5ad_path)

print(f"✓ Loaded: {adata.shape[0]} tasks")
print()

# The observations are the 304 tasks
obs_df = adata.obs.reset_index()
print("Observations columns:", list(obs_df.columns))
print()

# Extract timepoints
print("Available timepoints:")
timepoints = obs_df['timepoint'].unique()
print(sorted(timepoints))
print()

# Filter for 14-19 hpf range
time_mask = obs_df['timepoint'].isin(['14hpf', '16hpf', '18hpf'])
time_filtered = obs_df[time_mask]

print(f"Tasks in 14-19 hpf window: {len(time_filtered)}")
print()

# Search for muscle-related terms
print("=" * 70)
print("SEARCHING FOR MUSCLE-RELATED TASKS")
print("=" * 70)
print()

muscle_terms = ['muscle', 'myotome', 'myoblast', 'myocyte', 'somite', 'myofiber']

# Search in all columns
muscle_tasks = pd.DataFrame()
for col in obs_df.columns:
    if obs_df[col].dtype == 'object':
        for term in muscle_terms:
            mask = obs_df[col].astype(str).str.contains(term, case=False, na=False)
            if mask.any():
                print(f"Found '{term}' in column '{col}':")
                matches = obs_df[mask]
                muscle_tasks = pd.concat([muscle_tasks, matches]).drop_duplicates()
                print(f"  {len(matches)} matches")

print()
print(f"Total unique muscle-related tasks: {len(muscle_tasks)}")
print()

# Define display columns
display_cols = ['index', 'timepoint', 'zebrafish_anatomy_ontology_class_fine', 'tissue', 'organ']
display_cols = [col for col in display_cols if col in obs_df.columns]

# Show muscle tasks with their indices
if len(muscle_tasks) > 0:
    print("=" * 70)
    print("MUSCLE-RELATED TASKS")
    print("=" * 70)
    print()

    # Sort by timepoint
    muscle_tasks_sorted = muscle_tasks.sort_values('timepoint')

    print(muscle_tasks_sorted[display_cols].to_string(index=True))
    print()

    # Filter for 14-19 hpf
    muscle_14_19 = muscle_tasks_sorted[muscle_tasks_sorted['timepoint'].isin(['14hpf', '16hpf', '18hpf'])]

    print("=" * 70)
    print("MUSCLE TASKS IN 14-19 HPF WINDOW")
    print("=" * 70)
    print()

    if len(muscle_14_19) > 0:
        print(f"Found {len(muscle_14_19)} muscle tasks in 14-19 hpf:")
        print()
        print(muscle_14_19[display_cols].to_string(index=True))
        print()

        # Create task mapping for design
        print("=" * 70)
        print("TASK INDICES FOR DESIGN SCRIPT")
        print("=" * 70)
        print()

        print("Target tasks (muscle at 14-19 hpf):")
        target_indices = muscle_14_19.index.tolist()
        print(f"  Indices: {target_indices}")
        print()

        # For off-targets, get non-muscle tasks in same time window
        offtarget_14_19 = obs_df[
            obs_df['timepoint'].isin(['14hpf', '16hpf', '18hpf']) &
            ~obs_df.index.isin(muscle_14_19.index)
        ]

        print(f"Off-target tasks (non-muscle at 14-19 hpf): {len(offtarget_14_19)}")
        print("  Sample off-targets:")
        print(offtarget_14_19[display_cols].head(10).to_string(index=True))
        print()

        # Create Python dict for easy copying
        print("=" * 70)
        print("COPY THIS FOR YOUR DESIGN SCRIPT")
        print("=" * 70)
        print()
        print("# Target: Muscle cells at 14-19 hpf")
        print(f"target_task_indices = {target_indices}")
        print()
        print("# Off-targets: Other cell types at 14-19 hpf (select a few)")
        offtarget_sample = offtarget_14_19.index.tolist()[:10]
        print(f"offtarget_task_indices = {offtarget_sample}")
        print()

        # Save detailed mapping
        output_path = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/data/muscle_14_19hpf_task_mapping.csv"
        muscle_14_19.to_csv(output_path)
        print(f"✓ Detailed mapping saved to: {output_path}")

    else:
        print("No muscle tasks found in 14-19 hpf window.")
        print("Available muscle timepoints:")
        print(muscle_tasks_sorted['timepoint'].value_counts())

else:
    print("No muscle-related tasks found. Trying broader search...")
    print()

    # Show all tasks in 14-19 hpf window
    print("All tasks in 14-19 hpf window:")
    print(time_filtered[display_cols].to_string(index=True))

# Also save all observations for reference
output_all = "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/data/decima_all_tasks.csv"
obs_df.to_csv(output_all)
print(f"✓ All tasks saved to: {output_all}")
