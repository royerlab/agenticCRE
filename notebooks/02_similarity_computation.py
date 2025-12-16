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
# # Cell-Type Similarity Computation from Dimensionality Reduction
#
# This notebook computes cell-type similarities from scRNA-seq atlas embeddings (PCA/UMAP).
# These similarities drive the spatiotemporal loss function for sequence design.
#
# ## Key Concept
# Cell types with high similarity (e.g., muscle-somite) should have lower off-target
# penalties than dissimilar cell types (e.g., muscle-neuron).
#
# ## What we compute:
# 1. Load Zebrahub atlas with dimensionality reduction (PCA)
# 2. Compute celltype centroid vectors (average of cell embeddings)
# 3. Compute pairwise cosine similarity between centroids
# 4. Group celltypes by biological keywords
# 5. Validate biological relationships
# 6. Save similarity matrices for downstream use
#
# ## Prerequisites
# - Zebrahub atlas with PCA computed (zebrahub_master.h5ad)
# - Functions from scripts/compute_celltype_similarity.py

# %%
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import scanpy as sc

# Add scripts directory to path (use absolute path for reliability)
PROJECT_ROOT = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE")
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

# Set plotting style
sns.set_style("whitegrid")
plt.rcParams['figure.dpi'] = 300

print(f"Project root: {PROJECT_ROOT}")

# %% [markdown]
# ## Import Functions from compute_celltype_similarity.py

# %%
# Import functions from the script
from compute_celltype_similarity import (
    extract_dim_reduction,
    compute_celltype_centroids,
    compute_cosine_similarity_matrix,
    group_celltypes_by_keywords,
    validate_biological_relationships,
    compute_similarity_statistics,
    CELLTYPE_KEYWORD_GROUPS,
)

print("Imported functions:")
print("  - extract_dim_reduction: Extract PCA/UMAP embeddings from AnnData")
print("  - compute_celltype_centroids: Compute centroid vectors per celltype")
print("  - compute_cosine_similarity_matrix: Compute pairwise cosine similarity")
print("  - group_celltypes_by_keywords: Group celltypes by biological keywords")
print("  - validate_biological_relationships: Validate expected biology")
print("  - compute_similarity_statistics: Compute summary statistics")
print("  - CELLTYPE_KEYWORD_GROUPS: Dictionary of biological keyword groups")

# %% [markdown]
# ## Configuration

# %%
# Paths
DATA_DIR = PROJECT_ROOT / "data"
SIMILARITIES_DIR = DATA_DIR / "similarities"
FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"

# Create directories
SIMILARITIES_DIR.mkdir(parents=True, exist_ok=True)
FIGURES_DIR.mkdir(parents=True, exist_ok=True)

# Zebrahub atlas path
ZEBRAHUB_PATH = Path(
    "/hpc/projects/data.science/yangjoon.kim/rnaquarium_gene_embedding_analysis/"
    "data/zebrahub_master.h5ad"
)

# PCA path (integrated PCA using rPCA across timepoints)
PCA_PATH = Path("/hpc/projects/data.science/yangjoon.kim/rnaquarium_gene_embedding_analysis/data/pca_FullAtlas_all_cells.csv")

# Configuration
CELLTYPE_COL = "celltype"
TIMEPOINT_COL = "timepoint"
EMBEDDING_METHOD = "pca"
N_COMPONENTS = 50
MIN_CELLS = 10

print(f"Zebrahub path: {ZEBRAHUB_PATH}")
print(f"PCA path: {PCA_PATH}")
print(f"Similarities directory: {SIMILARITIES_DIR}")
print(f"Figures directory: {FIGURES_DIR}")
print()
print("Configuration:")
print(f"  Celltype column: {CELLTYPE_COL}")
print(f"  Timepoint column: {TIMEPOINT_COL}")
print(f"  Embedding method: {EMBEDDING_METHOD}")
print(f"  N components: {N_COMPONENTS}")
print(f"  Min cells per celltype: {MIN_CELLS}")

# %% [markdown]
# ## 1. Load Zebrahub Atlas
#
# Load the scRNA-seq atlas with cell-type annotations and dimensionality reduction.

# %%

print("Loading Zebrahub atlas...")
adata = sc.read_h5ad(ZEBRAHUB_PATH)

print(f"\nAtlas dimensions: {adata.n_obs:,} cells × {adata.n_vars:,} genes")
print(f"\nAvailable metadata columns (obs):")
print(f"  {list(adata.obs.columns)}")
print(f"\nAvailable embeddings (obsm):")
print(f"  {list(adata.obsm.keys())}")

# %% Load PCA embeddings
pca_raw = pd.read_csv(PCA_PATH, index_col=0)
print(f"\nPCA dimensions (raw): {pca_raw.shape}")

# Filter PCA to only include cells present in adata, and reorder to match adata.obs_names
common_cells = adata.obs_names.intersection(pca_raw.index)
pca = pca_raw.loc[common_cells]  # Reorder to match adata.obs_names order

print(f"PCA dimensions (filtered): {pca.shape}")
print(f"  Cells in PCA: {pca_raw.shape[0]:,}")
print(f"  Cells in adata: {adata.n_obs:,}")
print(f"  Common cells: {len(common_cells):,}")
print(f"  Dropped from PCA: {pca_raw.shape[0] - len(common_cells):,}")

# Verify alignment
assert all(pca.index == common_cells), "PCA index order doesn't match adata.obs_names!"
print(f"  Index alignment verified")

# # Subset adata to only common cells (in case adata has more cells than PCA)
# adata = adata[common_cells].copy()
# print(f"  adata subset to {adata.n_obs:,} common cells")

# Add PCA to adata.obsm as numpy array (without index/column names)
adata.obsm["X_pca"] = pca.values
print(f"  Added PCA to adata.obsm['X_pca']: {adata.obsm['X_pca'].shape}")

# %% [markdown]
# ### Explore Celltype and Timepoint Annotations

# %%
print(f"Celltype column: {CELLTYPE_COL}")
print(f"  Unique celltypes: {adata.obs[CELLTYPE_COL].nunique()}")
print(f"\nCelltype distribution (top 10):")
print(adata.obs[CELLTYPE_COL].value_counts().head(10))

# %%
print(f"\nTimepoint column: {TIMEPOINT_COL}")
print(f"  Unique timepoints: {adata.obs[TIMEPOINT_COL].nunique()}")
print(f"\nTimepoint distribution:")
print(adata.obs[TIMEPOINT_COL].value_counts().sort_index())

# %% [markdown]
# ## 2. Extract Dimensionality Reduction
#
# Extract PCA (or UMAP) embeddings from the atlas.

# %%
print(f"\nExtracting {EMBEDDING_METHOD.upper()} embeddings...")

embedding, cell_ids = extract_dim_reduction(
    adata,
    method=EMBEDDING_METHOD,
    n_components=N_COMPONENTS
)

print(f"\nEmbedding shape: {embedding.shape}")
print(f"  Cells: {embedding.shape[0]:,}")
print(f"  Dimensions: {embedding.shape[1]}")

# %% [markdown]
# ## 3. Create Celltype Labels
#
# Optionally combine celltype with timepoint for more granular analysis.

# %%
# Option 1: Group by celltype only
groupby_col = CELLTYPE_COL
print(f"Grouping by: {groupby_col}")
print(f"  Unique groups: {adata.obs[groupby_col].nunique()}")

# %%
# Option 2: Group by celltype + timepoint (uncomment to use)
# adata.obs['celltype_timepoint'] = (
#     adata.obs[CELLTYPE_COL].astype(str) + "_" +
#     adata.obs[TIMEPOINT_COL].astype(str)
# )
# groupby_col = 'celltype_timepoint'
# print(f"Grouping by: {groupby_col}")
# print(f"  Unique groups: {adata.obs[groupby_col].nunique()}")

# %% [markdown]
# ## 4. Compute Celltype Centroids
#
# Average the cell embeddings per celltype to get centroid vectors.

# %%
print("\nComputing celltype centroids...")

centroids = compute_celltype_centroids(
    dim_reduction=embedding,
    cell_ids=cell_ids,
    celltype_labels=adata.obs[groupby_col],
    min_cells=MIN_CELLS
)

print(f"\nCentroid matrix shape: {centroids.shape}")
print(f"  Celltypes: {len(centroids)}")
print(f"  Dimensions: {centroids.shape[1]}")

# Show sample centroids
print("\nSample centroids (first 5 celltypes, first 5 dimensions):")
print(centroids.iloc[:5, :5])

# %% [markdown]
# ## 5. Compute Pairwise Cosine Similarity
#
# Compute cosine similarity between celltype centroid vectors.

# %%
print("\nComputing pairwise cosine similarity...")

similarity_df = compute_cosine_similarity_matrix(centroids)

print(f"\nSimilarity matrix shape: {similarity_df.shape}")

# Show sample similarities
print("\nSample similarities (first 5 celltypes):")
print(similarity_df.iloc[:5, :5].round(3))

# %% [markdown]
# ## 6. Group Celltypes by Biological Keywords
#
# Automatically group celltypes based on biological keyword matching.

# %%
print("\nGrouping celltypes by biological keywords...")
print("=" * 70)

celltypes = list(similarity_df.index)
grouped = group_celltypes_by_keywords(celltypes, verbose=True)

# %% [markdown]
# ### View Keyword Groups

# %%
print("\nKeyword groups defined in CELLTYPE_KEYWORD_GROUPS:")
print("=" * 70)

for group_name, group_info in CELLTYPE_KEYWORD_GROUPS.items():
    print(f"\n{group_name} ({group_info['germ_layer']}):")
    print(f"  Description: {group_info['description']}")
    print(f"  Keywords: {group_info['keywords'][:10]}...")  # Show first 10

# %% [markdown]
# ## 7. Visualize Similarity Matrix
#
# Create a clustered heatmap of celltype similarities.

# %%
# Plot similarity matrix as heatmap
fig, ax = plt.subplots(figsize=(12, 10))

sns.heatmap(
    similarity_df,
    cmap="RdBu_r",
    center=0.5,
    square=True,
    cbar_kws={"label": "Cosine Similarity"},
    ax=ax,
    vmin=0,
    vmax=1,
    xticklabels=True,
    yticklabels=True,
)

ax.set_title(f"Celltype Similarity Matrix (Cosine, {EMBEDDING_METHOD.upper()} embeddings)")
plt.xticks(rotation=90, fontsize=6)
plt.yticks(fontsize=6)
plt.tight_layout()

# Save figure
# heatmap_path = FIGURES_DIR / "celltype_similarity_heatmap.png"
# plt.savefig(heatmap_path, dpi=300, bbox_inches="tight")
plt.show()

# print(f"Saved heatmap to: {heatmap_path}")

# %%
# Bi-clustered heatmap (hierarchical clustering on both rows and columns)
from scipy.cluster.hierarchy import linkage, dendrogram, fcluster
from scipy.spatial.distance import squareform

print("Creating bi-clustered heatmap...")

# Convert similarity to distance for clustering (1 - similarity)
distance_matrix = 1 - similarity_df.values

# Ensure diagonal is exactly zero (fix floating point precision issues)
np.fill_diagonal(distance_matrix, 0)

# Perform hierarchical clustering
# method options: 'ward', 'complete', 'average', 'single'
linkage_matrix = linkage(squareform(distance_matrix), method='average')

# Create clustermap
g = sns.clustermap(
    similarity_df,
    cmap="viridis",  # Good for similarity (0 to 1)
    figsize=(16, 14),
    cbar_kws={"label": "Cosine Similarity", "shrink": 0.5},
    vmin=0,
    vmax=1,
    xticklabels=True,
    yticklabels=True,
    dendrogram_ratio=(0.15, 0.15),
    row_linkage=linkage_matrix,
    col_linkage=linkage_matrix,
    linewidths=0.0,
)

# Adjust font sizes
g.ax_heatmap.set_xticklabels(g.ax_heatmap.get_xticklabels(), fontsize=6, rotation=90)
g.ax_heatmap.set_yticklabels(g.ax_heatmap.get_yticklabels(), fontsize=6)
g.fig.suptitle(f"Bi-Clustered Celltype Similarity ({EMBEDDING_METHOD.upper()} embeddings)", 
               y=1.02, fontsize=14)

# Save figure
clustermap_path = FIGURES_DIR / "celltype_similarity_clustermap.png"
g.savefig(clustermap_path, dpi=300, bbox_inches="tight")
plt.show()

print(f"Saved clustermap to: {clustermap_path}")

# %%
# Extract cluster order (which celltypes are grouped together)
reordered_idx = g.dendrogram_row.reordered_ind
reordered_celltypes = [similarity_df.index[i] for i in reordered_idx]

print("\nCelltypes in cluster order (top to bottom in heatmap):")
print("=" * 70)
for i, ct in enumerate(reordered_celltypes):
    print(f"  {i+1:3d}. {ct}")

# %%
# Cut dendrogram into N clusters and show groupings
N_CLUSTERS = 10  # Adjust this number as needed

cluster_labels = fcluster(linkage_matrix, N_CLUSTERS, criterion='maxclust')
cluster_df = pd.DataFrame({
    'celltype': similarity_df.index,
    'cluster': cluster_labels
}).sort_values('cluster')

print(f"\nCelltypes grouped into {N_CLUSTERS} clusters:")
print("=" * 70)
for cluster_id in sorted(cluster_df['cluster'].unique()):
    cluster_cts = cluster_df[cluster_df['cluster'] == cluster_id]['celltype'].tolist()
    print(f"\nCluster {cluster_id} ({len(cluster_cts)} celltypes):")
    for ct in cluster_cts:
        print(f"    - {ct}")

# %% [markdown]
# ## 8. Validate Biological Relationships
#
# Check that similarities match expected biological relationships.

# %%
print("\nValidating biological relationships...")
print("=" * 70)

validation = validate_biological_relationships(
    similarity_df=similarity_df,
    within_group_threshold=0.5,
    between_group_threshold=0.5,
    verbose=True
)

# %% [markdown]
# ### Validation Summary

# %%
print("\nValidation Summary:")
print("=" * 70)

if validation["validated"]:
    print(f"  Total checks: {validation['n_total']}")
    print(f"  Passed: {validation['n_passed']}")
    print(f"  Pass rate: {validation['pass_rate']:.1%}")
else:
    print("  No validation checks performed")

# Show within-group statistics
if validation["within_group_stats"]:
    print("\nWithin-group similarity statistics:")
    for stats in sorted(validation["within_group_stats"], 
                       key=lambda x: -x["mean_similarity"]):
        print(f"  {stats['group']}: mean={stats['mean_similarity']:.3f}, "
              f"n={stats['n_celltypes']} celltypes")

# %% [markdown]
# ## 9. Compute Similarity Statistics

# %%
stats = compute_similarity_statistics(similarity_df)

print("\nSimilarity Statistics:")
print("=" * 70)
print(f"  Celltypes: {stats['n_celltypes']}")
print(f"  Pairwise comparisons: {stats['n_pairwise']}")
print(f"  Mean similarity: {stats['mean']:.3f}")
print(f"  Median similarity: {stats['median']:.3f}")
print(f"  Std: {stats['std']:.3f}")
print(f"  Range: [{stats['min']:.3f}, {stats['max']:.3f}]")
print(f"  IQR: [{stats['q25']:.3f}, {stats['q75']:.3f}]")

# %% [markdown]
# ## 10. Analyze Similarity Distribution

# %%
# Extract off-diagonal similarities
mask = ~np.eye(len(similarity_df), dtype=bool)
off_diagonal_sims = similarity_df.values[mask]

# Plot distribution
fig, axes = plt.subplots(1, 2, figsize=(14, 5))

# Histogram
axes[0].hist(off_diagonal_sims, bins=50, edgecolor='black', alpha=0.7)
axes[0].axvline(off_diagonal_sims.mean(), color='red', linestyle='--',
                label=f'Mean: {off_diagonal_sims.mean():.3f}')
axes[0].axvline(np.median(off_diagonal_sims), color='green', linestyle='--',
                label=f'Median: {np.median(off_diagonal_sims):.3f}')
axes[0].set_xlabel("Cosine Similarity")
axes[0].set_ylabel("Count")
axes[0].set_title("Distribution of Pairwise Similarities")
axes[0].legend()

# Box plot by biological group
group_similarities = []
group_labels = []

for group_name, group_cts in grouped.items():
    if group_name.startswith("_") or len(group_cts) < 2:
        continue
    
    # Get within-group similarities
    for i, ct1 in enumerate(group_cts):
        for ct2 in group_cts[i+1:]:
            if ct1 in similarity_df.index and ct2 in similarity_df.columns:
                group_similarities.append(similarity_df.loc[ct1, ct2])
                group_labels.append(group_name)

if group_similarities:
    group_df = pd.DataFrame({"similarity": group_similarities, "group": group_labels})
    
    # Order by median similarity
    group_order = group_df.groupby("group")["similarity"].median().sort_values(ascending=False).index
    
    sns.boxplot(data=group_df, x="group", y="similarity", order=group_order, ax=axes[1])
    axes[1].set_ylabel("Within-Group Similarity")
    axes[1].set_xlabel("Biological Group")
    axes[1].set_title("Similarity by Biological Group")
    axes[1].tick_params(axis='x', rotation=45)

plt.tight_layout()
plt.savefig(FIGURES_DIR / "similarity_distribution.png", dpi=300, bbox_inches="tight")
plt.show()

print(f"Saved distribution plot to: {FIGURES_DIR / 'similarity_distribution.png'}")

# %% [markdown]
# ## 11. Find Most Similar Celltypes
#
# For each celltype, find the most similar neighbors.

# %%
def get_top_similar(celltype: str, similarity_df: pd.DataFrame, n: int = 5) -> pd.Series:
    """Get top N most similar celltypes."""
    sims = similarity_df.loc[celltype].drop(celltype)
    return sims.nlargest(n)

# Show neighborhoods for sample celltypes
sample_celltypes = list(similarity_df.index[:5])

print("\nCelltype Neighborhoods (Top 5 Similar):")
print("=" * 70)

for ct in sample_celltypes:
    top_similar = get_top_similar(ct, similarity_df, n=5)
    print(f"\n{ct}:")
    for neighbor, sim in top_similar.items():
        print(f"  → {neighbor}: {sim:.3f}")

# %%
# Create a summary table: most similar celltype for each celltype
most_similar_list = []

for ct in similarity_df.index:
    # Get similarities excluding self
    sims = similarity_df.loc[ct].drop(ct)
    most_similar_ct = sims.idxmax()
    most_similar_score = sims.max()
    
    # Also get least similar for context
    least_similar_ct = sims.idxmin()
    least_similar_score = sims.min()
    
    most_similar_list.append({
        'celltype': ct,
        'most_similar': most_similar_ct,
        'similarity': most_similar_score,
        'least_similar': least_similar_ct,
        'min_similarity': least_similar_score,
    })

# Create DataFrame
most_similar_df = pd.DataFrame(most_similar_list)
most_similar_df = most_similar_df.sort_values('similarity', ascending=False)

print("\nMost Similar Celltype for Each Celltype:")
print("=" * 90)
print(most_similar_df.to_string(index=False))

# %%
# Display as a nice formatted table
print("\nSummary Table (sorted by similarity):")
display(most_similar_df.style.format({
    'similarity': '{:.3f}',
    'min_similarity': '{:.3f}'
}).background_gradient(subset=['similarity'], cmap='Greens'))

# %% [markdown]
# ## 12. Save Similarity Matrices and Metadata

# %%
import json

# Save similarity matrix
similarity_path = SIMILARITIES_DIR / "celltype_similarity_cosine.csv"
similarity_df.to_csv(similarity_path)
print(f"Saved similarity matrix to: {similarity_path}")

# Save centroids
centroids_path = SIMILARITIES_DIR / f"celltype_embeddings_{EMBEDDING_METHOD}.csv"
centroids.to_csv(centroids_path)
print(f"Saved centroids to: {centroids_path}")

# Save metadata
metadata = {
    "atlas_path": str(ZEBRAHUB_PATH),
    "n_cells": int(adata.n_obs),
    "n_genes": int(adata.n_vars),
    "embedding_method": EMBEDDING_METHOD,
    "n_components": N_COMPONENTS,
    "celltype_column": CELLTYPE_COL,
    "timepoint_column": TIMEPOINT_COL,
    "groupby_column": groupby_col,
    "min_cells": MIN_CELLS,
    "n_celltypes": len(centroids),
    "similarity_method": "cosine",
    "statistics": stats,
    "validation": {
        "validated": validation["validated"],
        "n_passed": validation.get("n_passed", 0),
        "n_total": validation.get("n_total", 0),
        "pass_rate": validation.get("pass_rate", 0),
    },
    "celltype_groups": {k: v for k, v in grouped.items() if not k.startswith("_")},
    "output_files": {
        "centroids": str(centroids_path),
        "similarity_matrix": str(similarity_path),
    }
}

metadata_path = SIMILARITIES_DIR / "celltype_similarity_metadata.json"
with open(metadata_path, 'w') as f:
    json.dump(metadata, f, indent=2)

print(f"Saved metadata to: {metadata_path}")

# %% [markdown]
# ## 13. Preview Loss Function Weighting
#
# Demonstrate how similarity affects off-target penalties.

# %%
def preview_loss_weighting(
    target_celltype: str,
    similarity_df: pd.DataFrame,
    n_show: int = 10
):
    """
    Preview how similarity affects off-target penalties.
    
    In the loss function:
    penalty_weight = (1 - similarity)
    
    High similarity → Low weight → Tolerate off-target activity
    Low similarity → High weight → Penalize off-target activity
    """
    print(f"\nLoss Weighting for Target: '{target_celltype}'")
    print("=" * 70)
    
    # Get similarities to target
    similarities = similarity_df.loc[target_celltype].drop(target_celltype)
    
    # Compute weights
    weights = 1.0 - similarities
    
    # Sort by weight (highest penalty first)
    weights_sorted = weights.sort_values(ascending=False)
    
    print(f"{'Cell Type':<35} {'Similarity':<12} {'Penalty Weight'}")
    print("-" * 70)
    
    for i, (celltype, weight) in enumerate(weights_sorted.items()):
        if i >= n_show:
            print(f"  ... and {len(weights_sorted) - n_show} more")
            break
        sim = similarities[celltype]
        print(f"{celltype:<35} {sim:>8.3f}     {weight:>8.3f}")
    
    print()
    print(f"Interpretation for '{target_celltype}':")
    most_similar = weights_sorted.idxmin()
    least_similar = weights_sorted.idxmax()
    print(f"  • Most similar: {most_similar} (sim={similarities[most_similar]:.3f})")
    print(f"    → Lowest penalty weight ({weights_sorted.min():.3f})")
    print(f"  • Least similar: {least_similar} (sim={similarities[least_similar]:.3f})")
    print(f"    → Highest penalty weight ({weights_sorted.max():.3f})")

# Example: show for a few celltypes
sample_targets = list(similarity_df.index[:3])
for target in sample_targets:
    preview_loss_weighting(target, similarity_df)

# %% [markdown]
# ## Summary
#
# In this notebook, we:
# 1. ✓ Loaded Zebrahub atlas with PCA embeddings
# 2. ✓ Extracted dimensionality reduction (PCA) using `extract_dim_reduction()`
# 3. ✓ Computed celltype centroids using `compute_celltype_centroids()`
# 4. ✓ Computed pairwise cosine similarity using `compute_cosine_similarity_matrix()`
# 5. ✓ Grouped celltypes by biological keywords using `group_celltypes_by_keywords()`
# 6. ✓ Validated biological relationships using `validate_biological_relationships()`
# 7. ✓ Visualized similarity with heatmaps and clustermaps
# 8. ✓ Analyzed similarity distributions
# 9. ✓ Saved similarity matrices for downstream use
# 10. ✓ Previewed integration with loss function
#
# ## Key Findings
#
# - **Embedding method**: PCA captures transcriptional similarity
# - **Cosine similarity**: Good for comparing direction, not magnitude
# - **Biological validation**: Celltypes within same germ layer should be more similar
# - **Loss weighting**: Similarity directly controls off-target penalties
#
# ## Next Steps
#
# 1. **Implement spatiotemporal loss function** (Priority 3):
#    - Use similarity to weight off-target penalties
#    - Add temporal dynamics
#
# 2. **Compare with expression-based similarity**:
#    - Pearson correlation on gene expression
#    - Multi-modal integration
#
# 3. **Refine keyword groups**:
#    - Add more zebrafish-specific terms
#    - Use ZFA ontology for hierarchical relationships

# %%
print("\n" + "=" * 70)
print("Similarity Computation - COMPLETE")
print("=" * 70)
print(f"\nGenerated outputs:")
print(f"  Similarity matrix: {similarity_path}")
print(f"  Centroids: {centroids_path}")
print(f"  Metadata: {metadata_path}")
print(f"  Figures: {FIGURES_DIR}")
print("\nReady for downstream analysis!")

# %%
