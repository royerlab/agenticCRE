#!/usr/bin/env python3
"""
Inspect Decima model to understand task structure.

This script loads the Decima output data and prints information about:
1. What the 304 tasks represent (cell types, time points, etc.)
2. How to map "muscle @ 14-19 hpf" to task indices
3. Task names and metadata
"""

import sys
from pathlib import Path

# Try to load h5ad file to see task metadata
try:
    import anndata as ad
    import pandas as pd

    print("=" * 70)
    print("INSPECTING DECIMA MODEL TASKS")
    print("=" * 70)
    print()

    # Load the h5ad file
    h5ad_path = "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0/data_out_decima_pretrained_decima-human_rep0_lr3e-05_seed42_20250619_Human_Decima_0.h5ad"

    print(f"Loading: {h5ad_path}")
    adata = ad.read_h5ad(h5ad_path)

    print(f"✓ Loaded successfully")
    print()

    # Print basic info
    print(f"Shape: {adata.shape}")
    print(f"  Observations (rows): {adata.n_obs}")
    print(f"  Variables (columns): {adata.n_vars}")
    print()

    # Check var (variables/tasks)
    print("Variables (tasks) metadata:")
    print(f"  Number of tasks: {len(adata.var)}")
    if len(adata.var.columns) > 0:
        print(f"  Metadata columns: {list(adata.var.columns)}")
        print()
        print("First 10 tasks:")
        print(adata.var.head(10))
        print()

        # Save full task list
        output_path = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/data/decima_task_mapping.csv")
        output_path.parent.mkdir(exist_ok=True, parents=True)
        adata.var.to_csv(output_path)
        print(f"✓ Full task list saved to: {output_path}")
        print()

        # Try to find muscle tasks
        var_df = adata.var.reset_index()
        print("Searching for 'muscle' tasks...")

        # Check index
        if 'index' in var_df.columns:
            muscle_mask = var_df['index'].str.contains('muscle', case=False, na=False)
            muscle_tasks = var_df[muscle_mask]
            if len(muscle_tasks) > 0:
                print(f"Found {len(muscle_tasks)} muscle-related tasks:")
                print(muscle_tasks)
                print()

        # Check all columns for muscle
        for col in var_df.columns:
            if var_df[col].dtype == 'object':
                muscle_mask = var_df[col].astype(str).str.contains('muscle', case=False, na=False)
                if muscle_mask.any():
                    print(f"Found muscle references in column '{col}':")
                    print(var_df[muscle_mask][[col] + ['index'] if 'index' in var_df.columns else [col]])
                    print()

        # Check for time point information
        print("Searching for temporal information (hpf, hours, time)...")
        for col in var_df.columns:
            if var_df[col].dtype == 'object':
                time_mask = var_df[col].astype(str).str.contains('hpf|hour|time|14|15|16|17|18|19', case=False, na=False)
                if time_mask.any():
                    print(f"Found time references in column '{col}':")
                    print(var_df[time_mask][[col] + ['index'] if 'index' in var_df.columns else [col]].head(20))
                    print()

    # Check obs (observations)
    print()
    print("Observations metadata:")
    if len(adata.obs.columns) > 0:
        print(f"  Metadata columns: {list(adata.obs.columns)}")
        print()
        print("First 10 observations:")
        print(adata.obs.head(10))

    # Check uns (unstructured metadata)
    print()
    print("Unstructured metadata (uns):")
    print(f"  Keys: {list(adata.uns.keys())}")
    for key in adata.uns.keys():
        print(f"  {key}: {type(adata.uns[key])}")
        if isinstance(adata.uns[key], (str, int, float, bool)):
            print(f"    Value: {adata.uns[key]}")
        elif isinstance(adata.uns[key], (list, tuple)) and len(adata.uns[key]) < 20:
            print(f"    Value: {adata.uns[key]}")

except ImportError:
    print("ERROR: anndata package not installed")
    print("Install with: pip install anndata")
    sys.exit(1)
except FileNotFoundError:
    print("ERROR: h5ad file not found")
    print("The Decima output file may be in a different location")
    sys.exit(1)
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print()
print("=" * 70)
print("SUMMARY")
print("=" * 70)
print()
print("Next steps:")
print("1. Review the saved task mapping CSV")
print("2. Identify which task indices correspond to:")
print("   - Muscle cell type")
print("   - 14-19 hpf time window")
print("3. Use these indices in your design script")
print()
print("If task names are not clear, contact Mathias Voges for documentation.")
