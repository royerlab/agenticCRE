#!/usr/bin/env python3
"""
UMAP visualization comparing gene expression predictions across promoter lengths.

Creates UMAP embeddings for 200bp, 1kb, and 2kb promoter activity matrices
to visualize how longer sequences produce more differentiated gene clusters.

Uses scanpy's default parameters for neighbors and UMAP computation.
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import scanpy as sc
import warnings
warnings.filterwarnings('ignore')

# Configuration
INPUT_FILES = {
    '200bp': 'results/all_promoters_200bp_analysis/promoter_activity_matrix.csv',
    '1000bp': 'results/all_promoters_1kb_analysis/promoter_activity_matrix.csv',
    '2000bp': 'results/all_promoters_2kb_analysis/promoter_activity_matrix.csv',
}

OUTPUT_DIR = 'results/all_promoters_analysis_comp'

# Leiden clustering parameters
LEIDEN_RESOLUTION = 0.7

# Figure parameters
FIG_SIZE = (10, 10)
DPI = 150


def load_activity_matrix(filepath: str) -> pd.DataFrame:
    """Load activity matrix from CSV and handle NaN values."""
    print(f"Loading {filepath}...")
    df = pd.read_csv(filepath, index_col=0)
    print(f"  Shape: {df.shape}")

    # Check for and handle NaN values
    nan_rows = df.isna().any(axis=1).sum()
    if nan_rows > 0:
        print(f"  Found {nan_rows} rows with NaN values, dropping them...")
        df = df.dropna()
        print(f"  New shape: {df.shape}")

    return df


def create_anndata(df: pd.DataFrame) -> sc.AnnData:
    """Create AnnData object from dataframe."""
    adata = sc.AnnData(X=df.values)
    adata.obs_names = df.index.astype(str)
    adata.var_names = df.columns.astype(str)
    return adata


def compute_umap_and_cluster(adata: sc.AnnData, name: str) -> sc.AnnData:
    """Compute neighbors, UMAP, and Leiden clustering using scanpy defaults."""
    print(f"Processing {name} with scanpy...")

    # Scale the data
    print("  Scaling data...")
    sc.pp.scale(adata)

    # Compute neighbors (scanpy defaults: n_neighbors=15, metric='euclidean')
    print("  Computing neighbors (scanpy defaults)...")
    sc.pp.neighbors(adata, random_state=42)

    # Compute UMAP (scanpy defaults: min_dist=0.5, spread=1.0)
    print("  Computing UMAP (scanpy defaults)...")
    sc.tl.umap(adata, random_state=42)

    # Leiden clustering
    print(f"  Running Leiden clustering (resolution={LEIDEN_RESOLUTION})...")
    sc.tl.leiden(adata, resolution=LEIDEN_RESOLUTION, random_state=42)

    n_clusters = len(adata.obs['leiden'].unique())
    print(f"  Found {n_clusters} clusters")

    return adata


def plot_umap(adata: sc.AnnData, name: str, output_path: str,
              show_clusters: bool = False, title_suffix: str = '') -> None:
    """Create and save UMAP plot."""
    fig, ax = plt.subplots(figsize=FIG_SIZE)

    embedding = adata.obsm['X_umap']
    n_genes = adata.n_obs

    if show_clusters:
        clusters = adata.obs['leiden'].astype(int).values
        n_clusters = len(set(clusters))

        # Use a colormap that can handle many clusters
        if n_clusters <= 20:
            cmap = 'tab20'
        else:
            cmap = 'nipy_spectral'

        scatter = ax.scatter(
            embedding[:, 0],
            embedding[:, 1],
            c=clusters,
            cmap=cmap,
            s=1,
            alpha=0.5,
            rasterized=True
        )
        # Add colorbar
        cbar = plt.colorbar(scatter, ax=ax, label='Cluster')
        cbar.ax.tick_params(labelsize=8)
    else:
        ax.scatter(
            embedding[:, 0],
            embedding[:, 1],
            c='steelblue',
            s=1,
            alpha=0.3,
            rasterized=True
        )

    ax.set_xlabel('UMAP 1', fontsize=12)
    ax.set_ylabel('UMAP 2', fontsize=12)
    ax.set_title(f'Gene UMAP - {name} Promoters{title_suffix}\n({n_genes:,} genes × 304 tasks)', fontsize=14)

    # Remove top and right spines
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)

    plt.tight_layout()
    plt.savefig(output_path, dpi=DPI, bbox_inches='tight')
    plt.close()
    print(f"  Saved: {output_path}")


def main():
    print("=" * 60)
    print("Promoter Length UMAP Comparison Analysis")
    print("(Using scanpy defaults)")
    print("=" * 60)

    # Store results for summary
    results = {}

    for name, filepath in INPUT_FILES.items():
        print(f"\n{'='*60}")
        print(f"Processing {name} promoters")
        print('='*60)

        # Load data
        df = load_activity_matrix(filepath)

        # Compute variance for reference
        variance = np.var(df.values)
        print(f"  Overall variance: {variance:.6f}")

        # Create AnnData and process
        adata = create_anndata(df)
        adata = compute_umap_and_cluster(adata, name)

        # Get cluster info
        n_clusters = len(adata.obs['leiden'].unique())
        cluster_counts = adata.obs['leiden'].value_counts()

        # Save basic UMAP
        basic_output = f"{OUTPUT_DIR}/gene_umap_304tasks_{name}.png"
        plot_umap(adata, name, basic_output, show_clusters=False)

        # Save clustered UMAP
        clustered_output = f"{OUTPUT_DIR}/gene_umap_304tasks_{name}_clustered.png"
        plot_umap(adata, name, clustered_output, show_clusters=True,
                  title_suffix=f' (Leiden, res={LEIDEN_RESOLUTION}, n={n_clusters})')

        # Store results
        results[name] = {
            'variance': variance,
            'n_genes': adata.n_obs,
            'n_tasks': adata.n_vars,
            'n_clusters': n_clusters,
            'cluster_min': cluster_counts.min(),
            'cluster_max': cluster_counts.max(),
        }

    # Print summary
    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    print(f"{'Promoter':<10} {'Variance':<12} {'Genes':<8} {'Clusters':<10} {'Min/Max Size':<15}")
    print("-" * 55)
    for name, res in results.items():
        print(f"{name:<10} {res['variance']:<12.6f} {res['n_genes']:<8} {res['n_clusters']:<10} {res['cluster_min']}/{res['cluster_max']}")

    print("\nOutput files created:")
    for name in INPUT_FILES.keys():
        print(f"  - {OUTPUT_DIR}/gene_umap_304tasks_{name}.png")
        print(f"  - {OUTPUT_DIR}/gene_umap_304tasks_{name}_clustered.png")

    print("\nDone!")


if __name__ == '__main__':
    main()
