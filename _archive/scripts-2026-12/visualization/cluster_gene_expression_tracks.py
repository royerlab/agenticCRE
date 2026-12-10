#!/usr/bin/env python3
"""
Clustering analysis on full 304 celltype-timepoint tracks (no temporal aggregation).

This script clusters genes based on their expression patterns across all 304
celltype-timepoint combinations, preserving temporal dynamics.

Usage:
    python scripts/cluster_gene_expression_tracks.py \
        --input results/all_promoters_analysis \
        --output results/all_promoters_analysis/cluster-tracks \
        --n_clusters 15 \
        --normalization zscore

Author: Claude Code & Computational Biology Team
Date: 2025-12-16
"""

import argparse
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
from sklearn.cluster import KMeans, AgglomerativeClustering
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score
from scipy.cluster.hierarchy import dendrogram, linkage
from scipy.spatial.distance import pdist
import warnings
warnings.filterwarnings('ignore')

# Try to import UMAP (optional)
try:
    from umap import UMAP
    HAS_UMAP = True
except ImportError:
    HAS_UMAP = False
    print("Warning: UMAP not available. Install with: pip install umap-learn")


def load_data(input_dir):
    """
    Load prediction matrix and metadata.

    Returns:
        predictions: DataFrame (genes × 304 tasks)
        gene_metadata: DataFrame with gene annotations
        task_mapping: dict mapping task indices to celltype/timepoint
    """
    print("Loading data...")

    # Load predictions
    matrix_file = Path(input_dir) / "promoter_activity_matrix.csv"
    predictions = pd.read_csv(matrix_file, index_col=0)
    print(f"  Loaded predictions: {predictions.shape}")

    # Load gene metadata
    gene_metadata = pd.read_csv(Path(input_dir) / "gene_metadata.csv", index_col=0)
    print(f"  Loaded gene metadata: {gene_metadata.shape}")

    # Load task mapping
    with open("data/task_to_celltype_mapping.json") as f:
        task_mapping = json.load(f)
    print(f"  Loaded task mapping: {len(task_mapping)} tasks")

    return predictions, gene_metadata, task_mapping


def normalize_matrix(matrix, method='zscore'):
    """
    Normalize gene expression matrix.

    Args:
        matrix: DataFrame (genes × tasks)
        method: 'zscore', 'minmax', or 'none'

    Returns:
        Normalized DataFrame
    """
    print(f"\nNormalizing matrix using {method}...")

    if method == 'none':
        return matrix

    elif method == 'zscore':
        # Z-score normalize each gene (row-wise)
        scaler = StandardScaler()
        normalized = scaler.fit_transform(matrix.T).T
        result = pd.DataFrame(normalized, index=matrix.index, columns=matrix.columns)

        # Check for NaN values
        nan_count = result.isna().sum().sum()
        if nan_count > 0:
            print(f"  Warning: {nan_count} NaN values after normalization")

        return result

    elif method == 'minmax':
        # Min-max scale each gene to [0, 1]
        normalized = (matrix.T - matrix.min(axis=1)) / (matrix.max(axis=1) - matrix.min(axis=1))
        return normalized.T

    else:
        raise ValueError(f"Unknown normalization method: {method}")


def clean_matrix(matrix):
    """
    Remove genes with NaN or infinite values.

    Returns:
        Cleaned DataFrame
    """
    print("\nCleaning matrix...")

    initial_genes = len(matrix)

    # Remove genes with any NaN values
    matrix_clean = matrix.dropna()

    # Remove genes with infinite values
    matrix_clean = matrix_clean[~np.isinf(matrix_clean).any(axis=1)]

    removed_genes = initial_genes - len(matrix_clean)

    if removed_genes > 0:
        print(f"  Removed {removed_genes} genes with NaN or infinite values")
        print(f"  Remaining genes: {len(matrix_clean)}")
    else:
        print(f"  No genes removed (all {initial_genes} genes are clean)")

    return matrix_clean


def find_optimal_k(matrix, k_range=(5, 30), sample_size=5000):
    """
    Find optimal number of clusters using silhouette scores.

    Args:
        matrix: DataFrame (genes × tasks)
        k_range: tuple (min_k, max_k)
        sample_size: subsample for faster computation

    Returns:
        optimal_k: int
        silhouette_scores: dict {k: score}
    """
    print(f"\nFinding optimal k (testing k={k_range[0]} to {k_range[1]})...")

    # Subsample if matrix is large
    if len(matrix) > sample_size:
        print(f"  Subsampling {sample_size} genes for k optimization")
        sample_matrix = matrix.sample(n=sample_size, random_state=42)
    else:
        sample_matrix = matrix

    X = sample_matrix.values

    # Compute silhouette scores for different k
    silhouette_scores = {}
    for k in range(k_range[0], k_range[1] + 1):
        kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = kmeans.fit_predict(X)
        score = silhouette_score(X, labels)
        silhouette_scores[k] = score
        print(f"  k={k}: silhouette score = {score:.4f}")

    optimal_k = max(silhouette_scores, key=silhouette_scores.get)
    print(f"  Optimal k = {optimal_k} (silhouette score = {silhouette_scores[optimal_k]:.4f})")

    return optimal_k, silhouette_scores


def perform_clustering(matrix, n_clusters, method='hierarchical'):
    """
    Perform clustering on gene expression matrix.

    Args:
        matrix: DataFrame (genes × tasks)
        n_clusters: number of clusters
        method: 'hierarchical' or 'kmeans'

    Returns:
        cluster_labels: pandas Series (gene_id → cluster)
    """
    print(f"\nPerforming {method} clustering (k={n_clusters})...")

    X = matrix.values

    if method == 'hierarchical':
        clustering = AgglomerativeClustering(
            n_clusters=n_clusters,
            linkage='ward'
        )
        labels = clustering.fit_predict(X)

    elif method == 'kmeans':
        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        labels = kmeans.fit_predict(X)

    else:
        raise ValueError(f"Unknown clustering method: {method}")

    cluster_labels = pd.Series(labels, index=matrix.index, name='cluster')

    # Print cluster sizes
    cluster_sizes = cluster_labels.value_counts().sort_index()
    print(f"  Cluster sizes:")
    for cluster_id, size in cluster_sizes.items():
        print(f"    Cluster {cluster_id}: {size} genes")

    return cluster_labels


def compute_pca(matrix, n_components=50):
    """
    Compute PCA for dimensionality reduction.

    Returns:
        pca: fitted PCA object
        pca_coords: DataFrame (genes × PCs)
    """
    print(f"\nComputing PCA (n_components={n_components})...")

    pca = PCA(n_components=n_components, random_state=42)
    pca_result = pca.fit_transform(matrix.values)

    pca_coords = pd.DataFrame(
        pca_result,
        index=matrix.index,
        columns=[f'PC{i+1}' for i in range(n_components)]
    )

    print(f"  Variance explained by first 3 PCs: "
          f"{pca.explained_variance_ratio_[:3].sum():.2%}")

    return pca, pca_coords


def compute_umap(matrix, cluster_labels):
    """
    Compute UMAP projection for visualization.

    Returns:
        umap_coords: DataFrame (genes × [UMAP1, UMAP2])
    """
    if not HAS_UMAP:
        print("\nSkipping UMAP (not installed)")
        return None

    print("\nComputing UMAP projection...")

    umap = UMAP(n_components=2, random_state=42, n_neighbors=15, min_dist=0.1)
    umap_result = umap.fit_transform(matrix.values)

    umap_coords = pd.DataFrame(
        umap_result,
        index=matrix.index,
        columns=['UMAP1', 'UMAP2']
    )

    return umap_coords


def plot_silhouette_scores(silhouette_scores, optimal_k, output_file):
    """Plot silhouette scores vs. k."""
    fig, ax = plt.subplots(figsize=(8, 5))

    k_values = sorted(silhouette_scores.keys())
    scores = [silhouette_scores[k] for k in k_values]

    ax.plot(k_values, scores, 'o-', linewidth=2, markersize=8)
    ax.axvline(optimal_k, color='red', linestyle='--',
               label=f'Optimal k={optimal_k}')

    ax.set_xlabel('Number of Clusters (k)', fontsize=12)
    ax.set_ylabel('Silhouette Score', fontsize=12)
    ax.set_title('Optimal Number of Clusters (Full 304 Tasks)', fontsize=14, fontweight='bold')
    ax.legend()
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"  Saved: {output_file}")


def plot_clustered_heatmap(matrix, cluster_labels, task_mapping, output_file, max_genes=500):
    """
    Plot clustered heatmap with genes grouped by cluster.

    Args:
        max_genes: maximum number of genes to show (subsample if needed)
    """
    print("\nGenerating clustered heatmap...")

    # Sort genes by cluster
    sorted_genes = cluster_labels.sort_values().index
    sorted_matrix = matrix.loc[sorted_genes]

    # Subsample if too many genes
    if len(sorted_matrix) > max_genes:
        print(f"  Subsampling {max_genes} genes for visualization")
        # Sample proportionally from each cluster
        sampled_genes = []
        for cluster_id in sorted(cluster_labels.unique()):
            cluster_genes = cluster_labels[cluster_labels == cluster_id].index
            n_sample = int(max_genes * len(cluster_genes) / len(cluster_labels))
            n_sample = max(1, n_sample)  # At least 1 gene per cluster
            sampled = np.random.choice(cluster_genes, size=min(n_sample, len(cluster_genes)),
                                       replace=False)
            sampled_genes.extend(sampled)
        sorted_matrix = sorted_matrix.loc[sampled_genes]

    # Create task labels (celltype@timepoint)
    task_labels = []
    for col in sorted_matrix.columns:
        task_idx = col.replace('task_', '')
        if task_idx in task_mapping:
            info = task_mapping[task_idx]
            label = f"{info['celltype'][:20]}@{info['timepoint']}"
            task_labels.append(label)
        else:
            task_labels.append(col)

    # Create heatmap
    fig, ax = plt.subplots(figsize=(20, 12))

    sns.heatmap(
        sorted_matrix,
        cmap='viridis',
        cbar_kws={'label': 'Normalized Activity'},
        xticklabels=False,  # Too many tasks to show
        yticklabels=False,  # Too many genes to show
        ax=ax
    )

    ax.set_xlabel('Celltype-Timepoint Tasks (304 total)', fontsize=12)
    ax.set_ylabel(f'Genes (n={len(sorted_matrix)})', fontsize=12)
    ax.set_title('Clustered Gene Expression Heatmap (Full Temporal Tracks)',
                 fontsize=14, fontweight='bold')

    plt.tight_layout()
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"  Saved: {output_file}")


def plot_cluster_profiles(matrix, cluster_labels, task_mapping, output_file):
    """Plot mean expression profile for each cluster across 304 tasks."""
    print("\nGenerating cluster profiles...")

    n_clusters = cluster_labels.nunique()

    fig, axes = plt.subplots(
        nrows=(n_clusters + 2) // 3,
        ncols=3,
        figsize=(18, 4 * ((n_clusters + 2) // 3))
    )
    axes = axes.flatten()

    # Create task labels
    task_labels = []
    task_timepoints = []
    for col in matrix.columns:
        task_idx = col.replace('task_', '')
        if task_idx in task_mapping:
            info = task_mapping[task_idx]
            task_labels.append(f"{info['celltype'][:15]}")
            task_timepoints.append(info['timepoint'])
        else:
            task_labels.append(col)
            task_timepoints.append('?')

    for cluster_id in sorted(cluster_labels.unique()):
        cluster_genes = cluster_labels[cluster_labels == cluster_id].index
        cluster_matrix = matrix.loc[cluster_genes]

        # Compute mean and std
        mean_profile = cluster_matrix.mean(axis=0)
        std_profile = cluster_matrix.std(axis=0)

        ax = axes[cluster_id]
        x = np.arange(len(mean_profile))

        ax.plot(x, mean_profile, '-', linewidth=1, alpha=0.7)
        ax.fill_between(x, mean_profile - std_profile, mean_profile + std_profile,
                         alpha=0.2)

        ax.set_title(f'Cluster {cluster_id} (n={len(cluster_genes)})',
                     fontweight='bold')
        ax.set_xlabel('Task Index (304 celltype-timepoint combinations)')
        ax.set_ylabel('Normalized Activity')
        ax.grid(True, alpha=0.3)

    # Hide unused subplots
    for i in range(n_clusters, len(axes)):
        axes[i].axis('off')

    plt.tight_layout()
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"  Saved: {output_file}")


def plot_umap_projection(umap_coords, cluster_labels, output_file):
    """Plot UMAP projection colored by clusters."""
    if umap_coords is None:
        return

    print("\nGenerating UMAP plot...")

    fig, ax = plt.subplots(figsize=(10, 8))

    for cluster_id in sorted(cluster_labels.unique()):
        cluster_genes = cluster_labels[cluster_labels == cluster_id].index
        cluster_umap = umap_coords.loc[cluster_genes]

        ax.scatter(
            cluster_umap['UMAP1'],
            cluster_umap['UMAP2'],
            label=f'Cluster {cluster_id}',
            alpha=0.6,
            s=5
        )

    ax.set_xlabel('UMAP 1', fontsize=12)
    ax.set_ylabel('UMAP 2', fontsize=12)
    ax.set_title('UMAP Projection (Full 304 Temporal Tracks)',
                 fontsize=14, fontweight='bold')
    ax.legend(bbox_to_anchor=(1.05, 1), loc='upper left', fontsize=8)
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"  Saved: {output_file}")


def plot_pca_variance(pca, output_file):
    """Plot PCA variance explained."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4))

    # Variance explained per PC
    ax1.bar(range(1, min(51, len(pca.explained_variance_ratio_) + 1)),
            pca.explained_variance_ratio_[:50])
    ax1.set_xlabel('Principal Component', fontsize=12)
    ax1.set_ylabel('Variance Explained', fontsize=12)
    ax1.set_title('Variance Explained per PC', fontweight='bold')
    ax1.grid(True, alpha=0.3)

    # Cumulative variance explained
    cumsum = np.cumsum(pca.explained_variance_ratio_)
    ax2.plot(range(1, len(cumsum) + 1), cumsum, 'o-', linewidth=2)
    ax2.axhline(0.8, color='red', linestyle='--', label='80% variance')
    ax2.axhline(0.9, color='orange', linestyle='--', label='90% variance')
    ax2.set_xlabel('Number of Components', fontsize=12)
    ax2.set_ylabel('Cumulative Variance Explained', fontsize=12)
    ax2.set_title('Cumulative Variance Explained', fontweight='bold')
    ax2.legend()
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()

    print(f"  Saved: {output_file}")


def identify_marker_genes(matrix, cluster_labels, gene_metadata, top_n=50):
    """
    Identify marker genes for each cluster.

    Marker genes are defined as genes with highest specificity score:
        specificity = (mean_in_cluster - mean_out_cluster) / std_out_cluster

    Returns:
        DataFrame with columns: cluster, gene_id, gene_name, specificity_score
    """
    print(f"\nIdentifying marker genes (top {top_n} per cluster)...")

    marker_genes_list = []

    for cluster_id in sorted(cluster_labels.unique()):
        cluster_genes = cluster_labels[cluster_labels == cluster_id].index
        other_genes = cluster_labels[cluster_labels != cluster_id].index

        # Compute specificity for each task
        cluster_matrix = matrix.loc[cluster_genes]
        other_matrix = matrix.loc[other_genes]

        mean_in_cluster = cluster_matrix.mean(axis=0)
        mean_out_cluster = other_matrix.mean(axis=0)
        std_out_cluster = other_matrix.std(axis=0)

        # Compute gene-level specificity (max across tasks)
        for gene_id in cluster_genes:
            gene_values = matrix.loc[gene_id]
            specificity = ((gene_values - mean_out_cluster) / (std_out_cluster + 1e-6)).max()

            gene_name = gene_metadata.loc[gene_id, 'gene_name'] if gene_id in gene_metadata.index else 'Unknown'

            marker_genes_list.append({
                'cluster': cluster_id,
                'gene_id': gene_id,
                'gene_name': gene_name,
                'specificity_score': specificity
            })

    marker_genes_df = pd.DataFrame(marker_genes_list)

    # Get top N per cluster
    top_markers = marker_genes_df.groupby('cluster').apply(
        lambda x: x.nlargest(top_n, 'specificity_score')
    ).reset_index(drop=True)

    return top_markers


def characterize_clusters(matrix, cluster_labels, task_mapping):
    """
    Characterize each cluster by finding dominant tasks.

    Returns:
        DataFrame with cluster characteristics
    """
    print("\nCharacterizing clusters...")

    cluster_info = []

    for cluster_id in sorted(cluster_labels.unique()):
        cluster_genes = cluster_labels[cluster_labels == cluster_id].index
        cluster_matrix = matrix.loc[cluster_genes]

        # Compute mean profile
        mean_profile = cluster_matrix.mean(axis=0)

        # Find top 5 tasks
        top_tasks = mean_profile.nlargest(5)

        # Get task info
        top_task_info = []
        for task_col in top_tasks.index:
            task_idx = task_col.replace('task_', '')
            if task_idx in task_mapping:
                info = task_mapping[task_idx]
                top_task_info.append(f"{info['celltype']}@{info['timepoint']}")
            else:
                top_task_info.append(task_col)

        cluster_info.append({
            'cluster': cluster_id,
            'n_genes': len(cluster_genes),
            'top_task_1': top_task_info[0] if len(top_task_info) > 0 else '',
            'top_task_2': top_task_info[1] if len(top_task_info) > 1 else '',
            'top_task_3': top_task_info[2] if len(top_task_info) > 2 else '',
            'top_task_4': top_task_info[3] if len(top_task_info) > 3 else '',
            'top_task_5': top_task_info[4] if len(top_task_info) > 4 else '',
        })

    cluster_info_df = pd.DataFrame(cluster_info)

    return cluster_info_df


def export_results(cluster_labels, marker_genes, cluster_info, output_dir, gene_metadata):
    """Export clustering results to files."""
    print("\nExporting results...")

    # 1. Cluster assignments
    cluster_assignments = pd.DataFrame({
        'gene_id': cluster_labels.index,
        'cluster': cluster_labels.values
    })
    # Add gene names
    cluster_assignments = cluster_assignments.merge(
        gene_metadata[['gene_name']],
        left_on='gene_id',
        right_index=True,
        how='left'
    )

    assignments_file = output_dir / "cluster_assignments.csv"
    cluster_assignments.to_csv(assignments_file, index=False)
    print(f"  Saved: {assignments_file}")

    # 2. Marker genes
    marker_file = output_dir / "cluster_marker_genes.csv"
    marker_genes.to_csv(marker_file, index=False)
    print(f"  Saved: {marker_file}")

    # 3. Cluster metadata
    metadata_file = output_dir / "cluster_metadata.csv"
    cluster_info.to_csv(metadata_file, index=False)
    print(f"  Saved: {metadata_file}")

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

        list_file = gene_lists_dir / f"cluster_{cluster_id:02d}_genes.txt"
        gene_list.to_csv(list_file, index=False, sep='\t')

    print(f"  Saved gene lists to: {gene_lists_dir}")


def main():
    parser = argparse.ArgumentParser(
        description="Cluster genes using full 304 temporal tracks (no aggregation)"
    )
    parser.add_argument(
        '--input',
        default='results/all_promoters_analysis',
        help='Input directory with prediction matrix'
    )
    parser.add_argument(
        '--output',
        default='results/all_promoters_analysis/cluster-tracks',
        help='Output directory for clustering results'
    )
    parser.add_argument(
        '--n_clusters',
        type=int,
        default=None,
        help='Number of clusters (if None, will find optimal k)'
    )
    parser.add_argument(
        '--normalization',
        choices=['zscore', 'minmax', 'none'],
        default='zscore',
        help='Normalization method'
    )
    parser.add_argument(
        '--clustering_method',
        choices=['hierarchical', 'kmeans'],
        default='hierarchical',
        help='Clustering algorithm'
    )
    parser.add_argument(
        '--find_optimal_k',
        action='store_true',
        help='Find optimal k using silhouette scores'
    )

    args = parser.parse_args()

    # Create output directory
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 80)
    print(" " * 20 + "GENE EXPRESSION CLUSTERING (FULL TRACKS)")
    print("=" * 80)
    print(f"\nInput: {args.input}")
    print(f"Output: {output_dir}")
    print(f"Normalization: {args.normalization}")
    print(f"Clustering method: {args.clustering_method}")
    print(f"Features: 304 celltype-timepoint tasks (no aggregation)")

    # Load data
    predictions, gene_metadata, task_mapping = load_data(args.input)

    # Use full matrix (no aggregation)
    print(f"\nUsing full matrix: {predictions.shape[0]} genes × {predictions.shape[1]} tasks")

    # Normalize
    normalized_matrix = normalize_matrix(predictions, method=args.normalization)

    # Clean matrix (remove NaN/inf)
    normalized_matrix = clean_matrix(normalized_matrix)

    # Find optimal k if requested
    if args.find_optimal_k or args.n_clusters is None:
        optimal_k, silhouette_scores = find_optimal_k(normalized_matrix)

        # Plot silhouette scores
        plot_silhouette_scores(
            silhouette_scores,
            optimal_k,
            output_dir / "silhouette_scores.png"
        )

        if args.n_clusters is None:
            args.n_clusters = optimal_k

    print(f"\nUsing n_clusters = {args.n_clusters}")

    # Perform clustering
    cluster_labels = perform_clustering(
        normalized_matrix,
        n_clusters=args.n_clusters,
        method=args.clustering_method
    )

    # Compute PCA
    pca, pca_coords = compute_pca(normalized_matrix)
    plot_pca_variance(pca, output_dir / "pca_variance.png")

    # Compute UMAP
    umap_coords = compute_umap(normalized_matrix, cluster_labels)

    # Generate visualizations
    plot_clustered_heatmap(
        normalized_matrix,
        cluster_labels,
        task_mapping,
        output_dir / "clustered_heatmap.png"
    )

    plot_cluster_profiles(
        normalized_matrix,
        cluster_labels,
        task_mapping,
        output_dir / "cluster_profiles.png"
    )

    plot_umap_projection(
        umap_coords,
        cluster_labels,
        output_dir / "umap_projection.png"
    )

    # Characterize clusters
    marker_genes = identify_marker_genes(
        normalized_matrix,
        cluster_labels,
        gene_metadata,
        top_n=50
    )

    cluster_info = characterize_clusters(
        normalized_matrix,
        cluster_labels,
        task_mapping
    )

    # Export results
    export_results(
        cluster_labels,
        marker_genes,
        cluster_info,
        output_dir,
        gene_metadata
    )

    print("\n" + "=" * 80)
    print(" " * 25 + "CLUSTERING COMPLETE")
    print("=" * 80)
    print(f"\nResults saved to: {output_dir}")
    print(f"\nKey outputs:")
    print(f"  - cluster_assignments.csv: Gene-to-cluster mapping")
    print(f"  - cluster_marker_genes.csv: Top marker genes per cluster")
    print(f"  - cluster_metadata.csv: Cluster characteristics")
    print(f"  - clustered_heatmap.png: Main visualization")
    print(f"  - cluster_profiles.png: Mean profiles per cluster")
    print(f"  - umap_projection.png: UMAP visualization")
    print(f"  - gene_lists/: Individual gene lists per cluster")
    print(f"\nNote: This analysis uses all 304 celltype-timepoint tracks")
    print(f"      (preserves temporal dynamics, unlike cluster-celltypes)")


if __name__ == "__main__":
    main()
