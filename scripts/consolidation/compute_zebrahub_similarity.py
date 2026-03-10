#!/usr/bin/env python3
"""
Compute Celltype Similarity from Zebrahub Data

This script:
1. Loads Zebrahub RNA-seq data (TDR118)
2. Computes celltype+timepoint profiles matching Decima's 304 tasks
3. Computes pairwise similarity matrices (Pearson correlation)
4. Saves similarity matrices for use in loss functions

Output:
    data/similarities/expression_pearson.csv - Primary similarity matrix
    data/similarities/celltype_profiles.csv - Celltype profiles (for inspection)
    data/similarities/similarity_metadata.json - Metadata and validation results
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Add src to path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root / "src"))

from agenticcre.data.atlas_loader import load_atlas
from agenticcre.data.profile_computer import compute_expression_profiles
from agenticcre.similarity.similarity_computer import (
    CellTypeSimilarityComputer,
    save_similarity_matrix,
)

print("=" * 70)
print("CELLTYPE SIMILARITY COMPUTATION FROM ZEBRAHUB DATA")
print("=" * 70)
print()

# ==============================================================================
# Configuration
# ==============================================================================

# Paths
DATA_DIR = project_root / "data"
SIMILARITIES_DIR = DATA_DIR / "similarities"
FIGURES_DIR = project_root / "reports" / "figures"

# Create directories
SIMILARITIES_DIR.mkdir(parents=True, exist_ok=True)
FIGURES_DIR.mkdir(parents=True, exist_ok=True)

# Zebrahub data path
ZEBRAHUB_RNA_PATH = Path(
    "/hpc/projects/data.science/yangjoon.kim/zebrahub_multiome/"
    "data/annotated_data/TDR118/TDR118_processed_RNA.h5ad"
)

# Decima task metadata
DECIMA_TASKS_PATH = DATA_DIR / "decima_all_tasks.csv"

print(f"Project root: {project_root}")
print(f"Zebrahub RNA: {ZEBRAHUB_RNA_PATH}")
print(f"Decima tasks: {DECIMA_TASKS_PATH}")
print(f"Output dir: {SIMILARITIES_DIR}")
print()

# ==============================================================================
# Step 1: Load Zebrahub Data
# ==============================================================================

print("Step 1: Loading Zebrahub RNA data...")
print("-" * 70)

try:
    adata = load_atlas(ZEBRAHUB_RNA_PATH, backed=False)
    print(f"✓ Loaded {adata.n_obs} cells × {adata.n_vars} genes")
    print()

    # Check metadata columns
    print("Available metadata columns:")
    print(f"  {list(adata.obs.columns)}")
    print()

except Exception as e:
    print(f"✗ Failed to load Zebrahub data: {e}")
    sys.exit(1)

# ==============================================================================
# Step 2: Load Decima Task Metadata
# ==============================================================================

print("Step 2: Loading Decima task metadata...")
print("-" * 70)

try:
    decima_tasks = pd.read_csv(DECIMA_TASKS_PATH)
    print(f"✓ Loaded {len(decima_tasks)} Decima tasks")
    print()

    # Show task structure
    print("Task metadata columns:")
    print(f"  {list(decima_tasks.columns)}")
    print()

    # Show sample tasks
    print("Sample tasks:")
    print(decima_tasks[['index', 'timepoint', 'zebrafish_anatomy_ontology_class_fine', 'n_cells']].head(10))
    print()

except Exception as e:
    print(f"✗ Failed to load Decima tasks: {e}")
    sys.exit(1)

# ==============================================================================
# Step 3: Map Zebrahub to Decima Tasks
# ==============================================================================

print("Step 3: Mapping Zebrahub celltypes to Decima tasks...")
print("-" * 70)

# Decima uses: (celltype_name, timepoint) combinations
# Zebrahub should have similar annotations

# Check if Zebrahub has timepoint and celltype columns
# Common column names: 'timepoint', 'stage', 'celltype', 'cell_type', 'cluster'

# Try to identify relevant columns
celltype_col = None
timepoint_col = None

# Check for celltype column
for col in ['celltype', 'cell_type', 'cluster', 'annotation']:
    if col in adata.obs.columns:
        celltype_col = col
        break

# Check for timepoint column
for col in ['timepoint', 'stage', 'time', 'developmental_stage']:
    if col in adata.obs.columns:
        timepoint_col = col
        break

if celltype_col is None:
    print("⚠ Warning: Could not find celltype column in Zebrahub data")
    print(f"  Available columns: {list(adata.obs.columns)}")
    # Use first categorical column as fallback
    for col in adata.obs.columns:
        if adata.obs[col].dtype == 'category' or adata.obs[col].dtype == 'object':
            celltype_col = col
            print(f"  Using '{col}' as celltype column (best guess)")
            break

if timepoint_col is None:
    print("⚠ Warning: Could not find timepoint column in Zebrahub data")
    print(f"  Available columns: {list(adata.obs.columns)}")
    # Check if we can derive from other columns
    if 'timepoint' in adata.obs.columns:
        timepoint_col = 'timepoint'
    else:
        print("  Will compute similarity without timepoint stratification")

print(f"Using columns:")
print(f"  Celltype: {celltype_col}")
print(f"  Timepoint: {timepoint_col}")
print()

# Create groupby key for profiles
if timepoint_col is not None:
    # Create combined celltype+timepoint key
    adata.obs['celltype_timepoint'] = (
        adata.obs[celltype_col].astype(str) + "_" +
        adata.obs[timepoint_col].astype(str)
    )
    groupby_col = 'celltype_timepoint'
else:
    groupby_col = celltype_col

print(f"Will group cells by: {groupby_col}")
print(f"  Unique groups: {adata.obs[groupby_col].nunique()}")
print()

# ==============================================================================
# Step 4: Compute Celltype Profiles
# ==============================================================================

print("Step 4: Computing celltype expression profiles...")
print("-" * 70)

try:
    # Compute pseudobulk profiles
    celltype_profiles = compute_expression_profiles(
        adata,
        groupby=groupby_col,
        layer=None,  # Use .X (raw or normalized counts)
        method='mean',
        min_cells=10,  # Require at least 10 cells per group
        log_transform=False  # Assume data is already log-normalized
    )

    print(f"✓ Computed profiles: {celltype_profiles.shape}")
    print(f"  Cell types: {len(celltype_profiles)}")
    print(f"  Genes: {celltype_profiles.shape[1]}")
    print()

    # Save profiles for inspection
    profiles_path = SIMILARITIES_DIR / "celltype_profiles.csv"
    celltype_profiles.to_csv(profiles_path)
    print(f"✓ Saved profiles to: {profiles_path}")
    print()

except Exception as e:
    print(f"✗ Failed to compute profiles: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# ==============================================================================
# Step 5: Compute Similarity Matrix
# ==============================================================================

print("Step 5: Computing celltype similarity matrix...")
print("-" * 70)

try:
    # Initialize similarity computer
    computer = CellTypeSimilarityComputer(
        expression_profiles=celltype_profiles,
        atac_profiles=None,  # RNA-only for now
        tf_motifs=None
    )

    # Compute Pearson correlation (primary method)
    similarity_pearson = computer.compute_expression_similarity(method='correlation')

    print(f"✓ Computed Pearson similarity: {similarity_pearson.shape}")
    print()

    # Show some example similarities
    print("Example similarities:")
    if len(similarity_pearson) >= 3:
        sample_celltypes = similarity_pearson.index[:3]
        for ct1 in sample_celltypes:
            for ct2 in sample_celltypes:
                if ct1 != ct2:
                    sim = similarity_pearson.loc[ct1, ct2]
                    print(f"  {ct1} ↔ {ct2}: {sim:.3f}")
    print()

    # Save similarity matrix
    similarity_path = SIMILARITIES_DIR / "expression_pearson.csv"
    save_similarity_matrix(
        similarity_pearson,
        str(similarity_path),
        format='csv'
    )
    print(f"✓ Saved similarity matrix to: {similarity_path}")
    print()

except Exception as e:
    print(f"✗ Failed to compute similarity: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# ==============================================================================
# Step 6: Validate Biological Relationships
# ==============================================================================

print("Step 6: Validating biological relationships...")
print("-" * 70)

# Define expected relationships based on developmental biology
# These will vary depending on what celltypes are present

validation_results = {
    "validated": False,
    "expected_relationships": [],
    "checks": []
}

# Check if we have muscle-related celltypes
muscle_celltypes = [
    ct for ct in similarity_pearson.index
    if 'muscle' in ct.lower() or 'myotome' in ct.lower()
]

somite_celltypes = [
    ct for ct in similarity_pearson.index
    if 'somite' in ct.lower() or 'paraxial' in ct.lower()
]

neural_celltypes = [
    ct for ct in similarity_pearson.index
    if 'neural' in ct.lower() or 'brain' in ct.lower() or 'neuron' in ct.lower()
]

if len(muscle_celltypes) > 0 and len(somite_celltypes) > 0:
    # Check muscle-somite similarity (should be high)
    muscle_ct = muscle_celltypes[0]
    somite_ct = somite_celltypes[0]
    muscle_somite_sim = similarity_pearson.loc[muscle_ct, somite_ct]

    validation_results["checks"].append({
        "pair": f"{muscle_ct} ↔ {somite_ct}",
        "similarity": float(muscle_somite_sim),
        "expected": "high",
        "passed": muscle_somite_sim > 0.5
    })

    print(f"Muscle-somite similarity: {muscle_somite_sim:.3f}")
    if muscle_somite_sim > 0.5:
        print("  ✓ PASS: High similarity (mesodermal tissues)")
    else:
        print("  ✗ FAIL: Low similarity (unexpected)")

if len(muscle_celltypes) > 0 and len(neural_celltypes) > 0:
    # Check muscle-neural similarity (should be low)
    muscle_ct = muscle_celltypes[0]
    neural_ct = neural_celltypes[0]
    muscle_neural_sim = similarity_pearson.loc[muscle_ct, neural_ct]

    validation_results["checks"].append({
        "pair": f"{muscle_ct} ↔ {neural_ct}",
        "similarity": float(muscle_neural_sim),
        "expected": "low",
        "passed": muscle_neural_sim < 0.5
    })

    print(f"Muscle-neural similarity: {muscle_neural_sim:.3f}")
    if muscle_neural_sim < 0.5:
        print("  ✓ PASS: Low similarity (different germ layers)")
    else:
        print("  ✗ FAIL: High similarity (unexpected)")

if len(validation_results["checks"]) > 0:
    n_passed = sum(1 for c in validation_results["checks"] if c["passed"])
    n_total = len(validation_results["checks"])
    validation_results["validated"] = True
    validation_results["pass_rate"] = n_passed / n_total
    print()
    print(f"Validation: {n_passed}/{n_total} checks passed ({n_passed/n_total:.1%})")
else:
    print("⚠ No validation checks performed (insufficient celltypes)")

print()

# ==============================================================================
# Step 7: Compute Statistics
# ==============================================================================

print("Step 7: Computing similarity statistics...")
print("-" * 70)

# Get off-diagonal similarities (exclude self-similarity)
mask = ~np.eye(similarity_pearson.shape[0], dtype=bool)
off_diag_sims = similarity_pearson.values[mask]

stats_dict = {
    "n_celltypes": int(len(similarity_pearson)),
    "n_pairwise_comparisons": int(len(off_diag_sims)),
    "similarity_mean": float(off_diag_sims.mean()),
    "similarity_median": float(np.median(off_diag_sims)),
    "similarity_std": float(off_diag_sims.std()),
    "similarity_min": float(off_diag_sims.min()),
    "similarity_max": float(off_diag_sims.max()),
    "similarity_q25": float(np.percentile(off_diag_sims, 25)),
    "similarity_q75": float(np.percentile(off_diag_sims, 75))
}

print(f"Similarity statistics:")
print(f"  Cell types: {stats_dict['n_celltypes']}")
print(f"  Pairwise comparisons: {stats_dict['n_pairwise_comparisons']}")
print(f"  Mean similarity: {stats_dict['similarity_mean']:.3f}")
print(f"  Median similarity: {stats_dict['similarity_median']:.3f}")
print(f"  Std: {stats_dict['similarity_std']:.3f}")
print(f"  Range: [{stats_dict['similarity_min']:.3f}, {stats_dict['similarity_max']:.3f}]")
print(f"  Q25-Q75: [{stats_dict['similarity_q25']:.3f}, {stats_dict['similarity_q75']:.3f}]")
print()

# ==============================================================================
# Step 8: Save Metadata
# ==============================================================================

print("Step 8: Saving metadata...")
print("-" * 70)

metadata = {
    "zebrahub_data": str(ZEBRAHUB_RNA_PATH),
    "n_cells": int(adata.n_obs),
    "n_genes": int(adata.n_vars),
    "celltype_column": celltype_col,
    "timepoint_column": timepoint_col,
    "n_profiles": int(len(celltype_profiles)),
    "similarity_method": "pearson_correlation",
    "statistics": stats_dict,
    "validation": validation_results,
    "output_files": {
        "similarity_matrix": str(similarity_path),
        "celltype_profiles": str(profiles_path)
    }
}

metadata_path = SIMILARITIES_DIR / "similarity_metadata.json"
with open(metadata_path, 'w') as f:
    json.dump(metadata, f, indent=2)

print(f"✓ Saved metadata to: {metadata_path}")
print()

# ==============================================================================
# Summary
# ==============================================================================

print("=" * 70)
print("SIMILARITY COMPUTATION COMPLETE")
print("=" * 70)
print()
print("Generated files:")
print(f"  1. {similarity_path}")
print(f"     → Primary similarity matrix (Pearson correlation)")
print(f"  2. {profiles_path}")
print(f"     → Celltype expression profiles (for inspection)")
print(f"  3. {metadata_path}")
print(f"     → Metadata and validation results")
print()
print("Next steps:")
print("  1. Review similarity matrix for biological plausibility")
print("  2. Create task-to-celltype mapping (Phase 2)")
print("  3. Implement similarity-weighted loss function (Phase 3)")
print()
print("Ready for Phase 2! 🚀")
