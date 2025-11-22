# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.14.0
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Data Preprocessing and Profile Computation
#
# This notebook demonstrates how to:
# 1. Load single-cell atlases
# 2. Validate atlas structure
# 3. Filter by cell type, stage, and tissue
# 4. Compute cell-type expression profiles
# 5. Compute temporal profiles across developmental stages
# 6. Identify cell-type marker genes
# 7. Validate biological expectations
#
# ## Prerequisites
# - Single-cell atlas in H5AD format (e.g., Zebrahub)
# - agenticcre package installed (`pip install -e .`)
# - scanpy, anndata, pandas, numpy
#
# ## Data Sources
# For zebrafish: [Zebrahub](https://www.zebrahub.org/)
# For human: [Human Cell Atlas](https://www.humancellatlas.org/)
# For mouse: [Mouse Cell Atlas](http://bis.zju.edu.cn/MCA/)

# %%
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

# Add project root to path
project_root = Path().resolve().parent
sys.path.insert(0, str(project_root / "src"))

print(f"Project root: {project_root}")
print(f"Python version: {sys.version}")

# %% [markdown]
# ## Configuration
#
# Set paths to your single-cell atlas data.
# You may need to download data first or use symbolic links.

# %%
# Example paths - modify based on your setup
DATA_DIR = project_root / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
PROFILES_DIR = DATA_DIR / "profiles"

# Create directories if they don't exist
for directory in [RAW_DATA_DIR, PROCESSED_DATA_DIR, PROFILES_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

print(f"Data directory: {DATA_DIR}")
print(f"Raw data: {RAW_DATA_DIR}")
print(f"Processed data: {PROCESSED_DATA_DIR}")
print(f"Profiles: {PROFILES_DIR}")

# %% [markdown]
# ## 1. Load Single-Cell Atlas
#
# For this example, we'll assume you have a zebrafish atlas from Zebrahub.
# Replace with your actual data path.

# %%
from agenticcre.data.atlas_loader import load_atlas, validate_atlas

# Example: Load zebrafish atlas
# You'll need to download this first from Zebrahub
# For demonstration, we'll show what the code looks like

atlas_path = RAW_DATA_DIR / "zebrahub_atlas.h5ad"

# Check if atlas exists
if atlas_path.exists():
    print(f"Loading atlas from {atlas_path}...")
    adata = load_atlas(atlas_path)

    # Display basic info
    print(f"\nAtlas dimensions: {adata.shape}")
    print(f"Cells: {adata.n_obs:,}")
    print(f"Genes: {adata.n_vars:,}")

else:
    print(f"⚠ Atlas file not found: {atlas_path}")
    print("\nTo get started:")
    print("1. Download single-cell atlas (e.g., from Zebrahub)")
    print(f"2. Place it at: {atlas_path}")
    print("3. Or create a symbolic link: ln -s /path/to/atlas.h5ad", atlas_path)
    print("\nFor now, we'll create a small synthetic dataset for demonstration...")

    # Create synthetic data for demonstration
    import anndata as ad

    n_cells = 1000
    n_genes = 2000

    # Synthetic expression matrix
    X = np.random.negative_binomial(5, 0.3, (n_cells, n_genes))

    # Cell metadata
    celltypes = np.random.choice(
        ["muscle", "neuron", "blood", "epithelial", "mesenchymal"],
        n_cells
    )
    stages = np.random.choice(
        ["6hpf", "10hpf", "12hpf", "24hpf", "48hpf"],
        n_cells
    )

    obs = pd.DataFrame({
        "celltype": celltypes,
        "stage": stages,
        "n_genes": np.random.randint(500, 3000, n_cells),
    })

    # Gene metadata
    var = pd.DataFrame({
        "gene_name": [f"gene_{i}" for i in range(n_genes)],
        "highly_variable": np.random.rand(n_genes) > 0.9,
    })
    var.index = var["gene_name"]

    adata = ad.AnnData(X=X, obs=obs, var=var)
    adata.uns["organism"] = "zebrafish"

    print("✓ Created synthetic dataset for demonstration")
    print(f"Dimensions: {adata.shape}")

# %% [markdown]
# ## 2. Validate Atlas Structure
#
# Check that the atlas has expected metadata and structure.

# %%
# Validate atlas
validation_results = validate_atlas(
    adata,
    organism="zebrafish",
    required_obs=["celltype", "stage"],
    min_cells=100,
    min_genes=500,
)

# Display validation results
print("\nValidation Results:")
for check, result in validation_results.items():
    status = "✓" if result else "✗"
    print(f"  {status} {check}: {result}")

# %% [markdown]
# ## 3. Explore Atlas Metadata
#
# Examine cell type composition, developmental stages, and other metadata.

# %%
from agenticcre.data.atlas_loader import get_metadata_summary

# Get metadata summary
summary = get_metadata_summary(adata)

# Display cell type distribution
if "celltype" in summary:
    print("\nCell Type Distribution:")
    print(summary["celltype"])

    # Plot
    fig, ax = plt.subplots(figsize=(8, 5))
    summary["celltype"]["count"].plot(kind="barh", ax=ax)
    ax.set_xlabel("Number of cells")
    ax.set_title("Cell Type Distribution")
    plt.tight_layout()
    plt.show()

# Display stage distribution
if "stage" in summary:
    print("\nStage Distribution:")
    print(summary["stage"])

    # Plot
    fig, ax = plt.subplots(figsize=(8, 4))
    summary["stage"]["count"].plot(kind="bar", ax=ax)
    ax.set_xlabel("Developmental stage")
    ax.set_ylabel("Number of cells")
    ax.set_title("Developmental Stage Distribution")
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.show()

# %% [markdown]
# ## 4. Filter Atlas
#
# Filter to specific cell types, stages, or tissues for downstream analysis.

# %%
from agenticcre.data.atlas_loader import (
    filter_by_celltype,
    filter_by_stage,
)

# Example 1: Filter to muscle cells
if "muscle" in adata.obs["celltype"].values:
    muscle_adata = filter_by_celltype(adata, "muscle")
    print(f"Muscle cells: {muscle_adata.n_obs}")

# Example 2: Filter to early development (10-12hpf)
if "10hpf" in adata.obs["stage"].values:
    early_adata = filter_by_stage(adata, ["10hpf", "12hpf"])
    print(f"Early stage cells: {early_adata.n_obs}")

# Example 3: Filter to muscle at specific stage
if "muscle" in adata.obs["celltype"].values and "10hpf" in adata.obs["stage"].values:
    muscle_10hpf = filter_by_celltype(early_adata, "muscle")
    print(f"Muscle cells at 10hpf: {muscle_10hpf.n_obs}")

# %% [markdown]
# ## 5. Compute Cell-Type Expression Profiles
#
# Aggregate single-cell data into pseudobulk profiles for each cell type.

# %%
from agenticcre.data.profile_computer import (
    compute_expression_profiles,
    normalize_profiles,
)

# Compute mean expression profiles for each cell type
print("Computing cell-type expression profiles...")
celltype_profiles = compute_expression_profiles(
    adata,
    groupby="celltype",
    method="mean",
    min_cells=10,
)

print(f"\nProfile shape: {celltype_profiles.shape}")
print(f"Cell types: {list(celltype_profiles.index)}")
print(f"Genes: {celltype_profiles.shape[1]}")

# Display sample of profiles
print("\nSample profiles (first 5 genes, first 3 cell types):")
print(celltype_profiles.iloc[:3, :5])

# %% [markdown]
# ## 6. Normalize and Visualize Profiles
#
# Z-score normalize profiles and visualize expression patterns.

# %%
# Z-score normalize profiles (for visualization)
profiles_norm = normalize_profiles(celltype_profiles, method="zscore")

# Select top variable genes for visualization
from agenticcre.data.profile_computer import compute_profile_statistics

stats = compute_profile_statistics(celltype_profiles)
top_variable_genes = stats["cv"].nlargest(50).index

# Plot heatmap
fig, ax = plt.subplots(figsize=(10, 6))
sns.heatmap(
    profiles_norm[top_variable_genes].T,
    cmap="RdBu_r",
    center=0,
    cbar_kws={"label": "Z-score"},
    ax=ax,
)
ax.set_xlabel("Cell Type")
ax.set_ylabel("Gene")
ax.set_title("Top 50 Variable Genes Across Cell Types")
plt.tight_layout()
plt.show()

# %% [markdown]
# ## 7. Compute Temporal Profiles
#
# Track how gene expression changes across developmental stages for specific cell types.

# %%
from agenticcre.data.profile_computer import compute_temporal_profiles

# Compute temporal profile for muscle cells
if "muscle" in adata.obs["celltype"].values:
    print("Computing temporal profiles for muscle cells...")
    muscle_temporal = compute_temporal_profiles(
        adata,
        celltype="muscle",
        celltype_col="celltype",
        stage_col="stage",
    )

    print(f"\nTemporal profile shape: {muscle_temporal.shape}")
    print(f"Stages: {list(muscle_temporal.index)}")

    # Plot temporal dynamics for a few example genes
    example_genes = muscle_temporal.columns[:5]  # First 5 genes

    fig, axes = plt.subplots(1, len(example_genes), figsize=(15, 3))
    for i, gene in enumerate(example_genes):
        axes[i].plot(muscle_temporal[gene], marker="o")
        axes[i].set_title(gene)
        axes[i].set_xlabel("Stage")
        axes[i].set_ylabel("Expression")
        axes[i].tick_params(axis="x", rotation=45)

    plt.tight_layout()
    plt.show()

# %% [markdown]
# ## 8. Identify Cell-Type Marker Genes
#
# Find genes that are specifically expressed in each cell type.

# %%
from agenticcre.data.profile_computer import compute_differential_genes

# Find muscle-specific markers
if "muscle" in adata.obs["celltype"].values:
    print("Identifying muscle-specific marker genes...")

    muscle_markers = compute_differential_genes(
        adata,
        target_celltype="muscle",
        method="wilcoxon",
        n_top_genes=20,
        min_fold_change=1.5,
    )

    print("\nTop muscle markers:")
    print(muscle_markers.head(10))

    # Visualize top markers
    if len(muscle_markers) > 0:
        top_markers = muscle_markers.head(10)["names"].values

        fig, ax = plt.subplots(figsize=(8, 5))
        marker_expr = celltype_profiles[top_markers]
        sns.heatmap(
            marker_expr.T,
            cmap="Reds",
            ax=ax,
            cbar_kws={"label": "Expression"},
        )
        ax.set_xlabel("Cell Type")
        ax.set_ylabel("Marker Gene")
        ax.set_title("Top 10 Muscle Markers Across Cell Types")
        plt.tight_layout()
        plt.show()

# %% [markdown]
# ## 9. Validate Biological Expectations
#
# Check that known marker genes show expected patterns.

# %%
from agenticcre.data.profile_computer import validate_profiles

# Define expected marker genes (zebrafish examples)
# These are well-known markers - profiles should show enrichment
expected_markers = {
    "muscle": ["myod1", "myog", "acta1"],
    "neuron": ["elavl3", "elavl4", "tubb5"],
    "blood": ["gata1", "hbae1", "hbba1"],
}

# Validate profiles
# Note: Synthetic data won't have real gene names, so validation will fail
# With real data, this checks biological coherence
print("Validating biological expectations...")

# Only validate if we have real gene names
if not celltype_profiles.columns[0].startswith("gene_"):
    validation = validate_profiles(celltype_profiles, expected_patterns=expected_markers)

    print("\nValidation results:")
    for check, result in validation.items():
        status = "✓" if result else "✗"
        print(f"  {status} {check}: {result}")
else:
    print("⚠ Skipping validation (synthetic gene names)")
    print("With real data, this would check for expected marker enrichment")

# %% [markdown]
# ## 10. Save Processed Data
#
# Save profiles for downstream analysis.

# %%
from agenticcre.data.profile_computer import save_profiles

# Save cell-type profiles
output_path = PROFILES_DIR / "celltype_profiles.csv"
save_profiles(celltype_profiles, output_path)

# Save normalized profiles
output_path_norm = PROFILES_DIR / "celltype_profiles_normalized.csv"
save_profiles(profiles_norm, output_path_norm)

print("\n" + "=" * 60)
print("Data preprocessing complete!")
print("=" * 60)
print(f"\nSaved profiles to: {PROFILES_DIR}")
print(f"  - celltype_profiles.csv ({celltype_profiles.shape})")
print(f"  - celltype_profiles_normalized.csv ({profiles_norm.shape})")

# %% [markdown]
# ## Summary
#
# In this notebook, we:
# 1. ✓ Loaded single-cell atlas from H5AD file
# 2. ✓ Validated atlas structure and metadata
# 3. ✓ Explored cell type and stage distributions
# 4. ✓ Filtered atlas by cell type and developmental stage
# 5. ✓ Computed cell-type expression profiles (pseudobulk)
# 6. ✓ Normalized profiles and visualized patterns
# 7. ✓ Computed temporal profiles across development
# 8. ✓ Identified cell-type marker genes
# 9. ✓ Validated biological expectations
# 10. ✓ Saved profiles for downstream analysis
#
# ## Next Steps
#
# Now that we have cell-type profiles, the next steps are:
#
# 1. **Compute similarity metrics** (notebook 02):
#    - Expression-based similarity
#    - ATAC-seq accessibility similarity
#    - TF binding site similarity
#    - Multi-modal integration
#
# 2. **Implement learning framework** (notebook 03):
#    - Meta-learn optimal similarity weights
#    - Learn spatiotemporal loss functions
#    - Validate learned priors
#
# 3. **Design agent system** (notebook 04):
#    - Implement Atlas Agent with reasoning
#    - Test autonomous tool selection
#    - Evaluate agent performance

# %%
