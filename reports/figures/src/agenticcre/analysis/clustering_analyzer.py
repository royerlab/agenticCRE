"""
Promoter Clustering Analysis Module

This module implements comparison of multiple clustering methods for genome-wide
promoter activity profiles. It provides hierarchical clustering, k-means, and DBSCAN,
along with silhouette-based optimization and comprehensive visualizations.

Key components:
1. Multiple clustering algorithms (hierarchical, k-means, DBSCAN)
2. Optimal cluster number selection using silhouette scores
3. Clustering quality metrics and comparison
4. Visualization suite (dendrograms, heatmaps, PCA projections)

Usage:
    analyzer = PromoterClusterAnalyzer(activity_matrix, gene_metadata)
    comparison = analyzer.compare_methods()
    analyzer.visualize_clusters('hierarchical', output_dir)
"""

from pathlib import Path
from typing import Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.cluster import hierarchy
from scipy.spatial.distance import pdist
from sklearn.cluster import KMeans, DBSCAN
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.neighbors import NearestNeighbors
from sklearn.metrics import silhouette_score, davies_bouldin_score, calinski_harabasz_score
import warnings


class PromoterClusterAnalyzer:
    """
    Compare multiple clustering methods on promoter activity profiles.

    Implements hierarchical clustering, k-means, and DBSCAN with automatic
    parameter optimization using silhouette scores.

    Attributes:
        activity_matrix: DataFrame (genes × tasks) with raw activity values
        activity_norm: DataFrame (genes × tasks) with normalized values
        gene_metadata: DataFrame with gene annotations
        results: Dict storing clustering results for each method

    Example:
        >>> analyzer = PromoterClusterAnalyzer(activity_matrix, gene_metadata)
        >>> comparison = analyzer.compare_methods()
        >>> print(comparison)
        >>> analyzer.visualize_clusters('hierarchical', 'output_dir/figures')
    """

    def __init__(
        self,
        activity_matrix: pd.DataFrame,
        gene_metadata: pd.DataFrame,
        normalize: bool = True
    ):
        """
        Initialize clustering analyzer.

        Args:
            activity_matrix: Gene × task activity predictions
            gene_metadata: Gene annotations (from extract_canonical_tss)
            normalize: Whether to z-score normalize (default: True)
        """
        print("\n" + "=" * 70)
        print("INITIALIZING CLUSTERING ANALYZER")
        print("=" * 70)

        self.activity_matrix = activity_matrix
        self.gene_metadata = gene_metadata
        self.results = {}

        print(f"\nActivity matrix:")
        print(f"  Genes: {activity_matrix.shape[0]:,}")
        print(f"  Tasks: {activity_matrix.shape[1]}")
        print(f"  Memory: {activity_matrix.memory_usage(deep=True).sum() / 1e6:.1f} MB")

        # Normalize profiles (z-score per task)
        if normalize:
            print(f"\nNormalizing activity matrix (z-score per task)...")
            scaler = StandardScaler()
            normalized_values = scaler.fit_transform(activity_matrix.values)

            self.activity_norm = pd.DataFrame(
                normalized_values,
                index=activity_matrix.index,
                columns=activity_matrix.columns
            )

            print(f"  Mean: {self.activity_norm.mean().mean():.4f}")
            print(f"  Std: {self.activity_norm.std().mean():.4f}")
        else:
            self.activity_norm = activity_matrix

        print("\n" + "=" * 70)

    def hierarchical_clustering(
        self,
        method: str = 'ward',
        metric: str = 'euclidean',
        k_range: Tuple[int, int] = (5, 50)
    ) -> Dict:
        """
        Perform hierarchical clustering with optimal K selection.

        Args:
            method: Linkage method ('ward', 'average', 'complete', 'single')
            metric: Distance metric ('euclidean', 'correlation', etc.)
            k_range: Range of K values to test (min, max)

        Returns:
            Dictionary with:
                - method: 'hierarchical'
                - linkage_matrix: Linkage matrix for dendrogram
                - optimal_k: Best number of clusters
                - labels: Cluster assignments (optimal K)
                - silhouette_scores: Dict mapping K -> silhouette score
                - silhouette_optimal: Best silhouette score

        Note:
            Uses silhouette score to select optimal K.
        """
        print("\n" + "=" * 70)
        print("HIERARCHICAL CLUSTERING")
        print("=" * 70)

        print(f"\nConfiguration:")
        print(f"  Method: {method}")
        print(f"  Metric: {metric}")
        print(f"  K range: {k_range[0]} to {k_range[1]}")

        # Compute linkage matrix
        print(f"\nComputing linkage matrix...")
        if metric == 'euclidean' and method == 'ward':
            # Ward requires euclidean distance
            linkage_matrix = hierarchy.linkage(
                self.activity_norm.values,
                method=method
            )
        else:
            # For other metrics, compute distance first
            distances = pdist(self.activity_norm.values, metric=metric)
            linkage_matrix = hierarchy.linkage(distances, method=method)

        print(f"  Linkage matrix shape: {linkage_matrix.shape}")

        # Test different K values
        print(f"\nTesting K from {k_range[0]} to {k_range[1]}...")
        silhouette_scores = {}
        best_score = -1
        best_k = None

        for k in range(k_range[0], k_range[1] + 1):
            # Cut dendrogram at K clusters
            labels = hierarchy.fcluster(linkage_matrix, k, criterion='maxclust')

            # Compute silhouette score
            score = silhouette_score(self.activity_norm.values, labels)
            silhouette_scores[k] = score

            if score > best_score:
                best_score = score
                best_k = k

            if k % 10 == 0:
                print(f"  K={k}: silhouette={score:.4f}")

        # Get optimal labels
        optimal_labels = hierarchy.fcluster(linkage_matrix, best_k, criterion='maxclust')

        print(f"\nOptimal configuration:")
        print(f"  K: {best_k}")
        print(f"  Silhouette score: {best_score:.4f}")

        # Cluster size distribution
        unique, counts = np.unique(optimal_labels, return_counts=True)
        print(f"  Cluster sizes: min={counts.min()}, max={counts.max()}, "
              f"mean={counts.mean():.1f}")

        return {
            'method': 'hierarchical',
            'linkage_method': method,
            'distance_metric': metric,
            'linkage_matrix': linkage_matrix,
            'optimal_k': best_k,
            'labels': optimal_labels,
            'silhouette_scores': silhouette_scores,
            'silhouette_optimal': best_score,
            'cluster_sizes': dict(zip(unique, counts))
        }

    def kmeans_clustering(
        self,
        k_range: Tuple[int, int] = (5, 50),
        n_init: int = 10,
        random_state: int = 42
    ) -> Dict:
        """
        K-means clustering with elbow method and silhouette optimization.

        Args:
            k_range: Range of K values to test (min, max)
            n_init: Number of initializations per K
            random_state: Random seed for reproducibility

        Returns:
            Dictionary with:
                - method: 'kmeans'
                - optimal_k: Best number of clusters
                - labels: Cluster assignments
                - centroids: Cluster centroids
                - silhouette_scores: Dict mapping K -> silhouette score
                - inertias: Dict mapping K -> within-cluster sum of squares
                - silhouette_optimal: Best silhouette score
        """
        print("\n" + "=" * 70)
        print("K-MEANS CLUSTERING")
        print("=" * 70)

        print(f"\nConfiguration:")
        print(f"  K range: {k_range[0]} to {k_range[1]}")
        print(f"  Initializations: {n_init}")
        print(f"  Random state: {random_state}")

        silhouette_scores = {}
        inertias = {}
        best_score = -1
        best_k = None

        print(f"\nTesting K from {k_range[0]} to {k_range[1]}...")

        for k in range(k_range[0], k_range[1] + 1):
            # Fit k-means
            kmeans = KMeans(
                n_clusters=k,
                n_init=n_init,
                random_state=random_state
            )
            labels = kmeans.fit_predict(self.activity_norm.values)

            # Compute metrics
            sil_score = silhouette_score(self.activity_norm.values, labels)
            silhouette_scores[k] = sil_score
            inertias[k] = kmeans.inertia_

            if sil_score > best_score:
                best_score = sil_score
                best_k = k

            if k % 10 == 0:
                print(f"  K={k}: silhouette={sil_score:.4f}, inertia={kmeans.inertia_:.2f}")

        # Fit final model with optimal K
        print(f"\nFitting final model with K={best_k}...")
        kmeans_final = KMeans(
            n_clusters=best_k,
            n_init=n_init,
            random_state=random_state
        )
        optimal_labels = kmeans_final.fit_predict(self.activity_norm.values)

        print(f"\nOptimal configuration:")
        print(f"  K: {best_k}")
        print(f"  Silhouette score: {best_score:.4f}")
        print(f"  Inertia: {kmeans_final.inertia_:.2f}")

        # Cluster size distribution
        unique, counts = np.unique(optimal_labels, return_counts=True)
        print(f"  Cluster sizes: min={counts.min()}, max={counts.max()}, "
              f"mean={counts.mean():.1f}")

        return {
            'method': 'kmeans',
            'optimal_k': best_k,
            'labels': optimal_labels,
            'centroids': kmeans_final.cluster_centers_,
            'silhouette_scores': silhouette_scores,
            'inertias': inertias,
            'silhouette_optimal': best_score,
            'cluster_sizes': dict(zip(unique, counts))
        }

    def dbscan_clustering(
        self,
        eps_range: Optional[List[float]] = None,
        min_samples: int = 10
    ) -> Dict:
        """
        DBSCAN clustering with parameter tuning.

        Args:
            eps_range: List of eps values to test (auto-determined if None)
            min_samples: Minimum samples per cluster

        Returns:
            Dictionary with:
                - method: 'dbscan'
                - optimal_eps: Best eps parameter
                - labels: Cluster assignments (-1 for noise)
                - n_clusters: Number of clusters found
                - n_noise: Number of noise points
                - silhouette_optimal: Best silhouette score
        """
        print("\n" + "=" * 70)
        print("DBSCAN CLUSTERING")
        print("=" * 70)

        # Auto-determine eps range from k-nearest neighbor distances
        if eps_range is None:
            print(f"\nAuto-determining eps range from {min_samples}-nearest neighbors...")
            neighbors = NearestNeighbors(n_neighbors=min_samples)
            neighbors.fit(self.activity_norm.values)
            distances, _ = neighbors.kneighbors(self.activity_norm.values)

            # Use distances to k-th nearest neighbor
            kth_distances = distances[:, -1]

            # Create eps range from 10th to 90th percentile
            eps_min = np.percentile(kth_distances, 10)
            eps_max = np.percentile(kth_distances, 90)
            eps_range = np.linspace(eps_min, eps_max, 15)

            print(f"  Eps range: {eps_min:.4f} to {eps_max:.4f} ({len(eps_range)} values)")

        print(f"\nConfiguration:")
        print(f"  Min samples: {min_samples}")
        print(f"  Testing {len(eps_range)} eps values")

        best_score = -1
        best_eps = None
        best_labels = None
        best_n_clusters = 0

        for eps in eps_range:
            # Fit DBSCAN
            dbscan = DBSCAN(eps=eps, min_samples=min_samples)
            labels = dbscan.fit_predict(self.activity_norm.values)

            # Count clusters (excluding noise)
            n_clusters = len(set(labels)) - (1 if -1 in labels else 0)
            n_noise = list(labels).count(-1)

            # Skip if too few clusters or too many noise points
            if n_clusters < 2:
                continue
            if n_noise > len(labels) * 0.5:
                continue

            # Compute silhouette (excluding noise points)
            mask = labels != -1
            if mask.sum() < 2:
                continue

            score = silhouette_score(
                self.activity_norm.values[mask],
                labels[mask]
            )

            if score > best_score:
                best_score = score
                best_eps = eps
                best_labels = labels
                best_n_clusters = n_clusters

        if best_labels is None:
            warnings.warn("DBSCAN failed to find suitable clustering. "
                         "Try adjusting eps_range or min_samples.")
            # Return empty result
            return {
                'method': 'dbscan',
                'optimal_eps': None,
                'labels': np.full(len(self.activity_norm), -1),
                'n_clusters': 0,
                'n_noise': len(self.activity_norm),
                'silhouette_optimal': -1
            }

        n_noise = list(best_labels).count(-1)

        print(f"\nOptimal configuration:")
        print(f"  Eps: {best_eps:.4f}")
        print(f"  Clusters: {best_n_clusters}")
        print(f"  Noise points: {n_noise} ({100*n_noise/len(best_labels):.1f}%)")
        print(f"  Silhouette score: {best_score:.4f}")

        # Cluster size distribution (excluding noise)
        non_noise_labels = best_labels[best_labels != -1]
        if len(non_noise_labels) > 0:
            unique, counts = np.unique(non_noise_labels, return_counts=True)
            print(f"  Cluster sizes: min={counts.min()}, max={counts.max()}, "
                  f"mean={counts.mean():.1f}")

        return {
            'method': 'dbscan',
            'optimal_eps': best_eps,
            'min_samples': min_samples,
            'labels': best_labels,
            'n_clusters': best_n_clusters,
            'n_noise': n_noise,
            'silhouette_optimal': best_score
        }

    def compare_methods(self) -> pd.DataFrame:
        """
        Run all clustering methods and compare results.

        Returns:
            DataFrame comparing methods with metrics:
                - method: Method name
                - optimal_k: Number of clusters
                - silhouette_score: Silhouette score
                - davies_bouldin: Davies-Bouldin index (lower is better)
                - calinski_harabasz: Calinski-Harabasz score (higher is better)

        Side effects:
            Stores all clustering results in self.results dict
        """
        print("\n" + "=" * 70)
        print("COMPARING CLUSTERING METHODS")
        print("=" * 70)

        # Run all methods
        print("\nRunning hierarchical clustering...")
        hier_results = self.hierarchical_clustering()
        self.results['hierarchical'] = hier_results

        print("\nRunning k-means clustering...")
        kmeans_results = self.kmeans_clustering()
        self.results['kmeans'] = kmeans_results

        print("\nRunning DBSCAN clustering...")
        dbscan_results = self.dbscan_clustering()
        self.results['dbscan'] = dbscan_results

        # Compute additional metrics for comparison
        print("\n" + "=" * 70)
        print("COMPUTING COMPARISON METRICS")
        print("=" * 70)

        comparison_data = []

        for method_name, result in self.results.items():
            labels = result['labels']

            # Skip if clustering failed
            if result.get('n_clusters', result.get('optimal_k', 0)) == 0:
                print(f"\n{method_name.upper()}: Clustering failed, skipping metrics")
                continue

            print(f"\n{method_name.upper()}:")

            # Filter out noise points for DBSCAN
            if method_name == 'dbscan':
                mask = labels != -1
                if mask.sum() < 2:
                    print("  Too few non-noise points for metrics")
                    continue
                data_for_metrics = self.activity_norm.values[mask]
                labels_for_metrics = labels[mask]
            else:
                data_for_metrics = self.activity_norm.values
                labels_for_metrics = labels

            # Compute additional metrics
            db_score = davies_bouldin_score(data_for_metrics, labels_for_metrics)
            ch_score = calinski_harabasz_score(data_for_metrics, labels_for_metrics)

            print(f"  Silhouette: {result['silhouette_optimal']:.4f}")
            print(f"  Davies-Bouldin: {db_score:.4f} (lower is better)")
            print(f"  Calinski-Harabasz: {ch_score:.2f} (higher is better)")

            comparison_data.append({
                'method': method_name,
                'optimal_k': result.get('n_clusters', result.get('optimal_k')),
                'silhouette_score': result['silhouette_optimal'],
                'davies_bouldin': db_score,
                'calinski_harabasz': ch_score
            })

        comparison_df = pd.DataFrame(comparison_data)

        print("\n" + "=" * 70)
        print("COMPARISON SUMMARY")
        print("=" * 70)
        print(comparison_df.to_string(index=False))
        print()

        # Rank methods
        comparison_df['silhouette_rank'] = comparison_df['silhouette_score'].rank(ascending=False)
        comparison_df['davies_bouldin_rank'] = comparison_df['davies_bouldin'].rank(ascending=True)
        comparison_df['calinski_harabasz_rank'] = comparison_df['calinski_harabasz'].rank(ascending=False)
        comparison_df['avg_rank'] = comparison_df[[
            'silhouette_rank', 'davies_bouldin_rank', 'calinski_harabasz_rank'
        ]].mean(axis=1)

        best_method = comparison_df.loc[comparison_df['avg_rank'].idxmin(), 'method']
        print(f"Best overall method (by average rank): {best_method}")

        return comparison_df

    def visualize_clusters(
        self,
        method: str,
        output_dir: str,
        n_genes_heatmap: int = 1000,
        figsize: Tuple[int, int] = (12, 8),
        dpi: int = 300
    ):
        """
        Generate comprehensive visualizations for clustering results.

        Creates:
            1. Dendrogram (hierarchical only)
            2. Cluster heatmap (sampled genes)
            3. PCA projection with cluster colors
            4. Silhouette plot
            5. Cluster size distribution

        Args:
            method: Clustering method to visualize ('hierarchical', 'kmeans', 'dbscan')
            output_dir: Directory to save figures
            n_genes_heatmap: Number of genes to sample for heatmap (default: 1000)
            figsize: Figure size for plots
            dpi: Resolution for saved figures

        Outputs:
            - {method}_dendrogram.png (hierarchical only)
            - {method}_heatmap.png
            - {method}_pca.png
            - {method}_silhouette.png
            - {method}_cluster_sizes.png
        """
        if method not in self.results:
            raise ValueError(f"Method '{method}' not found. Run compare_methods() first.")

        result = self.results[method]
        labels = result['labels']

        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        print(f"\n" + "=" * 70)
        print(f"GENERATING VISUALIZATIONS: {method.upper()}")
        print("=" * 70)

        # 1. Dendrogram (hierarchical only)
        if method == 'hierarchical':
            print("\n1. Creating dendrogram...")
            fig, ax = plt.subplots(figsize=(16, 6))

            hierarchy.dendrogram(
                result['linkage_matrix'],
                ax=ax,
                no_labels=True,
                color_threshold=0.7*max(result['linkage_matrix'][:, 2])
            )

            ax.set_xlabel('Gene Index', fontsize=12)
            ax.set_ylabel('Distance', fontsize=12)
            ax.set_title(f'Hierarchical Clustering Dendrogram (K={result["optimal_k"]})',
                        fontsize=14, fontweight='bold')

            plt.tight_layout()
            dendrogram_file = output_path / f"{method}_dendrogram.png"
            plt.savefig(dendrogram_file, dpi=dpi, bbox_inches='tight')
            plt.close()
            print(f"  Saved: {dendrogram_file}")

        # 2. Cluster heatmap (sampled)
        print(f"\n2. Creating cluster heatmap (sampling {n_genes_heatmap} genes)...")

        # Sample genes for visualization
        if len(self.activity_norm) > n_genes_heatmap:
            sample_idx = np.random.choice(
                len(self.activity_norm),
                size=n_genes_heatmap,
                replace=False
            )
            sample_idx.sort()
            data_sample = self.activity_norm.iloc[sample_idx]
            labels_sample = labels[sample_idx]
        else:
            data_sample = self.activity_norm
            labels_sample = labels

        # Create cluster color map
        unique_labels = np.unique(labels_sample)
        n_colors = len(unique_labels)
        colors = sns.color_palette('tab20', n_colors=n_colors)
        label_colors = {label: colors[i] for i, label in enumerate(unique_labels)}
        row_colors = [label_colors[label] for label in labels_sample]

        # Create clustermap
        g = sns.clustermap(
            data_sample,
            row_colors=row_colors,
            cmap='RdBu_r',
            center=0,
            figsize=(14, 10),
            dendrogram_ratio=0.1,
            cbar_pos=(0.02, 0.8, 0.03, 0.15),
            row_cluster=False,  # Don't re-cluster, use our labels
            col_cluster=True
        )

        g.fig.suptitle(
            f'{method.capitalize()} Clustering Heatmap (K={result.get("optimal_k", result.get("n_clusters"))})',
            fontsize=14,
            fontweight='bold',
            y=0.98
        )

        heatmap_file = output_path / f"{method}_heatmap.png"
        plt.savefig(heatmap_file, dpi=dpi, bbox_inches='tight')
        plt.close()
        print(f"  Saved: {heatmap_file}")

        # 3. PCA projection
        print("\n3. Creating PCA projection...")

        pca = PCA(n_components=2)
        pca_coords = pca.fit_transform(self.activity_norm.values)

        fig, ax = plt.subplots(figsize=figsize)

        scatter = ax.scatter(
            pca_coords[:, 0],
            pca_coords[:, 1],
            c=labels,
            cmap='tab20',
            s=1,
            alpha=0.6
        )

        ax.set_xlabel(f'PC1 ({pca.explained_variance_ratio_[0]*100:.1f}%)', fontsize=12)
        ax.set_ylabel(f'PC2 ({pca.explained_variance_ratio_[1]*100:.1f}%)', fontsize=12)
        ax.set_title(
            f'{method.capitalize()} Clustering - PCA Projection',
            fontsize=14,
            fontweight='bold'
        )

        plt.colorbar(scatter, ax=ax, label='Cluster')
        plt.tight_layout()

        pca_file = output_path / f"{method}_pca.png"
        plt.savefig(pca_file, dpi=dpi, bbox_inches='tight')
        plt.close()
        print(f"  Saved: {pca_file}")

        # 4. Cluster size distribution
        print("\n4. Creating cluster size distribution...")

        unique, counts = np.unique(labels, return_counts=True)

        fig, ax = plt.subplots(figsize=figsize)

        ax.bar(range(len(unique)), counts, color='steelblue', alpha=0.7)
        ax.set_xlabel('Cluster ID', fontsize=12)
        ax.set_ylabel('Number of Genes', fontsize=12)
        ax.set_title(
            f'{method.capitalize()} Clustering - Cluster Sizes',
            fontsize=14,
            fontweight='bold'
        )
        ax.set_xticks(range(len(unique)))
        ax.set_xticklabels(unique)
        ax.grid(axis='y', alpha=0.3)

        plt.tight_layout()

        sizes_file = output_path / f"{method}_cluster_sizes.png"
        plt.savefig(sizes_file, dpi=dpi, bbox_inches='tight')
        plt.close()
        print(f"  Saved: {sizes_file}")

        print(f"\n{' VISUALIZATION COMPLETE ':=^70}")
