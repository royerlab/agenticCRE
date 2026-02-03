# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Gene Similarity Analysis
#
# This notebook analyzes which genes have similar predicted expression patterns from the
# 25,048 genes x 304 celltype-timepoint DanioDecima prediction matrix.
#
# ## Two Parallel Analyses
# 1. **Analysis A (Full)**: All 304 tasks - documents olfactory dominance
# 2. **Analysis B (No Olfactory)**: Excludes olfactory tasks - reveals cleaner tissue-specific modules
#
# ## Methods
# - Gene-wise z-score normalization
# - Pearson correlation for gene-gene similarity
# - Hierarchical clustering with Ward linkage
# - Silhouette score for optimal k selection
# - PCA and UMAP for dimensionality reduction
# - Marker gene validation (myf5, meox1, pax6a)

# %% [markdown]
# ## 1. Setup and Imports

# %%
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score
from scipy.spatial.distance import pdist, squareform
from scipy.cluster.hierarchy import dendrogram, linkage, fcluster
import warnings
warnings.filterwarnings('ignore')

# Try to import UMAP
try:
    from umap import UMAP
    HAS_UMAP = True
except ImportError:
    HAS_UMAP = False
    print("Warning: UMAP not available. Install with: pip install umap-learn")

# Set plotting style
plt.style.use('seaborn-v0_8-whitegrid')
sns.set_palette("husl")

# %% [markdown]
# ## 2. Configuration

# %%
# Paths
PROJECT_ROOT = Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE")
DATA_DIR = PROJECT_ROOT / "results/all_promoters_analysis"
OUTPUT_DIR = DATA_DIR / "similarity_analysis"

# Create output directories
(OUTPUT_DIR / "full_304tasks").mkdir(parents=True, exist_ok=True)
(OUTPUT_DIR / "no_olfactory").mkdir(parents=True, exist_ok=True)

# Analysis parameters
K_RANGE = (5, 25)  # Range of k values to test
SAMPLE_SIZE_FOR_K = 5000  # Subsample for faster k optimization
RANDOM_STATE = 42

# Marker genes for validation
MARKER_GENES = {
    'myf5': 'muscle',
    'meox1': 'somite/paraxial mesoderm',
    'pax6a': 'eye/brain',
    'gata1a': 'hematopoietic',
    'neurod1': 'neuron',
    'sox10': 'neural crest',
    'tbxta': 'notochord/tail bud',
    'hand2': 'heart/lateral mesoderm',
}

print(f"Project root: {PROJECT_ROOT}")
print(f"Output directory: {OUTPUT_DIR}")

# %% [markdown]
# ## 3. Load Data

# %%
def load_data():
    """Load prediction matrix, gene metadata, and task mapping."""
    print("Loading data...")

    # Load predictions
    matrix_file = DATA_DIR / "promoter_activity_matrix.csv"
    predictions = pd.read_csv(matrix_file, index_col=0)
    print(f"  Predictions: {predictions.shape[0]} genes x {predictions.shape[1]} tasks")

    # Load gene metadata
    gene_metadata = pd.read_csv(DATA_DIR / "gene_metadata.csv", index_col=0)
    print(f"  Gene metadata: {gene_metadata.shape}")

    # Load task mapping
    with open(PROJECT_ROOT / "data/task_to_celltype_mapping.json") as f:
        task_mapping = json.load(f)
    print(f"  Task mapping: {len(task_mapping)} tasks")

    return predictions, gene_metadata, task_mapping


predictions, gene_metadata, task_mapping = load_data()

# %%
# Preview data
print("\nPredictions preview:")
print(predictions.iloc[:5, :5])
print("\nGene metadata preview:")
print(gene_metadata.head())

# %% [markdown]
# ## 4. Identify Olfactory Tasks

# %%
def identify_olfactory_tasks(task_mapping, predictions):
    """Identify olfactory-related tasks for exclusion in Analysis B."""
    olfactory_tasks = []
    olfactory_info = []

    for task_idx_str, info in task_mapping.items():
        task_col = f"task_{task_idx_str.zfill(3)}"
        celltype = info['celltype'].lower()

        # Check if olfactory-related
        if 'olfactory' in celltype:
            if task_col in predictions.columns:
                olfactory_tasks.append(task_col)
                olfactory_info.append({
                    'task': task_col,
                    'celltype': info['celltype'],
                    'timepoint': info['timepoint']
                })

    return olfactory_tasks, pd.DataFrame(olfactory_info)


olfactory_tasks, olfactory_df = identify_olfactory_tasks(task_mapping, predictions)
print(f"Found {len(olfactory_tasks)} olfactory tasks:")
print(olfactory_df)

# %%
# Create two versions of the data
matrix_full = predictions.copy()
matrix_no_olfactory = predictions.drop(columns=olfactory_tasks)

print(f"\nAnalysis A (Full): {matrix_full.shape[0]} genes x {matrix_full.shape[1]} tasks")
print(f"Analysis B (No Olfactory): {matrix_no_olfactory.shape[0]} genes x {matrix_no_olfactory.shape[1]} tasks")

# %% [markdown]
# ## 5. Gene-wise Normalization

# %%
def normalize_genes(matrix, method='zscore'):
    """
    Z-score normalize each gene (row) across celltypes.

    This puts all genes on the same scale and emphasizes
    the pattern of activity across celltypes rather than
    absolute activity levels.
    """
    print(f"Normalizing matrix ({method})...")

    if method == 'zscore':
        # Z-score: (x - mean) / std for each gene
        gene_means = matrix.mean(axis=1)
        gene_stds = matrix.std(axis=1)

        # Avoid division by zero
        gene_stds = gene_stds.replace(0, 1)

        normalized = matrix.sub(gene_means, axis=0).div(gene_stds, axis=0)

    elif method == 'minmax':
        # Min-max scale to [0, 1]
        gene_mins = matrix.min(axis=1)
        gene_maxs = matrix.max(axis=1)
        gene_range = gene_maxs - gene_mins
        gene_range = gene_range.replace(0, 1)

        normalized = matrix.sub(gene_mins, axis=0).div(gene_range, axis=0)

    # Remove genes with NaN (constant expression)
    initial_genes = len(normalized)
    normalized = normalized.dropna()
    removed = initial_genes - len(normalized)

    if removed > 0:
        print(f"  Removed {removed} genes with NaN values (constant expression)")

    print(f"  Final matrix: {normalized.shape}")

    return normalized


# Normalize both matrices
matrix_full_norm = normalize_genes(matrix_full)
matrix_no_olfactory_norm = normalize_genes(matrix_no_olfactory)

# %% [markdown]
# ## 6. Find Optimal Number of Clusters

# %%
def find_optimal_k(matrix, k_range=(5, 25), sample_size=5000, method='kmeans'):
    """
    Find optimal number of clusters using silhouette scores.

    Uses subsampling for efficiency on large matrices.
    """
    print(f"\nFinding optimal k (k={k_range[0]} to {k_range[1]})...")

    # Subsample if needed
    if len(matrix) > sample_size:
        print(f"  Subsampling {sample_size} genes for k optimization")
        sample_matrix = matrix.sample(n=sample_size, random_state=RANDOM_STATE)
    else:
        sample_matrix = matrix

    X = sample_matrix.values

    # Test different k values
    silhouette_scores = {}

    for k in range(k_range[0], k_range[1] + 1):
        if method == 'kmeans':
            clusterer = KMeans(n_clusters=k, random_state=RANDOM_STATE, n_init=10)
        else:
            clusterer = AgglomerativeClustering(n_clusters=k, linkage='ward')

        labels = clusterer.fit_predict(X)
        score = silhouette_score(X, labels)
        silhouette_scores[k] = score
        print(f"    k={k}: silhouette = {score:.4f}")

    optimal_k = max(silhouette_scores, key=silhouette_scores.get)
    print(f"\n  Optimal k = {optimal_k} (silhouette = {silhouette_scores[optimal_k]:.4f})")

    return optimal_k, silhouette_scores


# Find optimal k for both analyses
print("=" * 60)
print("ANALYSIS A: Full 304 tasks")
print("=" * 60)
optimal_k_full, scores_full = find_optimal_k(matrix_full_norm, K_RANGE)

print("\n" + "=" * 60)
print("ANALYSIS B: No Olfactory tasks")
print("=" * 60)
optimal_k_no_olf, scores_no_olf = find_optimal_k(matrix_no_olfactory_norm, K_RANGE)

# %%
# Plot silhouette scores comparison
fig, axes = plt.subplots(1, 2, figsize=(14, 5))

# Analysis A
ax1 = axes[0]
k_values = sorted(scores_full.keys())
ax1.plot(k_values, [scores_full[k] for k in k_values], 'o-', linewidth=2, markersize=8)
ax1.axvline(optimal_k_full, color='red', linestyle='--', label=f'Optimal k={optimal_k_full}')
ax1.set_xlabel('Number of Clusters (k)', fontsize=12)
ax1.set_ylabel('Silhouette Score', fontsize=12)
ax1.set_title('Analysis A: Full 304 Tasks', fontsize=14, fontweight='bold')
ax1.legend()
ax1.grid(True, alpha=0.3)

# Analysis B
ax2 = axes[1]
k_values = sorted(scores_no_olf.keys())
ax2.plot(k_values, [scores_no_olf[k] for k in k_values], 'o-', linewidth=2, markersize=8)
ax2.axvline(optimal_k_no_olf, color='red', linestyle='--', label=f'Optimal k={optimal_k_no_olf}')
ax2.set_xlabel('Number of Clusters (k)', fontsize=12)
ax2.set_ylabel('Silhouette Score', fontsize=12)
ax2.set_title('Analysis B: No Olfactory Tasks', fontsize=14, fontweight='bold')
ax2.legend()
ax2.grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig(OUTPUT_DIR / "silhouette_comparison.png", dpi=300, bbox_inches='tight')
plt.show()

print(f"\nSaved: {OUTPUT_DIR / 'silhouette_comparison.png'}")

# %% [markdown]
# ## 7. Perform Clustering

# %%
def perform_clustering(matrix, n_clusters, method='hierarchical'):
    """
    Perform clustering on normalized gene expression matrix.

    Args:
        matrix: normalized DataFrame (genes x tasks)
        n_clusters: number of clusters
        method: 'hierarchical' or 'kmeans'

    Returns:
        cluster_labels: Series mapping gene_id to cluster
    """
    print(f"\nPerforming {method} clustering (k={n_clusters})...")

    X = matrix.values

    if method == 'hierarchical':
        clusterer = AgglomerativeClustering(n_clusters=n_clusters, linkage='ward')
    else:
        clusterer = KMeans(n_clusters=n_clusters, random_state=RANDOM_STATE, n_init=10)

    labels = clusterer.fit_predict(X)
    cluster_labels = pd.Series(labels, index=matrix.index, name='cluster')

    # Print cluster sizes
    cluster_sizes = cluster_labels.value_counts().sort_index()
    print("  Cluster sizes:")
    for cluster_id, size in cluster_sizes.items():
        print(f"    Cluster {cluster_id}: {size} genes ({100*size/len(labels):.1f}%)")

    return cluster_labels


# Cluster both analyses
labels_full = perform_clustering(matrix_full_norm, optimal_k_full)
labels_no_olf = perform_clustering(matrix_no_olfactory_norm, optimal_k_no_olf)

# %% [markdown]
# ## 8. Dimensionality Reduction (PCA + UMAP)

# %%
def compute_pca(matrix, n_components=50):
    """Compute PCA for dimensionality reduction."""
    print(f"\nComputing PCA (n_components={n_components})...")

    pca = PCA(n_components=min(n_components, min(matrix.shape)-1), random_state=RANDOM_STATE)
    pca_result = pca.fit_transform(matrix.values)

    pca_coords = pd.DataFrame(
        pca_result,
        index=matrix.index,
        columns=[f'PC{i+1}' for i in range(pca_result.shape[1])]
    )

    print(f"  Variance explained by first 3 PCs: {pca.explained_variance_ratio_[:3].sum():.2%}")
    print(f"  Variance explained by first 10 PCs: {pca.explained_variance_ratio_[:10].sum():.2%}")

    return pca, pca_coords


def compute_umap(matrix, n_neighbors=15, min_dist=0.1):
    """Compute UMAP projection for visualization."""
    if not HAS_UMAP:
        print("\nSkipping UMAP (not installed)")
        return None

    print("\nComputing UMAP projection...")

    umap = UMAP(n_components=2, random_state=RANDOM_STATE,
                n_neighbors=n_neighbors, min_dist=min_dist)
    umap_result = umap.fit_transform(matrix.values)

    umap_coords = pd.DataFrame(
        umap_result,
        index=matrix.index,
        columns=['UMAP1', 'UMAP2']
    )

    return umap_coords


# %%
# Compute PCA and UMAP for both analyses
print("=" * 60)
print("ANALYSIS A: Full 304 tasks")
print("=" * 60)
pca_full, pca_coords_full = compute_pca(matrix_full_norm)
umap_coords_full = compute_umap(matrix_full_norm)

print("\n" + "=" * 60)
print("ANALYSIS B: No Olfactory tasks")
print("=" * 60)
pca_no_olf, pca_coords_no_olf = compute_pca(matrix_no_olfactory_norm)
umap_coords_no_olf = compute_umap(matrix_no_olfactory_norm)

# %% [markdown]
# ## 9. Visualization: Cluster Projections

# %%
def plot_umap_clusters(umap_coords, cluster_labels, title, output_file, marker_genes_df=None):
    """Plot UMAP projection colored by clusters."""
    if umap_coords is None:
        print(f"Skipping UMAP plot for {title} (UMAP not available)")
        return

    fig, ax = plt.subplots(figsize=(12, 10))

    # Get unique clusters and assign colors
    n_clusters = cluster_labels.nunique()
    colors = plt.cm.tab20(np.linspace(0, 1, n_clusters))

    for i, cluster_id in enumerate(sorted(cluster_labels.unique())):
        cluster_genes = cluster_labels[cluster_labels == cluster_id].index
        cluster_umap = umap_coords.loc[cluster_genes]

        ax.scatter(
            cluster_umap['UMAP1'],
            cluster_umap['UMAP2'],
            c=[colors[i]],
            label=f'Cluster {cluster_id} (n={len(cluster_genes)})',
            alpha=0.5,
            s=3
        )

    # Highlight marker genes if provided
    if marker_genes_df is not None and len(marker_genes_df) > 0:
        for gene_id, row in marker_genes_df.iterrows():
            gene_name = row['gene_name']
            if gene_id in umap_coords.index:
                x, y = umap_coords.loc[gene_id, ['UMAP1', 'UMAP2']]
                ax.scatter(x, y, c='red', s=100, marker='*', edgecolors='black', linewidths=0.5)
                ax.annotate(gene_name, (x, y), fontsize=8, fontweight='bold',
                           xytext=(5, 5), textcoords='offset points')

    ax.set_xlabel('UMAP 1', fontsize=12)
    ax.set_ylabel('UMAP 2', fontsize=12)
    ax.set_title(title, fontsize=14, fontweight='bold')
    ax.legend(bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=8, markerscale=3)

    plt.tight_layout()
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"Saved: {output_file}")


# Find marker genes in metadata
marker_genes_df = gene_metadata[gene_metadata['gene_name'].isin(MARKER_GENES.keys())].copy()
print(f"Found {len(marker_genes_df)} marker genes in dataset:")
print(marker_genes_df[['gene_name']])

# %%
# Plot UMAP for both analyses
plot_umap_clusters(
    umap_coords_full, labels_full,
    'Analysis A: Full 304 Tasks - Gene Clusters',
    OUTPUT_DIR / "full_304tasks/umap_clusters.png",
    marker_genes_df
)

plot_umap_clusters(
    umap_coords_no_olf, labels_no_olf,
    'Analysis B: No Olfactory Tasks - Gene Clusters',
    OUTPUT_DIR / "no_olfactory/umap_clusters.png",
    marker_genes_df
)

# %% [markdown]
# ## 10. Cluster Mean Profiles (Heatmaps)

# %%
def compute_cluster_profiles(matrix, cluster_labels, task_mapping=None):
    """Compute mean expression profile for each cluster."""
    profiles = {}

    for cluster_id in sorted(cluster_labels.unique()):
        cluster_genes = cluster_labels[cluster_labels == cluster_id].index
        cluster_matrix = matrix.loc[cluster_genes]
        profiles[cluster_id] = cluster_matrix.mean(axis=0)

    profile_df = pd.DataFrame(profiles).T
    profile_df.index.name = 'cluster'

    return profile_df


def plot_cluster_profiles_heatmap(profile_df, title, output_file, task_mapping=None):
    """Plot heatmap of cluster mean profiles."""
    fig, ax = plt.subplots(figsize=(20, 10))

    # Create column labels from task mapping if available
    if task_mapping is not None:
        col_labels = []
        for col in profile_df.columns:
            task_idx = col.replace('task_', '')
            if task_idx in task_mapping:
                info = task_mapping[task_idx]
                col_labels.append(f"{info['celltype']}_{info['timepoint']}")
            else:
                col_labels.append(col)
    else:
        col_labels = profile_df.columns.tolist()

    sns.heatmap(
        profile_df.values,
        cmap='RdBu_r',
        center=0,
        xticklabels=col_labels,
        yticklabels=[f'Cluster {i}' for i in profile_df.index],
        cbar_kws={'label': 'Mean Z-score'},
        ax=ax
    )

    ax.set_xlabel('Cell Type - Timepoint', fontsize=12)
    ax.set_ylabel('Cluster', fontsize=12)
    ax.set_title(title, fontsize=14, fontweight='bold')

    plt.xticks(rotation=90, fontsize=6)
    plt.yticks(fontsize=10)

    plt.tight_layout()
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"Saved: {output_file}")


# %%
# Compute and plot cluster profiles
profiles_full = compute_cluster_profiles(matrix_full_norm, labels_full)
profiles_no_olf = compute_cluster_profiles(matrix_no_olfactory_norm, labels_no_olf)

plot_cluster_profiles_heatmap(
    profiles_full,
    'Analysis A: Cluster Mean Profiles (Full 304 Tasks)',
    OUTPUT_DIR / "full_304tasks/cluster_profiles.png",
    task_mapping
)

plot_cluster_profiles_heatmap(
    profiles_no_olf,
    'Analysis B: Cluster Mean Profiles (No Olfactory)',
    OUTPUT_DIR / "no_olfactory/cluster_profiles.png",
    task_mapping
)

# %% [markdown]
# ## 11. Characterize Clusters: Top Celltypes

# %%
def characterize_clusters(matrix, cluster_labels, task_mapping, top_n=5):
    """
    Find dominant celltypes for each cluster.

    Returns DataFrame with cluster characteristics.
    """
    # Map task columns to celltypes
    task_to_celltype = {}
    for task_idx_str, info in task_mapping.items():
        task_col = f"task_{task_idx_str.zfill(3)}"
        if task_col in matrix.columns:
            task_to_celltype[task_col] = info['celltype']

    cluster_info = []

    for cluster_id in sorted(cluster_labels.unique()):
        cluster_genes = cluster_labels[cluster_labels == cluster_id].index
        cluster_matrix = matrix.loc[cluster_genes]

        # Compute mean profile
        mean_profile = cluster_matrix.mean(axis=0)

        # Get top celltypes (by task)
        top_tasks = mean_profile.nlargest(top_n)

        top_celltypes = []
        for task, value in top_tasks.items():
            ct = task_to_celltype.get(task, task)
            top_celltypes.append(f"{ct} ({value:.2f})")

        cluster_info.append({
            'cluster': cluster_id,
            'n_genes': len(cluster_genes),
            'top_celltypes': '; '.join(top_celltypes[:3])
        })

    return pd.DataFrame(cluster_info)


# %%
# Characterize clusters
print("=" * 60)
print("ANALYSIS A: Cluster Characteristics")
print("=" * 60)
cluster_char_full = characterize_clusters(matrix_full_norm, labels_full, task_mapping)
print(cluster_char_full.to_string(index=False))

print("\n" + "=" * 60)
print("ANALYSIS B: Cluster Characteristics")
print("=" * 60)
cluster_char_no_olf = characterize_clusters(matrix_no_olfactory_norm, labels_no_olf, task_mapping)
print(cluster_char_no_olf.to_string(index=False))

# %% [markdown]
# ## 12. Marker Gene Validation

# %%
def validate_marker_genes(cluster_labels, gene_metadata, marker_genes_dict, matrix_norm):
    """
    Check which clusters contain known marker genes and whether they
    cluster with expected gene groups.
    """
    results = []

    for gene_name, expected_tissue in marker_genes_dict.items():
        # Find gene in metadata
        matches = gene_metadata[gene_metadata['gene_name'] == gene_name]

        if len(matches) == 0:
            results.append({
                'gene_name': gene_name,
                'expected_tissue': expected_tissue,
                'gene_id': 'NOT FOUND',
                'cluster': -1,
                'cluster_size': 0
            })
            continue

        gene_id = matches.index[0]

        if gene_id not in cluster_labels.index:
            results.append({
                'gene_name': gene_name,
                'expected_tissue': expected_tissue,
                'gene_id': gene_id,
                'cluster': -1,
                'cluster_size': 0
            })
            continue

        cluster_id = cluster_labels[gene_id]
        cluster_size = (cluster_labels == cluster_id).sum()

        results.append({
            'gene_name': gene_name,
            'expected_tissue': expected_tissue,
            'gene_id': gene_id,
            'cluster': cluster_id,
            'cluster_size': cluster_size
        })

    return pd.DataFrame(results)


# %%
# Validate marker genes in both analyses
print("=" * 60)
print("MARKER GENE VALIDATION")
print("=" * 60)

print("\nAnalysis A (Full 304 tasks):")
marker_validation_full = validate_marker_genes(labels_full, gene_metadata, MARKER_GENES, matrix_full_norm)
print(marker_validation_full.to_string(index=False))

print("\nAnalysis B (No Olfactory):")
marker_validation_no_olf = validate_marker_genes(labels_no_olf, gene_metadata, MARKER_GENES, matrix_no_olfactory_norm)
print(marker_validation_no_olf.to_string(index=False))

# %% [markdown]
# ## 13. Compare Analyses: Cluster Membership Changes

# %%
def compare_cluster_assignments(labels_a, labels_b, gene_metadata):
    """
    Compare how genes change clusters between Analysis A and B.

    Returns:
        - change_stats: summary statistics
        - changed_genes: list of genes that changed clusters
    """
    # Get common genes
    common_genes = labels_a.index.intersection(labels_b.index)

    # Find genes that changed clusters
    changed_mask = labels_a[common_genes] != labels_b[common_genes]
    changed_genes = common_genes[changed_mask]

    n_changed = len(changed_genes)
    pct_changed = 100 * n_changed / len(common_genes)

    print(f"\nCluster membership comparison:")
    print(f"  Common genes: {len(common_genes)}")
    print(f"  Genes that changed cluster: {n_changed} ({pct_changed:.1f}%)")
    print(f"  Genes unchanged: {len(common_genes) - n_changed} ({100-pct_changed:.1f}%)")

    # Create contingency table
    contingency = pd.crosstab(
        labels_a[common_genes],
        labels_b[common_genes],
        rownames=['Analysis_A'],
        colnames=['Analysis_B']
    )

    return {
        'n_common': len(common_genes),
        'n_changed': n_changed,
        'pct_changed': pct_changed,
        'contingency': contingency
    }, changed_genes


comparison_stats, changed_genes = compare_cluster_assignments(labels_full, labels_no_olf, gene_metadata)

# %%
# Plot contingency heatmap
fig, ax = plt.subplots(figsize=(12, 10))

contingency = comparison_stats['contingency']
sns.heatmap(
    contingency,
    annot=True,
    fmt='d',
    cmap='Blues',
    ax=ax
)

ax.set_xlabel('Analysis B: No Olfactory (Cluster)', fontsize=12)
ax.set_ylabel('Analysis A: Full 304 Tasks (Cluster)', fontsize=12)
ax.set_title('Cluster Membership: Analysis A vs Analysis B', fontsize=14, fontweight='bold')

plt.tight_layout()
plt.savefig(OUTPUT_DIR / "cluster_comparison_contingency.png", dpi=300, bbox_inches='tight')
plt.show()

print(f"\nSaved: {OUTPUT_DIR / 'cluster_comparison_contingency.png'}")

# %% [markdown]
# ## 14. Save Results

# %%
def save_cluster_results(cluster_labels, gene_metadata, output_dir, silhouette_scores, profiles):
    """Save all clustering results to files."""
    print(f"\nSaving results to {output_dir}...")

    # 1. Cluster assignments
    assignments = pd.DataFrame({
        'gene_id': cluster_labels.index,
        'cluster': cluster_labels.values
    })
    assignments = assignments.merge(
        gene_metadata[['gene_name']],
        left_on='gene_id',
        right_index=True,
        how='left'
    )
    assignments.to_csv(output_dir / "cluster_assignments.csv", index=False)
    print(f"  Saved: cluster_assignments.csv")

    # 2. Silhouette scores
    scores_df = pd.DataFrame({
        'k': list(silhouette_scores.keys()),
        'silhouette_score': list(silhouette_scores.values())
    })
    scores_df.to_csv(output_dir / "silhouette_scores.csv", index=False)
    print(f"  Saved: silhouette_scores.csv")

    # 3. Cluster profiles
    profiles.to_csv(output_dir / "cluster_mean_profiles.csv")
    print(f"  Saved: cluster_mean_profiles.csv")

    # 4. Individual cluster gene lists
    gene_lists_dir = output_dir / "gene_lists"
    gene_lists_dir.mkdir(exist_ok=True)

    for cluster_id in sorted(cluster_labels.unique()):
        cluster_genes = cluster_labels[cluster_labels == cluster_id].index

        gene_list = pd.DataFrame({
            'gene_id': cluster_genes,
            'gene_name': [gene_metadata.loc[gid, 'gene_name']
                         if gid in gene_metadata.index else 'Unknown'
                         for gid in cluster_genes]
        })

        gene_list.to_csv(gene_lists_dir / f"cluster_{cluster_id:02d}_genes.csv", index=False)

    print(f"  Saved: gene_lists/ directory with {cluster_labels.nunique()} files")


# %%
# Save results for both analyses
save_cluster_results(
    labels_full, gene_metadata,
    OUTPUT_DIR / "full_304tasks",
    scores_full, profiles_full
)

save_cluster_results(
    labels_no_olf, gene_metadata,
    OUTPUT_DIR / "no_olfactory",
    scores_no_olf, profiles_no_olf
)

# Save comparison results
marker_validation_full.to_csv(OUTPUT_DIR / "full_304tasks/marker_gene_validation.csv", index=False)
marker_validation_no_olf.to_csv(OUTPUT_DIR / "no_olfactory/marker_gene_validation.csv", index=False)
comparison_stats['contingency'].to_csv(OUTPUT_DIR / "cluster_contingency_matrix.csv")

print("\nAll results saved!")

# %% [markdown]
# ## 15. Summary

# %%
print("=" * 70)
print(" " * 20 + "GENE SIMILARITY ANALYSIS SUMMARY")
print("=" * 70)

print("\n--- DATA ---")
print(f"Total genes: {len(predictions)}")
print(f"Total tasks: {predictions.shape[1]}")
print(f"Olfactory tasks excluded in Analysis B: {len(olfactory_tasks)}")

print("\n--- ANALYSIS A: Full 304 Tasks ---")
print(f"Optimal clusters: {optimal_k_full}")
print(f"Best silhouette score: {scores_full[optimal_k_full]:.4f}")
print(f"Genes per cluster range: {labels_full.value_counts().min()} - {labels_full.value_counts().max()}")

print("\n--- ANALYSIS B: No Olfactory ---")
print(f"Optimal clusters: {optimal_k_no_olf}")
print(f"Best silhouette score: {scores_no_olf[optimal_k_no_olf]:.4f}")
print(f"Genes per cluster range: {labels_no_olf.value_counts().min()} - {labels_no_olf.value_counts().max()}")

print("\n--- COMPARISON ---")
print(f"Genes that changed cluster: {comparison_stats['n_changed']} ({comparison_stats['pct_changed']:.1f}%)")

print("\n--- OUTPUT FILES ---")
print(f"Results saved to: {OUTPUT_DIR}")
print("  - full_304tasks/: Analysis A results")
print("  - no_olfactory/: Analysis B results")
print("  - silhouette_comparison.png")
print("  - cluster_comparison_contingency.png")

print("\n" + "=" * 70)
print("Analysis complete!")
print("=" * 70)

# %% [markdown]
# ## 16. Optional: Gene-Gene Correlation Sample

# %%
def plot_correlation_sample(matrix, n_sample=500, output_file=None):
    """
    Plot a sample of the gene-gene correlation matrix.

    Full correlation matrix is too large to visualize, so we sample.
    """
    print(f"\nPlotting gene-gene correlation sample (n={n_sample})...")

    # Random sample of genes
    sample_genes = np.random.choice(matrix.index, size=min(n_sample, len(matrix)), replace=False)
    sample_matrix = matrix.loc[sample_genes]

    # Compute Pearson correlation
    corr_matrix = sample_matrix.T.corr()

    fig, ax = plt.subplots(figsize=(12, 10))

    sns.heatmap(
        corr_matrix,
        cmap='RdBu_r',
        center=0,
        vmin=-1, vmax=1,
        xticklabels=False,
        yticklabels=False,
        cbar_kws={'label': 'Pearson Correlation'},
        ax=ax
    )

    ax.set_xlabel(f'Genes (n={n_sample} sample)', fontsize=12)
    ax.set_ylabel(f'Genes (n={n_sample} sample)', fontsize=12)
    ax.set_title('Gene-Gene Correlation (Sample)', fontsize=14, fontweight='bold')

    plt.tight_layout()

    if output_file:
        plt.savefig(output_file, dpi=300, bbox_inches='tight')
        print(f"Saved: {output_file}")

    plt.show()


# Plot correlation samples for both analyses
plot_correlation_sample(
    matrix_full_norm,
    n_sample=500,
    output_file=OUTPUT_DIR / "full_304tasks/gene_correlation_sample.png"
)

plot_correlation_sample(
    matrix_no_olfactory_norm,
    n_sample=500,
    output_file=OUTPUT_DIR / "no_olfactory/gene_correlation_sample.png"
)
